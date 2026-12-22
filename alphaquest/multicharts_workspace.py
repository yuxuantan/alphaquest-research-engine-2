"""Discover saved MultiCharts 17 charts and make isolated historical copies.

Only the server's trusted local workspace can supply disabled paper copies.
Never interpret a workspace, path or command from an imported audit.
"""
import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .multicharts_audit_contract import AUDITS
from .multicharts_workbook import Chart, STRATEGIES

WINDOW = re.compile(r"(?m)^\[Wsp\\Window_(\d+)\]$")
SECTION = re.compile(r"(?m)^\[([^\n\]]+)\]\n")
VALUE = re.compile(r"(?m)^\t(\w+) = '([^\n]*)'$")
ROUTING = {"MultiAccountFollowers": "", "MultiAccountInstanceId": "",
           "MultiAccountMirrorPreview": "False", "MultiAccountOrderMirroring": "False"}


def sections(text):
    offsets = list(SECTION.finditer(text))
    for i, match in enumerate(offsets):
        yield match[1], text[match.end():offsets[i+1].start() if i+1 < len(offsets) else len(text)]


def unique(text, key, replacement, count=1):
    pattern = re.compile(r"(?m)^\t" + re.escape(key) + r" = '[^\n]*'$")
    text, changed = pattern.subn(lambda _: f"\t{key} = '{replacement}'", text)
    if changed != count:
        raise ValueError(f"Unexpected workspace field {key}")
    return text


@dataclass
class Historical:
    chart: Chart
    template: str
    model: list | None = None
    legacy_instance: str = ""
    legacy_key: str = ""

    def previous_key(self, instance):
        """Reproduce the exact pre-inventory key including all inputs and model settings."""
        old = self.chart.model_copy(update=dict(instance=instance, installed_source_sha256="", fingerprint=""))
        return hashlib.sha256(json.dumps([old.model_dump(), self.model], sort_keys=True).encode()).hexdigest()

    def key_for(self, instance):
        values = self.chart.model_dump()
        values.update(instance=instance, fingerprint="", inputs=material_inputs(self.chart.inputs))
        return hashlib.sha256(json.dumps([values, self.model], sort_keys=True).encode()).hexdigest()

    def identify(self, instance):
        self.chart.instance = instance
        self.chart.fingerprint = self.key_for(instance)

    def render(self, end, cached=False):
        """Preserve existing warmup. Never launch a live or linked chart."""
        finish = end.astimezone(ZoneInfo(self.chart.zone)).date()
        epoch = date(1899, 12, 30)
        blocks = []
        for name, block in sections(self.template):
            if name.endswith(r"\DataSeries\Request"):
                values = dict(VALUE.findall(block))
                if values["RangeName"] == "BACK" and values["BackTypeName"] == "Days Back":
                    start = finish - timedelta(days=int(values["CapacityId"]))
                elif values["RangeName"] == "PERIOD":
                    start = epoch + timedelta(days=int(values["StartDateId"]))
                else:
                    raise ValueError("Unsupported history range")
                if start >= finish:
                    raise ValueError("Insufficient chart history")
                for field, value in dict(RangeName="PERIOD", RangeId=1, AnchorFinishDate=1,
                        StartDateId=(start-epoch).days, FinishDateId=(finish-epoch).days,
                        FinishDate2Id=(finish-epoch).days, RequestOffline=int(cached)).items():
                    block = unique(block, field, value)
            blocks.append(f"[{name}]\n{block}")
        result = "".join(blocks)
        self.check_isolation(result)
        return ("\n" + result).encode("latin1")

    @staticmethod
    def check_isolation(result):
        fields = VALUE.findall(result)
        for key, wanted in {"ATOn": "False", "NeedActivateAT": "False", "Confirm": "True",
                            "IsConnected": "False", "Profile": "", "CurProfile": "", "CurAccount": "",
                            "SignalObjectCount": "1"}.items():
            if [v for k, v in fields if k == key] != [wanted]:
                raise ValueError("Unsafe historical chart settings")
        if "MCBroker" in result or any(k.endswith("LinkId") and v != "0" for k, v in fields):
            raise ValueError("Broker or chart link present")
        for key, wanted in ROUTING.items():
            values = [dict(VALUE.findall(block)).get("Value") for name, block in sections(result)
                      if name.endswith("\\Input_" + key)]
            if values != [wanted, wanted]:
                raise ValueError("Routing still present on the historical copy")

    def audit_copy(self):
        """Keep rolling chart history. Add one non-trading study to the isolated copy."""
        self.check_isolation(self.template)
        prefix = r"Wsp\Window_0\ChartManager\Strategy\SignalObject_"
        blocks = dict(sections(self.template))
        if (any(name.startswith(prefix) and name.split("\\")[4] != "SignalObject_0" for name in blocks)
                or not re.fullmatch("[a-f0-9]{64}", self.chart.fingerprint)):
            raise ValueError("Unexpected strategy identity")
        helper = blocks.get(prefix + "0\\SignalHelper", "")
        if dict(VALUE.findall(helper)).get("IOGEnabled", "0") != "0":
            raise ValueError("Intrabar signal unsupported on the audit copy")
        added = (f"[{prefix}1]\n\tIdName = '\x07s_AQExpectedTrades'\n\tStatus = '1'\n\n"
                 f"[{prefix}1\\SignalHelper]\n{helper}")
        for group in ("CustomInputHelperDT", "InputHelper"):
            added += (f"[{prefix}1\\SignalHelper\\{group}\\Input_AuditKey]\n"
                      f"\tValue = '{self.chart.fingerprint}'\n\n")
        result = []
        for name, block in blocks.items():
            if name.endswith(r"\DataSeries\Request"):
                values = dict(VALUE.findall(block))
                if (values["RangeName"] != "BACK" or values["BackTypeName"] != "Days Back"
                        or values["AnchorFinishDate"] != "0" or values["RequestOffline"] != "0"):
                    raise ValueError("Audit copies require rolling online Days Back charts")
            if name == prefix + "0" and dict(VALUE.findall(block)).get("Status", "1") != "1":
                raise ValueError("Saved signal is disabled")
            if dict(VALUE.findall(block)).get("AlertEnable") is not None:
                block = unique(block, "AlertEnable", 0)
            result.append(f"[{name}]\n{block}")
            if name == prefix + "0":
                result.append(added)
        return ("\n" + unique("".join(result), "SignalObjectCount", 2)).encode("latin1")


def audit_workspace(items):
    """Combine only isolated windows from one trusted snapshot. Preserve chart keys and geometry."""
    if not 1 <= len(items) <= 64 or len({item.chart.fingerprint for item in items}) != len(items):
        raise ValueError("Expected distinct audit charts")
    header = None
    windows = []
    for index, item in enumerate(items):
        text = item.audit_copy().decode("latin1")
        matches = list(WINDOW.finditer(text))
        if len(matches) != 1 or matches[0][1] != "0":
            raise ValueError("Invalid audit window")
        split = matches[0].start()
        if header is None:
            header = text[:split]
        if text[:split] != header:
            raise ValueError("Inconsistent audit workspace headers")
        window = text[split:]
        if any(not (name == r"Wsp\Window_0" or name.startswith("Wsp\\Window_0\\"))
               for name, _ in sections(window)):
            raise ValueError("Unexpected section outside isolated chart")
        windows.append(window.replace("[Wsp\\Window_0", f"[Wsp\\Window_{index}").rstrip("\n") + "\n\n")
    parts = list(sections(header))
    if [name for name, _ in parts] != ["Wsp", r"Wsp\DetachedWindows"]:
        raise ValueError("Unsupported audit workspace header")
    main = unique(parts[0][1], "WindowCount", len(items))
    order = "".join(f"{{{i}}}" for i in range(len(items)))
    main, count = re.subn(r"(?m)^(\t\([0-9A-Fa-f-]+\) = )'\{0\}'$", rf"\g<1>'{order}'", main)
    if count != 1:
        raise ValueError("Invalid audit window list")
    return ("\n[Wsp]\n" + main + "[Wsp\\DetachedWindows]\n" + parts[1][1] + "".join(windows)).encode("latin1")


def material_inputs(inputs):
    return {k: v for k, v in inputs.items() if k.lower() not in {
        "showvalidation", "showtradevalidation", "debuglog", "validationhistorylimit", "plottradelevels", "validationhistorybars"}}


def installed_source(signal):
    root = os.environ.get("PROGRAMDATA")
    if root:
        path = Path(root) / "TS Support/MultiCharts .NET64/StudyServer/Techniques/CS" / (signal + ".Strategy.CS")
        try:
            if path.stat().st_size <= 4_000_000:
                return hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            pass
    return ""


def extract(header, window, index, workspace, version):
    prefix = rf"Wsp\Window_{index}\ChartManager"
    strategy = prefix + r"\Strategy"
    parts = list(sections(window))
    blocks = dict(parts)
    if len(parts) != len(blocks):
        raise ValueError("Repeated workspace section")
    count = dict(VALUE.findall(blocks.get(strategy, ""))).get("SignalObjectCount", "0")
    if count == "0":
        if any(name.startswith(strategy + r"\SignalObject_") for name in blocks):
            raise ValueError("Incomplete saved strategy configuration")
        return None
    if count != "1":
        raise ValueError("Expected one signal per trading chart")
    if dict(VALUE.findall(blocks.get(strategy + r"\SignalObject_0", ""))).get("Status", "1") != "1":
        raise ValueError("Saved signal disabled. Verify the deployment interval.")
    fields = dict(VALUE.findall(window))
    signal = fields["StrategyName"]
    if signal not in STRATEGIES or re.findall(r"(?m)^\tIdName = '(.*)'$", window) != ["\x07s_" + signal]:
        raise ValueError("Unsupported, multiple or unrecognized study")
    helper = blocks.get(strategy + r"\SignalObject_0\SignalHelper", "")
    if dict(VALUE.findall(helper)).get("IOGEnabled", "0") != "0":
        raise ValueError("Intrabar order generation is unsupported")
    profile = fields["Profile"]
    broker = strategy + r"\MCBroker\MCBrokerObject\PluginsProxies\MCPluginProxiesCollection"
    proxies = [name for name, value in parts if re.fullmatch(re.escape(broker) + r"\\Item_\d+", name)
               and dict(VALUE.findall(value)).get("Name") == profile]
    if not profile or len(proxies) != 1:
        raise ValueError("No unique broker profile")
    encoded = blocks[proxies[0] + r"\Proxy\MCPluginProxy\AdditionalInfo"]
    decoded = bytes.fromhex(" ".join(re.findall(r"\b[0-9A-F]{2}\b", encoded))).decode("latin1")
    accounts = re.findall(r"\bAccount = '([^']+)'", decoded)
    if len(accounts) != 1 or not accounts[0].isascii():
        raise ValueError("No unique saved account in the strategy broker profile")
    inputs = {}
    series = []
    safe = []
    for name, value in parts:
        if name.startswith(strategy + "\\MCBroker\\"):
            continue
        if name.endswith(r"\DataSeries\Request"):
            data = dict(VALUE.findall(value))
            if (data["ChartTypeName"] != "Regular" or data["ResolutionName"] != "Minute"
                    or data["TimeZoneName"] != "Exchange" or data["Exchange"] not in {"CME", "CBOT"}):
                raise ValueError("Expected regular CME or CBOT minute bars in exchange time")
            series.append({k: data[k] for k in ("Symbol", "RealTimeSymbol", "Exchange", "DataFeed",
                "SessionsName", "SessionsId", "ResolutionSizeId", "TimeZoneName", "FieldName")})
        if "\\Input_" in name:
            key = name.rsplit("\\Input_", 1)[1]
            if r"\InputHelper\Input_" in name:
                inputs[key] = dict(VALUE.findall(value))["Value"]
            if key in ROUTING:
                value = unique(value, "Value", ROUTING[key])
        safe.append(f"[{name}]\n{value}")
    if not ROUTING.keys() <= inputs.keys() or len(series) != AUDITS[signal].series:
        raise ValueError("Missing isolation inputs or unexpected data series")
    if any(not re.fullmatch(r"[A-Za-z0-9@][A-Za-z0-9@# ._=-]{0,79}", data["Symbol"]) for data in series):
        raise ValueError("Unsupported chart symbol")
    if any(v["ResolutionSizeId"] != series[0]["ResolutionSizeId"] for v in series):
        raise ValueError("Mismatched series resolution")
    text = "".join(safe).replace(f"[Wsp\\Window_{index}", "[Wsp\\Window_0")
    for key, value in dict(ATOn="False", NeedActivateAT="False", Confirm="True", Profile="",
                           IsConnected="False", CurAccount="", CurProfile="").items():
        text = unique(text, key, value)
    for key, value in ROUTING.items():
        if text.count("\\Input_" + key + "]") != 2:
            raise ValueError("Unsupported routing settings")
    symbol = series[0]["Symbol"]
    contract = inputs.get("AuditBrokerSymbol") or series[0]["RealTimeSymbol"]
    point = re.fullmatch(r"(MNQ|MES|NQ|ES)[HMUZ]\d+", contract)
    chart = Chart(instance=inputs["MultiAccountInstanceId"] or f"{workspace}/{index}/{signal}",
        profile=profile, account=accounts[0], strategy=signal, workspace=workspace, inputs=inputs,
        contract=contract, symbol=symbol, minutes=int(series[0]["ResolutionSizeId"]), series=series,
        tick=.25 if point else None, point_value={"MNQ": 2, "MES": 5, "NQ": 20, "ES": 50}[point[1]] if point else None,
        mirroring=inputs["MultiAccountOrderMirroring"] == "True" and inputs["MultiAccountMirrorPreview"] != "True",
        followers=inputs["MultiAccountFollowers"])
    if chart.mirroring and not AUDITS[signal].mirroring:
        raise ValueError("Mirroring unsupported by the audit contract")
    study = Path(__file__).resolve().parents[1] / "multicharts/signals" / AUDITS[signal].strategy_id / f"{signal}.cs"
    chart.source_sha256 = hashlib.sha256(study.read_bytes()).hexdigest()
    chart.installed_source_sha256 = installed_source(signal)
    chart.version = version
    # A change to fill assumptions or warmup must also invalidate previous snapshots.
    model = [value for name, value in parts if r"\StrategyHelper\StrategyProperties" in name
             or name.endswith(r"\SignalObject_0\SignalHelper")]
    for name, value in parts:
        if name.endswith(r"\DataSeries\Request"):
            data = dict(VALUE.findall(value))
            model.append([data.get(k) for k in ("RangeName", "CapacityId", "BackTypeName", "AnchorFinishDate",
                                                "RequestOffline", "StartDateId" if data["RangeName"] == "PERIOD" else "")])
    item = Historical(chart, header + text, model, chart.instance)
    item.identify(inputs["MultiAccountInstanceId"])
    if not chart.instance:
        item.identify(f"{workspace}/{signal}/{chart.fingerprint[:16]}")
    return item


def discover(raw, workspace):
    text = raw.decode("latin1").replace("\r\n", "\n")
    windows = list(WINDOW.finditer(text))
    if not windows:
        parts = list(sections(text))
        if ([k for k, _ in parts] == ["Wsp", r"Wsp\DetachedWindows"]
                and all(dict(VALUE.findall(b)).get("WindowCount") == "0" for _, b in parts)
                and dict(VALUE.findall(parts[0][1])).get("ProductVersion", "").startswith("17.")):
            return [], []
    if not windows or len(windows) > 64 or len({w[1] for w in windows}) != len(windows):
        raise ValueError("Missing or excessive workspace windows")
    header = text[:windows[0].start()]
    fields = dict(VALUE.findall(header))
    version = fields.get("ProductVersion", "")
    if (not version.startswith("17.") or fields.get("WindowCount") != "0" or
            f"WindowCount = '{len(windows)}'" not in header or "[Wsp\\Window_" in header):
        raise ValueError("Expected a MultiCharts 17 workspace with attached windows")
    header = header.replace(f"WindowCount = '{len(windows)}'", "WindowCount = '1'", 1)
    header = unique(header, "ActiveIndex", 0)
    header, n = re.subn(r"(?m)^(\t\([0-9A-Fa-f-]+\) = )'[\d{}]+'$", r"\g<1>'{0}'", header)
    if n != 1:
        raise ValueError("Unrecognized workspace window list")
    charts, issues = [], []
    for i, match in enumerate(windows):
        end = windows[i+1].start() if i+1 < len(windows) else len(text)
        try:
            chart = extract(header, text[match.start():end], match[1], workspace, version)
            if chart:
                charts.append(chart)
        except (KeyError, ValueError, StopIteration) as exc:
            issues.append(f"Window {match[1]} unsupported ({str(exc)[:128]})")
    return charts, issues
