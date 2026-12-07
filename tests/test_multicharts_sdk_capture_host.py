"""Reject foreign/unbound evidence while reading one identified legacy driver."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from verify_multicharts_mirror_scenario import (  # noqa: E402
    LEGACY_SDK_ORDER_HOST_OMISSION_SOURCE, verify_sdk_observer_host,
)


def rows():
    context = dict(Schema=2, Profile="AQ Mirror Qualification", Account="AQ QUAL FOLLOWER A",
                   Contract="qualified-contract", HostProcess=13020, Thread=34, BrokerKey=None)
    return [dict(context, Event="start"), dict(context, Event="baseline-complete"),
            dict(context, Event="changed", BrokerKey="AQ Mirror Qualification|AQ QUAL FOLLOWER A|396")]


def test_stamped_and_exact_legacy_order_rows_keep_their_raw_metadata():
    data = rows()
    assert verify_sdk_observer_host(data, 13020)["legacy_order_rows_without_process_metadata"] == 0
    data[-1].update(HostProcess=0, Thread=0)
    original = deepcopy(data)
    with pytest.raises(ValueError, match="proven legacy context"):
        verify_sdk_observer_host(data, 13020)
    report = verify_sdk_observer_host(data, 13020,
                                     legacy_source_sha256=LEGACY_SDK_ORDER_HOST_OMISSION_SOURCE)
    assert report["legacy_order_rows_without_process_metadata"] == 1
    assert data == original


@pytest.mark.parametrize("change", [
    lambda r: r[0].update(HostProcess=0),
    lambda r: r[1].update(HostProcess=0, Thread=0),
    lambda r: r[-1].update(HostProcess=7976),
    lambda r: r[-1].update(Thread=0),
    lambda r: r[-1].update(Account="AQ QUAL FOLLOWER B"),
    lambda r: r[-1].update(Contract="another-contract"),
    lambda r: r[-1].update(HostProcess=0, Thread=0, Event="claimed-before-sdk"),
    lambda r: r[-1].update(HostProcess=0, Thread=0, BrokerKey=None),
    lambda r: r[-1].update(HostProcess=0, Thread=0, BrokerKey="AQ Mirror Qualification|AQ QUAL FOLLOWER B|396"),
    lambda r: r[-1].update(Event="start"),
    lambda r: r.pop(1),
])
def test_legacy_source_does_not_allow_foreign_or_unbound_records(change):
    data = rows()
    change(data)
    with pytest.raises(ValueError):
        verify_sdk_observer_host(data, 13020,
                                 legacy_source_sha256=LEGACY_SDK_ORDER_HOST_OMISSION_SOURCE)
