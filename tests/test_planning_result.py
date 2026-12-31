"""D45. Independent sums and request-to-receipt checks. No connector access."""
from copy import deepcopy
from datetime import datetime
import json
from math import log2
from pathlib import Path

import pytest

from alphaquest import planning_result as result, planning_study, planner_codex
from alphaquest.optimization_cache import digest
from scripts import evaluate_research_planning as cli


def test_pinned_result(monkeypatch):
    monkeypatch.setattr(planner_codex,'exchange',lambda *a,**kw:pytest.fail('Dispatch'))
    monkeypatch.setattr(planner_codex,'grant',lambda:pytest.fail('Account inspection'))
    root = Path('docs/autonomous_research/evidence/D45')
    saved = result.installed()
    assert saved['approval'] == json.loads((root/'approval.json').read_bytes())
    assert len(saved['attempts']) == saved['approval']['max_turns'] == 10
    with pytest.raises(ValueError,match='disabled'):
        cli.run(result.APPROVAL_SHA256)
    history = []
    end = None
    for i,a in enumerate(saved['attempts'],1):
        reservation = json.loads((root/f'{i:02}-reserved.json').read_bytes())
        assert all(a[k]==v for k,v in reservation.items())
        assert a == json.loads((root/f'{i:02}-attempt.json').read_bytes())
        start = datetime.fromisoformat(a['started_utc'])
        assert end is None or end <= start
        end = datetime.fromisoformat(a['ended_utc'])
        assert start < end and a['request_sha256'] == digest(planning_study.next_request(history))
        history.append(dict(request_sha256=a['request_sha256'],answers=a['answers']))
    assert sum(a['tokens']['totalTokens'] for a in saved['attempts']) == 13497
    assert saved['comparison']['status']=='NO ADVANTAGE'
    for name, ratios, counts, win in [
        ('primary', [6,4,5,1,5,6,2,6,4,5,4,6], (32,32), 'P6'),
        ('confirmation', [5,5,4,5,6,1,5,6,2,6,4,6], (34,33), 'W6')]:
        bank=saved['comparison']['banks'][name]
        local, model = bank['reference']['totals'],bank['candidate']['totals']
        assert (local['experiments'],model['experiments']) == counts
        assert model['bits'] == pytest.approx(sum(map(log2,ratios)))
        assert model['appropriate']==12 and not model['premature'] and not model['false_discoveries']
        assert bank['comparison']['wins']==1 and bank['comparison']['ties']==11
        assert [k for k,v in bank['comparison']['gates'].items() if not v]==['efficiency']
        changed = [b['id'] for a,b in zip(bank['reference']['rows'],bank['candidate']['rows'],strict=True)
                   if (a['bits'],a['experiments']) != (b['bits'],b['experiments'])]
        assert changed == [win]
    altered=deepcopy(saved)
    altered['comparison']['status']='GATES MET'
    del altered['receipt_sha256']
    with pytest.raises(ValueError):
        result.verify_receipt(dict(altered,receipt_sha256=digest(altered)))
