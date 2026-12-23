import base64

from alphaquest.multicharts_market import Archive, digest
from alphaquest.multicharts_parameters import translate, AUDITS
from alphaquest.multicharts_qualification import identity, qualify
from alphaquest.multicharts_workbook import parse_book
from test_multicharts_parameters import example
from test_multicharts_reports import workbook


def test_scope(tmp_path):
    c, model = example(AUDITS["OFB_RelStrength_Signal"])
    market = dict(calendar={"sha256":"a"}, sources=["fixture"])
    def key():
        return identity(c, translate(c, model), [], market)["sha256"]
    original = key()
    c.inputs.update(showValidation="True", MultiAccountInstanceId="another")
    assert key() == original
    c.installed_source_sha256 = "changed"
    assert key() != original
    changed = key()
    c.inputs.update(NumContracts="4")
    assert key() != changed
    quantity = key()
    market["sources"] = ["revised"]
    assert key() != quantity


def test_local_binding(tmp_path):
    book = workbook()
    raw = base64.b64decode(book.xlsx)
    (tmp_path/"test.xlsx").write_bytes(raw)
    ref = parse_book(book)
    replay = dict(ref, settings=dict(tick_size=".25", point_value="2"))
    archive = Archive(None, tmp_path)
    review = dict(signal=book.chart.strategy, scope_sha256="hash", reference_sha256=digest(raw),
                  market_sha256="fixture", file="test.xlsx", source_review="synthetic",
                  data_review="synthetic", session_review="synthetic", execution_review="synthetic")
    archive.manifest = dict(references=[review])
    scope = dict(sha256="hash", scope=dict(code=dict(repository="a", installed="b", installed_wrapper="c")))
    # Supply the same period start and series count for the fixture.
    book.chart.series = [{}]
    ranges = [dict(RangeName="BACK", BackTypeName="Days Back", CapacityId="100", AnchorFinishDate="0")]
    def state():
        return qualify(archive, book.chart, dict(warnings=[]), ranges, scope,
                       dict(sha256="fixture", cutoff=ref["end"]), replay)["state"]
    assert state() == "qualified"
    book.chart.inputs["showValidation"] = "True"
    assert state() == "qualified"
    review["market_sha256"] = "different"
    assert state() == "provisional"
    review["scope_sha256"] = "old"
    assert state() == "version or scope changed"
    scope["scope"]["code"]["installed"] = ""
    assert state() == "source identity unavailable"
