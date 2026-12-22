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
    assert {"Quantity ? NumContracts", "Account", "Contract", "Timeframe", "Data2 ? Symbol",
            "Mirroring ? MultiAccountFollowers"} <= {c.field for c in changed.changes}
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
    assert first.books[0].chart.source_sha256 == second.books[0].chart.source_sha256


def test_parameter_profile_and_cosmetic_edits(tmp_path):
    path = tmp_path / "Live.wsp"
    store = DatasetStore(tmp_path/"test.db")
    raw = workspace().replace(b"NumContracts", b"StopFrac")
    path.write_bytes(raw)
    desktop.collect(store, source(), path)
    path.write_bytes(raw.replace(b"Paper", b"Other").replace(b"Value = '2'", b"Value = '3'"))
    fields = {c.field for c in desktop.collect(store, source(), path).changes}
    assert {"Parameter ? StopFrac", "Profile"} <= fields
    path.write_bytes(path.read_bytes().replace(b"WRONG", b"OTHER").replace(b"FinishDateId = '0'", b"FinishDateId = '1'"))
    assert not desktop.collect(store, source(), path).changes
