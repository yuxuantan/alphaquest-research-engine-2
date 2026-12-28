"""M4 causal measurement and admission oracles on the public synthetic bank."""
import pytest
from pydantic import ValidationError

from alphaquest.event_plan import Study, validate
from event_study_fixtures import CASES, upload
from test_research_sessions import portal


def mandate(dataset, **changes):
    return {**dict(version='event-study-is-v1', purpose='After an upside break', dataset_id=dataset['id'],
                   trigger='continuation', latest='09:15', primary=5, clock='America/Chicago',
                   benchmark='paired', endpoint='09:25', commission='0.50', slippage_ticks=0,
                   duration_seconds=180, reserve_seconds=15, storage_mib=64, worker_memory_mib=1024),
            **changes}


def test_admission(portal, monkeypatch):
    client, other = portal
    state = client.app.state
    for case in CASES:
        data = upload(client, case)
        plan = validate(state, Study(**mandate(data)))[0]
        assert plan['plan']['is_bars'] == data['row_count']-55
        assert plan['budget']['executions']==0
        assert len(plan['study']['schedule']) in (6,24)
    def unexpected(*args):
        pytest.fail('Scanned a source before contract checks.')
    monkeypatch.setattr(state.store,'iter_csv',unexpected)
    for change in [dict(clock='UTC'),dict(benchmark=None),dict(primary=6),dict(trigger='python'),
                   dict(volume='future'),dict(worker_memory_mib=True),dict(parent='url')]:
        with pytest.raises(ValidationError):
            Study(**mandate(data,**change))
    for spec in [mandate(other),mandate(data,storage_mib=11),mandate(data,duration_seconds=24)]:
        with pytest.raises(ValueError):
            validate(state, Study(**spec))
