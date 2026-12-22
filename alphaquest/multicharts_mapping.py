"""Match only server-discovered charts. Window position is never identity."""
from .multicharts_workspace import material_inputs
from .multicharts_workbook import Chart, ConfigurationChange


def latest(db, workspace):
    previous = {}
    for instance, raw in db.execute("""SELECT instance,configuration FROM multicharts_chart_versions
            WHERE workspace=? ORDER BY rowid DESC""", (workspace,)):
        if instance not in previous:
            previous[instance] = Chart.model_validate_json(raw)
    return previous


def settings(c):
    fields = {"Strategy": c.strategy, "Account": c.account, "Profile": c.profile,
              "Contract": c.contract, "Timeframe": str(c.minutes), "Platform": c.version,
              "Installed source": c.installed_source_sha256, "Repository source": c.source_sha256}
    for key, value in material_inputs(c.inputs).items():
        kind = ("Quantity" if key in {"Qty", "NumContracts", "Max_Contracts", "ContractsPerTrade"}
                else "Mirroring" if key.startswith("MultiAccount") else "Parameter")
        fields[f"{kind} ? {key}"] = value
    for n, series in enumerate(c.series, 1):
        for key, value in series.items():
            if key != "ResolutionSizeId" and not (n == 1 and key == "RealTimeSymbol"):
                fields[f"Data{n} ? {key}"] = value
    return fields


def resolve(items, previous):
    """Prefer pinned IDs. Match exact unpinned configurations before a unique remainder."""
    for strategy in {i.chart.strategy for i in items}:
        new = [i for i in items if i.chart.strategy == strategy and not i.chart.inputs["MultiAccountInstanceId"]]
        old = [c for c in previous.values() if c.strategy == strategy and not c.inputs.get("MultiAccountInstanceId")]
        for item in new.copy():
            matches = [c for c in old if settings(c) == settings(item.chart)]
            if len(matches) == 1:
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
