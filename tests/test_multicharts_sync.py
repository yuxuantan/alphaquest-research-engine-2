from alphaquest import multicharts_export as desktop
from alphaquest.datasets import DatasetStore
from test_multicharts_reports import source
from test_multicharts_workspace import workspace


def combine(*charts):
    head = workspace().split(b"[Wsp\\Window_0]")[0]
    head = head.replace(b"WindowCount = '1'", f"WindowCount = '{len(charts)}'".encode())
    head = head.replace(b"{0}", "".join(f"{{{i}}}" for i in range(len(charts))).encode())
    for i, chart in enumerate(charts):
        head += f"[Wsp\\Window_{i}]".encode() + chart.split(b"[Wsp\\Window_0]")[1].replace(
            b"Window_0", f"Window_{i}".encode())
    return head


def test_mapping_changes_and_unpinned_reordering(tmp_path, monkeypatch):
    path = tmp_path / "Live.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    def observe(*charts):
        path.write_bytes(combine(*charts))
        return desktop.collect(DatasetStore(tmp_path/"test.db"), source(), path)
    a = workspace().replace(b"unique", b"")
    b = a.replace(b"Value = '2'", b"Value = '4'")
    first = observe(a, b)
    assert [c.field for c in first.changes] == ["Added", "Added"]
    moved = observe(b, a.replace(b"StartDateId = '0'", b"StartDateId = '100'"))
    assert not moved.changes
    assert [x.chart.fingerprint for x in first.books] == [x.chart.fingerprint for x in reversed(moved.books)]
    revised = workspace(account="New").replace(b"unique", b"").replace(b"Value = '2'", b"Value = '3'")
    revised = revised.replace(b"MNQZ6", b"MNQH7").replace(b"MESZ6", b"MESH7").replace(
        b"ResolutionSizeId = '1'", b"ResolutionSizeId = '5'").replace(b"Paper|B", b"Paper|C")
    changed = observe(revised, b)
    assert {c.instance for c in changed.changes} == {first.books[0].chart.instance}
    assert {"Quantity · NumContracts", "Account", "Contract", "Timeframe", "Data2 · Symbol",
            "Mirroring · MultiAccountFollowers"} <= {c.field for c in changed.changes}
    assert "Ambiguous" in observe(a, b.replace(b"Value = '4'", b"Value = '6'")).issues[0]
    assert "Duplicate" in observe(b, b).issues[0]
    assert not observe(b, revised).changes
    assert observe(b).changes[0].field == "Removed"


def test_installed_source_separate_from_checkout(tmp_path, monkeypatch):
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path))
    file = tmp_path/"TS Support/MultiCharts .NET64/StudyServer/Techniques/CS/OFB_Noise_Signal.Strategy.CS"
    file.parent.mkdir(parents=True)
    path = tmp_path/"Live.wsp"
    path.write_bytes(workspace("OFB_Noise_Signal"))
    store = DatasetStore(tmp_path/"test.db")
    file.write_bytes(b"one")
    first = desktop.collect(store, source(), path)
    file.write_bytes(b"two")
    second = desktop.collect(store, source(), path)
    assert second.changes[0].field == "Installed source"
    assert not second.books and any("deployment time unknown" in i for i in second.issues)
    assert first.books[0].chart.source_sha256 == desktop.snapshot(path)[2][0].chart.source_sha256


def test_parameter_profile_and_cosmetic_edits(tmp_path):
    path = tmp_path / "Live.wsp"
    store = DatasetStore(tmp_path/"test.db")
    raw = workspace().replace(b"NumContracts", b"StopFrac")
    path.write_bytes(raw)
    desktop.collect(store, source(), path)
    path.write_bytes(raw.replace(b"Paper", b"Other").replace(b"Value = '2'", b"Value = '3'"))
    fields = {c.field for c in desktop.collect(store, source(), path).changes}
    assert {"Parameter · StopFrac", "Profile"} <= fields
    path.write_bytes(path.read_bytes().replace(b"WRONG", b"OTHER").replace(b"FinishDateId = '0'", b"FinishDateId = '1'"))
    assert not desktop.collect(store, source(), path).changes


def sized(path, quantity):
    if not quantity:
        path.write_bytes(workspace().split(b"\\ChartManager\\")[0].rsplit(b"[", 1)[0])
        return
    raw = workspace(account="Primary").replace(b"Value = '2'", f"Value = '{quantity}'".encode())
    path.write_bytes(raw.replace(b"Value = 'True'", b"Value = 'False'"))
    from test_multicharts_positions import history
    from alphaquest.multicharts_positions import snapshot_path
    chart = desktop.snapshot(path)[2][0].chart
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True, exist_ok=True)
    text = history(chart.fingerprint).replace("NumContracts\t2", f"NumContracts\t{quantity}").replace(
        "\t2\t120", f"\t{quantity}\t120").replace("\t2\t119", f"\t{quantity}\t119")
    if quantity == 3:
        text = text.replace("07T06:", "07T10:").replace("07T07:", "07T11:")
    output.write_text(text)


def two_entries():
    from test_multicharts_reports import actual
    return source(actual(quantity=1, filled=1), actual(id=18, broker_id="A-18", quantity=3, filled=3,
                  generated="2026-12-07T15:59:00Z", final="2026-12-07T15:59:02Z"))


def test_add_change_remove_confirm_and_restart(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app
    from alphaquest import multicharts_audit_api as api
    path = tmp_path/"Test.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    monkeypatch.setattr(api, "read_local", two_entries)
    base = "/api/multicharts-audits/"
    def capture(**kw):
        r = client.post(base+"capture", json=dict(generate=True, **kw))
        assert r.status_code == 200, r.text
        return r.json()
    def confirm(time, revision=0, status=200):
        v = client.get(base+"configuration").json()["versions"][0]
        r = client.post(base+"confirm", json=dict(version=v["id"], revision=revision, eastern=time))
        assert r.status_code == status, r.text
        return r.json()
    for i, (qty, field, date) in enumerate([(1, "Added", "06T18"), (3, "Quantity · NumContracts", "07T09"),
                                            (0, "Removed", "07T14")]):
        with TestClient(create_app(tmp_path/"test.db")) as client:
            sized(path, qty)
            audit = capture()
            if not i:
                first = audit
            assert audit["performance"]["changes"][0]["field"] == field
            retry = capture()
            assert not retry["performance"]["changes"]
            if i:
                assert any("transition time unknown" in issue for issue in retry["performance"]["issues"])
                confirm("2026-12-05T01:00", status=422)
            confirm("2026-11-01T01:30", status=422)
            confirm("2026-12-"+date+":00")
            confirm("2026-12-"+date+":00", status=422)
    with TestClient(create_app(tmp_path/"test.db")) as client:
        assert client.get(base+first["id"]).json() == first
        result = capture(recalculate=first["id"])["performance"]
        assert [(r["expected"], r["finding"]) for r in result["rows"] if r["role"] == "Entry"] == [
            (1, "Matched"), (3, "Matched")]
        assert result["coverage"][0]["chart"]["until"] == "2026-12-07T14:00:00Z"
        assert result["coverage"][1]["chart"]["until"] == "2026-12-07T19:00:00Z"
        confirm("2026-12-07T15:00", revision=1)
        versions = client.get(base+"configuration").json()["versions"]
        assert len(versions) == 3 and len(versions[0]["corrections"]) == 2
        sized(path, 3)
        assert capture()["performance"]["changes"][0]["field"] == "Added"


def test_spanning_position_and_pending_order_are_gaps():
    from datetime import datetime
    from test_multicharts_reports import check, actual, workbook, ENTRY, EXIT
    boundary = datetime.fromisoformat("2026-12-07T12:30:00Z")
    old = workbook(until=boundary)
    new = workbook([*ENTRY[:-1], 3], [*EXIT[:-1], 3], effective=boundary)
    pending = actual(id=99, final=None, state="Working", filled=0, kind="Stop")
    result = check(pending, books=[old, new])
    assert not result["complete"]
    assert any("Order spans" in i for i in result["coverage"][0]["issues"])
    assert any("position opened before" in i for i in result["coverage"][1]["issues"])
    assert not any(r["expected"] == 3 for r in result["rows"])


def test_unsupported_does_not_retire_missing_chart(tmp_path):
    store = DatasetStore(tmp_path/"test.db")
    path = tmp_path/"Test.wsp"
    path.write_bytes(workspace())
    desktop.collect(store, source(), path)
    path.write_bytes(workspace("Unknown"))
    result = desktop.collect(store, source(), path)
    assert result.issues and not result.changes
    path.write_bytes(combine())
    assert desktop.collect(store, source(), path).changes[0].field == "Removed"
    assert not desktop.collect(store, source(), path).changes


def test_prior_sdk_file_is_provisional_and_does_not_follow_a_code_change(tmp_path, monkeypatch):
    from datetime import datetime
    from alphaquest.multicharts_positions import snapshot_path
    from test_multicharts_positions import history
    from test_multicharts_reports import actual, check
    from alphaquest import multicharts_workspace
    path = tmp_path/"Test.wsp"
    path.write_bytes(workspace(account="Primary").replace(b"unique", b""))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(multicharts_workspace, "installed_source", lambda _: "a"*64)
    store = DatasetStore(tmp_path/"test.db")
    digest, _, items, _ = desktop.snapshot(path)
    item, = items
    key = item.previous_key("Test/0/OFB_RelStrength_Signal")
    output = snapshot_path(item.chart).with_name(key+".aqtrades")
    output.parent.mkdir(parents=True)
    output.write_text(history(key))
    initial = desktop.collect(store, source(), path, confirmed_hash=digest,
                              effective=datetime.fromisoformat("2026-12-01T00:00Z"))
    assert initial.books[0].chart.legacy_history and initial.books[0].chart.fingerprint == key
    assert not initial.books[0].chart.installed_source_sha256
    r = check(actual(), books=initial.books)
    assert not r["complete"] and r["rows"][0]["provisional"] == "Matched"
    assert r["rows"][0]["finding"] == "Coverage unknown"
    assert not check(books=initial.books)["totals"].get("Discrepancy")
    monkeypatch.setattr(multicharts_workspace, "installed_source", lambda _: "b"*64)
    changed = desktop.collect(store, source(), path, confirmed_hash=digest,
                              effective=datetime.fromisoformat("2026-12-06T00:00Z"))
    assert len(changed.books) == 1 and not changed.books[0].positions
    assert changed.books[0].chart.installed_source_sha256 == "b"*64


def test_pre_inventory_catalogue_observation_keeps_its_original_key(tmp_path, monkeypatch):
    from datetime import datetime
    from alphaquest import multicharts_workspace
    from alphaquest.multicharts_positions import snapshot_path
    from test_multicharts_positions import history
    path = tmp_path/"Test.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(multicharts_workspace, "installed_source", lambda _: "")
    store = DatasetStore(tmp_path/"test.db")
    digest, _, items, _ = desktop.snapshot(path)
    chart = items[0].chart
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    output.write_text(history(chart.fingerprint))
    desktop.collect(store, source(), path, confirmed_hash=digest, effective=datetime.fromisoformat("2026-12-01T00:00Z"))
    monkeypatch.setattr(multicharts_workspace, "installed_source", lambda _: "b"*64)
    for _ in range(2):
        result = desktop.collect(store, source(), path)
        assert len(result.books) == 1 and result.books[0].chart.fingerprint == chart.fingerprint
        assert result.books[0].chart.legacy_history
        assert result.books[0].chart.effective == datetime.fromisoformat("2026-12-01T00:00Z")


def test_same_signal_and_inputs_different_history_reorder(tmp_path):
    path = tmp_path/"Live.wsp"
    store = DatasetStore(tmp_path/"test.db")
    first = workspace().replace(b"unique", b"")
    second = first.replace(b"CapacityId = '100'", b"CapacityId = '150'")
    path.write_bytes(combine(first, second))
    a = desktop.collect(store, source(), path)
    path.write_bytes(combine(second, first))
    b = desktop.collect(store, source(), path)
    assert len(a.books) == len(b.books) == 2 and not b.changes and not b.issues
    assert [book.chart.instance for book in a.books] == [book.chart.instance for book in reversed(b.books)]


def test_configuration_history_survives_unreadable_mapping(tmp_path, monkeypatch):
    from alphaquest.app import create_app
    from fastapi.testclient import TestClient
    path = tmp_path/"Test.wsp"
    path.write_bytes(workspace())
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    with TestClient(create_app(tmp_path/"test.db")) as client:
        desktop.collect(client.app.state.store, source(), path)
        path.write_bytes(b"truncated")
        data = client.get("/api/multicharts-audits/configuration").json()
        assert data["issues"] and not data["charts"]
        assert len(data["versions"]) == 1 and not data["versions"][0]["removed"]


def test_added_signal_has_independent_timing_and_removal(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app
    from alphaquest import multicharts_audit_api as api
    path = tmp_path/"Test.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    monkeypatch.setattr(api, "read_local", source)
    first = workspace(account="Primary")
    noise = workspace("OFB_Noise_Signal", "Follower").replace(b"unique", b"noise-id")
    base = "/api/multicharts-audits/"
    with TestClient(create_app(tmp_path/"test.db")) as client:
        path.write_bytes(first)
        client.post(base+"capture", json=dict(generate=True, confirmed_hash=desktop.snapshot(path)[0],
                                               effective="2026-12-01T00:00:00Z")).raise_for_status()
        path.write_bytes(combine(noise, first))
        added = client.post(base+"capture", json=dict(generate=True)).json()["performance"]
        assert [(c["instance"], c["field"]) for c in added["changes"]] == [("noise-id", "Added")]
        version, original = client.get(base+"configuration").json()["versions"]
        assert original["confirmed"] and not version["confirmed"]
        confirm = dict(version=version["id"], revision=0, eastern="2099-12-07T06:00")
        assert client.post(base+"confirm", json=confirm).status_code == 422
        client.post(base+"confirm", json=dict(confirm, eastern="2026-12-07T06:00")).raise_for_status()
        path.write_bytes(first)
        removed = client.post(base+"capture", json=dict(generate=True)).json()["performance"]
        assert [(c["instance"], c["field"]) for c in removed["changes"]] == [("noise-id", "Removed")]
        assert client.get(base+"configuration").json()["versions"][-1] == original


def test_local_history_recovery_requires_exact_version_intact_bytes_and_full_interval(tmp_path, monkeypatch):
    import json
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app
    from alphaquest import multicharts_audit_api as api
    from datetime import datetime
    path = tmp_path/"Test.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    monkeypatch.setattr(api, "read_local", two_entries)
    sized(path, 1)
    file = next(tmp_path.rglob("*.aqtrades"))
    base = "/api/multicharts-audits/"
    def capture(**options):
        response = client.post(base+"capture", json=dict(generate=True, **options))
        response.raise_for_status()
        return response.json()
    with TestClient(create_app(tmp_path/"test.db")) as client:
        first = capture(confirmed_hash=desktop.snapshot(path)[0], effective="2026-12-01T00:00Z")
        original = client.get(base+first["id"]+"?download=true").json()["evidence"]
        file.write_text("Error\tAuto Trading enabled\n")
        error = capture(recalculate=first["id"])["performance"]["coverage"][0]
        assert not error.get("archived_from") and any("Auto Trading" in i for i in error["issues"])
        file.unlink()
        extended = two_entries()
        extended.end = extended.captured = datetime.fromisoformat("2026-12-09T17:00:00Z")
        monkeypatch.setattr(api, "read_local", lambda: extended)
        assert "sha256" not in capture()["performance"]["coverage"][0]
        recovered = capture(recalculate=first["id"])["performance"]["coverage"][0]
        assert recovered["archived_from"] == first["id"]
        assert recovered["sha256"] == first["performance"]["coverage"][0]["sha256"]
        with client.app.state.store.connect() as db:
            assert db.execute("SELECT count(*) FROM multicharts_history_sources").fetchone()[0] == 1
            # Deliberately damage the disposable catalogue copy. Do not try a different version.
            original["performance"]["books"][0]["positions"] += "damaged"
            db.execute("UPDATE multicharts_audits SET evidence=? WHERE id=?", (json.dumps(original), first["id"]))
        damaged = capture(recalculate=first["id"])["performance"]["coverage"][0]
        assert "sha256" not in damaged and any("digest mismatch" in i for i in damaged["issues"])


def test_uploaded_sdk_history_cannot_seed_local_recovery(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app
    from alphaquest import multicharts_audit_api as api
    path = tmp_path/"Test.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    monkeypatch.setattr(api, "read_local", two_entries)
    sized(path, 1)
    file = next(tmp_path.rglob("*.aqtrades"))
    text = file.read_text()
    file.unlink()
    base = "/api/multicharts-audits/"
    with TestClient(create_app(tmp_path/"test.db")) as client:
        audit = client.post(base+"capture", json=dict(generate=True, confirmed_hash=desktop.snapshot(path)[0],
                            effective="2026-12-01T00:00Z")).json()
        evidence = client.get(base+audit["id"]+"?download=true").json()["evidence"]
        evidence["performance"]["books"][0].update(error="", positions=text)
        uploaded = client.post(base+"import", json=evidence).json()
        assert uploaded["performance"]["coverage"][0]["sha256"]
        manual = client.post(base+"capture", json=dict(generate=True, performance=evidence["performance"])).json()
        assert manual["performance"]["coverage"][0]["sha256"]
        result = client.post(base+"capture", json=dict(generate=True, recalculate=uploaded["id"])).json()
        assert "sha256" not in result["performance"]["coverage"][0]


def test_exit_after_resize_is_not_unexpected_or_resized_if_new_simulation_is_flat():
    from datetime import datetime
    from test_multicharts_reports import check, actual, workbook, ENTRY, EXIT
    boundary = datetime.fromisoformat("2026-12-07T12:30:00Z")
    old = workbook(until=boundary)
    new = workbook([*ENTRY[:4], "2026-12-07T10:00", 120, 3],
                   [*EXIT[:4], "2026-12-07T11:00", 119, 3], effective=boundary)
    late = actual(id=18, broker_id="A-18", name="Stop Loss", role="Exit", kind="Stop", side="Sell",
                  generated="2026-12-07T12:50:00Z", final="2026-12-07T13:00:03Z")
    result = check(actual(), late, books=[old, new])
    leg, = [r for r in result["rows"] if any(o["id"] == 18 for o in r["orders"])]
    assert leg["finding"] == "Coverage unknown" and leg["expected"] is None
    assert any("Earlier position" in i for i in result["coverage"][1]["issues"])
    assert any(r["expected"] == 3 and r["role"] == "Entry" for r in result["rows"])


def test_later_change_outside_cutoff_does_not_invalidate_earlier_window():
    from datetime import datetime
    from test_multicharts_reports import check, actual, workbook, ENTRY, EXIT
    future = datetime.fromisoformat("2026-12-08T02:00:00Z")
    book = workbook(ENTRY, [*EXIT[:4], "2026-12-08T01:00", 119, 2], until=future)
    result = check(actual(), books=[book])
    assert result["complete"] and result["rows"][0]["finding"] == "Matched"


def test_open_position_across_resize_withholds_overlapping_replacement_trades():
    from datetime import datetime
    from test_multicharts_reports import check, actual, workbook, ENTRY, EXIT
    boundary = datetime.fromisoformat("2026-12-07T12:30:00Z")
    old = workbook(ENTRY, opened=1, closed=0, until=boundary)
    new = workbook([*ENTRY[:4], "2026-12-07T06:45", 120, 3], [*EXIT[:-1], 3], effective=boundary)
    late = actual(id=18, broker_id="A-18", name="Stop Loss", role="Exit", kind="Stop", side="Sell",
                  generated="2026-12-07T12:50:00Z", final="2026-12-07T13:00:03Z")
    result = check(actual(), late, books=[new, old])
    assert [(r["expected"], r["finding"]) for r in result["rows"]] == [(2, "Matched"), (None, "Coverage unknown")]
    assert result["expected"] == 1 and not result["complete"]
    assert result["coverage"][0]["events"] == 0
    assert any("Earlier position" in i for i in result["coverage"][0]["issues"])
