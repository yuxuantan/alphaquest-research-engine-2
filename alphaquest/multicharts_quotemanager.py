"""Private, on-demand QuoteManager ASCII publication for the Trade audit archive."""
import csv
import hashlib
import io
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from .datasets import COLUMNS

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/multicharts_qm_export.ps1"
SETTINGS = Path(r"C:\ProgramData\TS Support\MultiCharts .NET64\ASCIIExportScheduler\tasks.bin")
HEADER = [*COLUMNS[:6], "TotalVolume", "UpVolume", "DownVolume"]
CONVENTION = "CME-Default-trade-1m-close"
UTC = timezone.utc

# MC .NET 17 InstrumentForExport records. Inspect just the reviewed minute-trade
# record layout without deserializing a vendor object graph. Both the first enum
# declaration and subsequent enum references precede the category, fields and clock.
_INSTRUMENT = re.compile(
    rb"\x06.{4}(?P<size>.)(?P<symbol>M?(?:NQ|ES)[HMUZ]\d{1,4})"
    rb"\x06.{4}\x07Rithmic\x06.{4}\x03CME"
    rb"(?:\x05.{4}\x28ASCIIExportSchedulerLib\.tagTSCATEGORIES_\x01\0\0\0\x07value__\0\x08.{4}"
    rb"|\x01.{8})\0{4}\0\x02\0{6}(?P<clock>.{8})", re.DOTALL)
_UNIX_TICKS = 621355968000000000


def settings_snapshot(raw):
    """Fingerprint every byte except the per-instrument LastTimeExport DateTime values."""
    if b"\x06Fields\x0eLastTimeExport" not in raw:
        raise ValueError("Unrecognized QuoteManager instrument settings")
    stable = bytearray(raw)
    clocks = {}
    for record in _INSTRUMENT.finditer(raw):
        symbol = record["symbol"].decode("ascii")
        if len(symbol) != record["size"][0] or symbol in clocks:
            raise ValueError("Ambiguous QuoteManager instrument settings")
        value = int.from_bytes(record["clock"], "little")
        if value >> 62 != 1:
            raise ValueError(f"Need a completed GMT export for {symbol}")
        clocks[symbol] = ((value & ((1 << 62) - 1)) - _UNIX_TICKS) * 100
        stable[record.start("clock"):record.end("clock")] = bytes(8)
    if not clocks:
        raise ValueError("No supported QuoteManager minute export records")
    return hashlib.sha256(stable).hexdigest(), clocks


def _settings(binding):
    raw = SETTINGS.read_bytes()
    fingerprint, clocks = settings_snapshot(raw)
    if fingerprint != binding["settings_sha256"]:
        raise ValueError("QuoteManager export settings changed. Review the local binding.")
    return hashlib.sha256(raw).hexdigest(), clocks


def _checksum(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("QuoteManager requires reviewed SHA-256 fingerprints")
    return value


def validate(config):
    binding = config["quotemanager"]
    _checksum(binding["exporter_sha256"])
    _checksum(binding["settings_sha256"])
    folder = Path(binding["inbox"])
    if not folder.is_absolute() or str(folder).startswith("\\\\"):
        raise ValueError("Use a private local QuoteManager export directory")
    symbols = set()
    for spec in config["series"]:
        if "quotemanager" not in spec:
            continue
        symbol = spec["symbol"]
        if (spec["quotemanager"] is not True or not re.fullmatch(r"M?(?:NQ|ES)[HMUZ]\d{1,4}", symbol)
                or symbol in symbols or spec["provider"] != "Rithmic" or spec["timezone"] != "UTC"
                or spec["convention"] != CONVENTION or not spec["identity"]
                or spec.get("file") or spec.get("dataset")):
            raise ValueError("Require distinct dated Rithmic CME UTC QuoteManager minute trade sources")
        symbols.add(symbol)
        if "warmup" in spec:
            pin = spec["warmup"]
            _checksum(pin["sha256"])
            if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:00Z", pin["through"]):
                raise ValueError("Need a UTC minute boundary for pinned QuoteManager warmup")
    if not symbols:
        raise ValueError("No contracts bound to QuoteManager")
    return folder, sorted(symbols)


def _run(binding, symbols, *, check_only=False):
    if os.name != "nt":
        raise ValueError("QuoteManager export requires the signed-in Windows portal user")
    exact, previous = _settings(binding)
    if set(previous) != set(symbols):
        raise ValueError("QuoteManager task contracts differ from the approved series")
    started = time.time_ns()
    try:
        done = subprocess.run(
            [r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile", "-NonInteractive",
             "-File", str(SCRIPT), "-ExporterHash", binding["exporter_sha256"],
             "-SettingsHash", exact, *(["-CheckOnly"] if check_only else [])],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=105, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise ValueError("QuoteManager export timed out. Check the scheduled task before retrying.") from None
    if done.returncode or done.stdout.strip() != (b"Ready" if check_only else b"Completed"):
        reason = done.stderr.decode(errors="replace").strip().splitlines()
        raise ValueError("QuoteManager task failed. " + (reason[0][:180] if reason else "Check Task Scheduler."))
    if check_only:
        return previous
    finished = time.time_ns()
    _, current = _settings(binding)
    if current.keys() != previous.keys() or any(
            at <= previous[s] or not started <= at <= finished for s, at in current.items()):
        raise ValueError("QuoteManager did not update every contract in this run")
    return current


def preflight(config):
    """Read-only Windows readiness check. Never dispatch the export task."""
    folder, symbols = validate(config)
    if not folder.is_dir() or folder.resolve() != folder:
        raise ValueError("Missing or redirected QuoteManager inbox")
    return sorted(_run(config["quotemanager"], symbols, check_only=True))


def _revision(path):
    stat = path.stat()
    return stat.st_ino, stat.st_size, stat.st_mtime_ns


def capture(config):
    """Accept one new publication only. Never choose the newest old file on failure."""
    folder, symbols = validate(config)
    if not folder.is_dir() or folder.resolve() != folder:
        raise ValueError("Missing or redirected QuoteManager inbox")
    pattern = re.compile(r"(" + "|".join(symbols) +
                         r")-Rithmic-CME-Futures-Minute-Trade(-\d{4}-\d\d-\d\d_\d{6})?\.txt")

    def inventory():
        return {p: _revision(p) for p in folder.iterdir() if pattern.fullmatch(p.name)}

    before = inventory()
    started = time.time_ns()
    binding = config["quotemanager"]
    clocks = _run(binding, symbols)
    after = inventory()
    if set(clocks) != set(symbols):
        raise ValueError("QuoteManager task contracts differ from the approved series")
    files, receipts = {}, {}
    for path, revision in after.items():
        if path in before:
            if before[path] != revision:
                raise ValueError("QuoteManager changed an existing export. Verify append is disabled.")
            continue
        symbol, suffix = pattern.fullmatch(path.name).groups()
        exported = clocks[symbol]
        if (symbol in files or path.resolve() != path or not path.is_file()
                or path.stat().st_nlink != 1 or not 0 < revision[1] <= 150_000_000
                or not started <= exported <= revision[2] <= time.time_ns()):
            raise ValueError(f"Ambiguous, stale or invalid QuoteManager export for {symbol}")
        if suffix:
            # QuoteManager names each contract in local time when it starts that file.
            first = datetime.fromtimestamp(exported // 10**9)
            last = datetime.fromtimestamp(revision[2] // 10**9)
            if not first <= datetime.strptime(suffix, "-%Y-%m-%d_%H%M%S") <= last:
                raise ValueError(f"Expected {symbol} from the same export. Check the file timestamp.")
        raw = path.read_bytes()
        if len(raw) != revision[1]:
            raise ValueError("Truncated QuoteManager export")
        files[symbol] = raw
        receipts[symbol] = dict(file=path.name, sha256=hashlib.sha256(raw).hexdigest(),
                                exported=datetime.fromtimestamp(exported / 1e9, UTC).isoformat(),
                                written=datetime.fromtimestamp(revision[2] / 1e9, UTC).isoformat())
    if set(files) != set(symbols) or inventory() != after:
        raise ValueError("Need one fresh, stable QuoteManager file per bound contract from the same export.")
    receipt = dict(task="MultiCharts .NET64 / ASCII Export Schedule 0", files=receipts,
                   exporter_sha256=binding["exporter_sha256"], settings_sha256=binding["settings_sha256"],
                   started=datetime.fromtimestamp(started / 1e9, UTC).isoformat())
    return files, receipt


def normalize(raw, spec):
    """Only change column spellings and timestamp formatting. Preserve observed rows."""
    pin = spec.get("warmup")
    through = datetime.fromisoformat(pin["through"]) if pin else None
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    rows = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""), strict=True)
    if next(rows, []) != HEADER:
        raise ValueError("Unexpected QuoteManager columns. Select Date, Time, OHLC and total/up/down volumes.")
    previous = last_date = None
    prefix = hashlib.sha256()
    for row in rows:
        if (len(row) != 9 or not re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", row[0])
                or any(not field or any(c in field for c in ",\r\n") for field in row[2:])
                or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d:00", row[1])):
            raise ValueError("Invalid QuoteManager date, minute timestamp or column count")
        if row[0] != last_date:
            last_date = row[0]
            day = datetime.strptime(last_date, "%m/%d/%Y").replace(tzinfo=UTC)
            padded = day.strftime("%m/%d/%Y")
        at = day.replace(hour=int(row[1][:2]), minute=int(row[1][3:5]))
        if previous and at <= previous:
            raise ValueError("Duplicate or out-of-order QuoteManager minute")
        previous = at
        row[:2] = [padded, row[1][:5]]
        if through and at <= through:
            prefix.update((",".join(row) + "\n").encode())
        writer.writerow(row)
    if not previous:
        raise ValueError("Empty QuoteManager export")
    if pin and (previous < through or prefix.hexdigest() != pin["sha256"]):
        raise ValueError(f"QuoteManager {spec['symbol']} warmup changed. Review the original dated history.")
    return out.getvalue().encode()
