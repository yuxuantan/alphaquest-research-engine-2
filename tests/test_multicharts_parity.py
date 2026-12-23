from copy import deepcopy
from decimal import Decimal

import pytest

from alphaquest.multicharts_parity import compare
from test_multicharts_replay import run


@pytest.mark.parametrize("key,value", [("signal","Other"), ("price",20119.99), ("side","Buy"),
                                       ("quantity",4), ("at","2025-12-01T15:02:00Z")])
def test_strict_leg_identity(key, value):
    replay = run()
    ref = deepcopy(replay)
    ref["sha256"] = "synthetic"
    result = compare(ref, replay)
    assert result["exact"] and Decimal(result["reference_gross"]) == 120
    ref["events"][1][key] = value
    result = compare(ref, replay)
    assert not result["exact"] and result["matched"] == 1
    assert key in result["rows"][1]["differences"]


def test_empty_and_incomplete():
    replay = run()
    ref = dict(replay, sha256="synthetic", events=[])
    assert not compare(ref, ref)["exact"]
    ref.update(events=replay["events"][:1], open_trades=[1])
    result = compare(ref, replay)
    assert not result["exact"] and "Open positions differ" in result["issues"]
