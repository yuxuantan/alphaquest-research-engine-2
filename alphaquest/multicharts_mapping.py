"""Match only server-discovered charts. Window position is never identity."""
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone

from .multicharts_workspace import Historical, material_inputs
from .multicharts_audit_contract import AUDITS
from .multicharts_workbook import Chart, ConfigurationChange


def latest(db, workspace):
    previous = {}
    for instance, raw, observation in db.execute("""SELECT instance,configuration,observation
            FROM multicharts_chart_versions WHERE workspace=? ORDER BY rowid DESC""", (workspace,)):
        if instance not in previous:
            previous[instance] = (None if json.loads(observation or "{}").get("removed")
                                  else Chart.model_validate_json(raw))
    return {k: v for k, v in previous.items() if v}


def settings(c):
    fields = {"Strategy": c.strategy, "Account": c.account, "Profile": c.profile,
              "Contract": c.contract, "Timeframe": str(c.minutes), "Platform": c.version,
              "Installed source": c.installed_source_sha256, "Repository source": c.source_sha256}
    for key, value in material_inputs(c.inputs).items():
        kind = ("Quantity" if c.strategy in AUDITS and key in AUDITS[c.strategy].quantity_inputs
                else "Mirroring" if key.startswith("MultiAccount") else "Parameter")
        fields[f"{kind} · {key}"] = value
    for n, series in enumerate(c.series, 1):
        for key, value in series.items():
            if key != "ResolutionSizeId" and not (n == 1 and key == "RealTimeSymbol"):
                fields[f"Data{n} · {key}"] = value
    return fields


def resolve(items, previous):
    """Prefer pinned IDs. Match exact unpinned configurations before a unique remainder."""
    for strategy in {i.chart.strategy for i in items}:
        new = [i for i in items if i.chart.strategy == strategy and not i.chart.inputs["MultiAccountInstanceId"]]
        old = [c for c in previous.values() if c.strategy == strategy and not c.inputs.get("MultiAccountInstanceId")]
        # Match only reciprocal singletons. Two charts may differ solely in warmup
        # or execution settings, which are included in the key but not the labels.
        for exact in (True, False):
            candidates = []
            counts = defaultdict(int)
            for item in new:
                matches = [c for c in old if (item.key_for(c.instance) == c.fingerprint if exact
                                               else settings(c) == settings(item.chart))]
                candidates.append((item, matches))
                for c in matches:
                    counts[c.instance] += 1
            for item, matches in candidates:
                if len(matches) == 1 and counts[matches[0].instance] == 1:
                    item.identify(matches[0].instance)
                    old.remove(matches[0])
                    new.remove(item)
        if new and old:
            if len(new) != 1 or len(old) != 1:
                raise ValueError(f"Ambiguous {strategy} instances. Verify distinct MultiAccountInstanceId values.")
            new[0].identify(old[0].instance)
    ids = [i.chart.instance for i in items]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate strategy instances. Verify distinct MultiAccountInstanceId values.")


def changes(items, previous, incomplete=False):
    current = {item.chart.instance: item.chart for item in items}
    for instance in sorted(previous.keys() | current.keys()):
        old, new = previous.get(instance), current.get(instance)
        def change(field, a, b):
            return ConfigurationChange(strategy=(new or old).strategy, instance=instance,
                                       field=field, previous=a, current=b)
        if not old:
            yield change("Added", "", "Active")
        elif not new:
            if not incomplete:
                yield change("Removed", "Active", "")
        else:
            a, b = settings(old), settings(new)
            fields = [k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
            for field in fields:
                yield change(field, a.get(field, ""), b.get(field, ""))
            if not fields and old.fingerprint != new.fingerprint:
                yield change("Calculation settings or audit key", old.fingerprint[:12], new.fingerprint[:12])


def compatible_history(item, history):
    """Read the pre-SDK fingerprint only when the actual saved inputs and template agree."""
    current = item.chart
    legacy = current.model_copy(update={"fingerprint": ""})
    old_hash = hashlib.sha256(json.dumps(legacy.model_dump(), sort_keys=True).encode()).hexdigest()
    template = item.template.encode("latin1")
    for fingerprint, start, config, raw, observed in history:
        if (fingerprint == old_hash and raw == template and
                Chart.model_validate_json(config).model_copy(update={"fingerprint": ""}) == legacy):
            yield current.fingerprint, start, current.model_dump_json(), raw, observed
        else:
            yield fingerprint, start, config, raw, observed


def timeline(db, workspace, current=None):
    """Read immutable observations with append-only corrections. Keep legacy rows intact."""
    revisions = defaultdict(list)
    for key, recorded, effective in db.execute("""SELECT version_id,recorded,effective
            FROM multicharts_chart_confirmations ORDER BY rowid"""):
        revisions[key].append(dict(recorded=recorded, effective=effective))
    groups = defaultdict(list)
    for instance, fingerprint, start, raw, template, observed, meta in db.execute("""
            SELECT instance,fingerprint,effective,configuration,historical_template,observed,observation
            FROM multicharts_chart_versions WHERE workspace=? ORDER BY rowid""", (workspace,)):
        key = hashlib.sha256(json.dumps([workspace, instance, fingerprint, observed]).encode()).hexdigest()
        if not meta and current and instance in current:
            fingerprint, _, raw, _, _ = next(compatible_history(current[instance], [
                (fingerprint, start, raw, template, observed)]))
        data = json.loads(meta or "{}")
        confirmed = data.get("confirmed", start != observed)
        history = groups[instance]
        if (not meta and history and history[-1]["fingerprint"] == fingerprint
                and not confirmed and not history[-1]["removed"]):
            continue  # pre-SDK key upgrade, retain the earliest observation
        edits = revisions[key]
        history.append(dict(id=key, instance=instance, fingerprint=fingerprint, observed=observed,
                            chart=json.loads(raw), removed=data.get("removed", False),
                            legacy_key=data.get("legacy_key"), baseline=data.get("baseline", False),
                            saved=data.get("saved"), workspace_sha256=data.get("workspace_sha256"),
                            confirmed=confirmed or bool(edits), corrections=edits, initial_effective=start,
                            effective=edits[-1]["effective"] if edits else start))
    return groups


def correct(db, history, index, at, revision):
    event = history[index]
    if len(event["corrections"]) != revision:
        raise ValueError("Confirmation changed. Refresh the mapping.")
    # An operator may save a workspace before actually deploying its settings.
    if at > datetime.now(timezone.utc):
        raise ValueError("Effective time must be in the past.")
    for n, other in enumerate(history):
        if n == index or not other["confirmed"]:
            continue
        boundary = datetime.fromisoformat(other["effective"])
        if (n < index and boundary >= at) or (n > index and boundary <= at):
            raise ValueError("Effective times must follow the instance history in order.")
    db.execute("INSERT INTO multicharts_chart_confirmations VALUES(?,?,?)",
               (event["id"], datetime.now(timezone.utc).isoformat(), at.astimezone(timezone.utc).isoformat()))


def observe(db, path, items, capture, effective, source, modified, incomplete):
    workspace = path.stem
    resolve(items, latest(db, workspace))
    current = {i.chart.instance: i for i in items}
    histories = timeline(db, workspace, current)
    previous = {k: Chart.model_validate(h[-1]["chart"]) for k, h in histories.items() if not h[-1]["removed"]}
    source.changes = list(changes(items, previous, incomplete))
    now = datetime.now(timezone.utc)
    if effective:
        effective = effective.astimezone(timezone.utc)
    if effective and len(items) != 1:
        raise ValueError("Confirm each strategy instance separately in configuration history.")
    for instance in sorted(current.keys() | previous.keys()):
        item = current.get(instance)
        if not item and incomplete:
            continue  # a failed parse cannot establish removal
        old = previous.get(instance)
        if item and old and item.chart.fingerprint == old.fingerprint:
            if effective and len(current) == 1 and not histories[instance][-1]["confirmed"]:
                correct(db, histories[instance], len(histories[instance])-1, effective, 0)
            continue
        chart = item.chart if item else old
        declared = effective if item else None
        meta = dict(removed=not item, saved=modified.isoformat(), workspace_sha256=source.workspace_sha256,
                    confirmed=bool(declared))
        if item and not histories[instance]:
            # First inventory only. Never fall back after a code, deployment or settings change.
            key = item.previous_key(item.legacy_instance)
            if key != chart.fingerprint:
                meta["legacy_key"] = key
        if (item and old and not old.installed_source_sha256 and chart.installed_source_sha256
                and not any(h["chart"].get("installed_source_sha256") for h in histories[instance])
                and old.fingerprint == item.previous_key(instance)):
            meta["baseline"] = True
        if declared and any(e["confirmed"] and datetime.fromisoformat(e["effective"]) >= effective
                             for e in histories[instance]):
            raise ValueError("Effective times must follow the instance history in order.")
        db.execute("""INSERT INTO multicharts_chart_versions
            (workspace,instance,fingerprint,effective,observed,configuration,historical_template,observation)
            VALUES(?,?,?,?,?,?,?,?)""", (workspace, instance, chart.fingerprint, (declared or now).isoformat(),
            now.isoformat(), chart.model_dump_json(), item.template.encode("latin1") if item else b"", json.dumps(meta)))
    if hashlib.sha256(path.read_bytes()).hexdigest() != source.workspace_sha256:
        raise ValueError("Workspace changed during discovery. Retry the import.")
    histories = timeline(db, workspace, current)
    selected = []
    for instance in dict.fromkeys([*current, *histories]):
        if incomplete and instance not in current:
            continue
        history = histories[instance]
        for n, event in enumerate(history):
            start = datetime.fromisoformat(event["effective"])
            following = history[n+1] if n+1 < len(history) else None
            until = datetime.fromisoformat(following["effective"]) if following else None
            if following and not following["confirmed"] and not following["baseline"]:
                # No proof that the old settings persisted until the next observation.
                until = start
                if capture.start < datetime.fromisoformat(following["observed"]) and (capture.end > start or not event["confirmed"]):
                    source.issues.append(f"{instance} transition time unknown. Confirm the change or removal.")
            if event["removed"] or (until and until <= capture.start):
                continue
            chart = Chart.model_validate(event["chart"])
            chart.effective, chart.until = start, until
            if not event["confirmed"] and capture.start < start:
                if event["baseline"]:
                    if start >= capture.end:
                        continue
                elif len(history) == 1 or following and following["baseline"]:
                    if capture.end <= start:
                        chart.effective = None
                    else:
                        chart.provisional_before_effective = True
                else:
                    source.issues.append(f"{instance} deployment time unknown. Confirm this version.")
            if chart.effective and (start >= capture.end or until and start >= until):
                continue
            chart.observed = datetime.fromisoformat(event["observed"])
            chart.observation_id = event["id"]
            chart.confirmed = event["confirmed"]
            chart.removed_at_end = bool(following and following["removed"] and following["confirmed"])
            # The first installed-file measurement is not a deployment change. Prior evidence
            # retains its own key and cannot attest to the installed code.
            legacy = event["legacy_key"] or ""
            if following and following["baseline"]:
                chart.legacy_history = True
            # Only the immutable observed template carries this version's execution
            # model and warmup. The current workspace may no longer contain it.
            raw = db.execute("""SELECT historical_template FROM multicharts_chart_versions
                WHERE workspace=? AND instance=? AND observed=?""",
                (workspace, instance, event["observed"])).fetchone()
            selected.append(Historical(chart, raw[0].decode("latin1") if raw else "", legacy_key=legacy))
    if not selected and histories and not source.issues:
        source.issues.append("Outside selected range. No recorded active configuration covers this interval.")
    return selected
