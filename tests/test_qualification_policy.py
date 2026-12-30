from copy import deepcopy

from alphaquest import qualification_policy as policy
from alphaquest.program_nested import measure


def settings(**kwargs):
    inputs=dict(symbol='NQ', paired=False, fits=3, previous=0, limit=15000,
                controls=['reflection'],repetitions=19)
    return policy.snapshot(**dict(inputs,**kwargs))


def rows(path, valid=None, p=None):
    return [dict(id=str(h), rule='a', hold=h, training=measure(path),
                 validation=measure([4000]*10 if valid is None else valid),
                 evidence=policy.evidence(path,['active','quiet']*(len(path)//2),p or settings()))
            for h in policy.HOLDS]


def test_cash_is_a_real_alternative():
    p=settings()
    for path,valid,status in [([None]*60,None,policy.INCONCLUSIVE),
                              ([4000]*60,[1]*3,policy.INCONCLUSIVE),
                              ([4000]*60,[-1]*10,policy.REJECT),
                              ([-1]*60,None,policy.REJECT),
                              ([500]*60,None,policy.FURTHER),
                              ([4000]*40+[-100]*20,None,policy.FURTHER),
                              ([1000000]+[4000]*59,None,policy.FURTHER)]:
        bank=rows(path,valid)
        assert policy.select(bank,p) is None
        assert {r['verdict'] for r in bank}=={status}
    bank=rows([4000]*60)
    assert policy.select(bank,p)['verdict']==policy.QUALIFIED
    assert bank[0]['evidence']['adjusted_tail']==90/4096
    strict=settings(previous=500)
    assert policy.select(rows([4000]*60,p=strict),strict) is None


def test_validation_cannot_reorder_or_promote_weak_neighbors():
    p=settings()
    bank=rows([4000]*60)
    bank[-1]['validation']['net']*=500
    assert policy.select(bank,p)['hold']==3
    bank[1]=rows([-5]*60)[1]
    assert not policy.select(bank,p)
    assert 'Fragile neighboring horizons' in bank[0]['reasons']


def test_policy_identity_and_dependencies():
    p=settings()
    altered=deepcopy(p)
    altered['screen']['minimum_training']-=1
    assert policy.seal(p,'abc',{}, {}, {})!=policy.seal(altered,'abc',{}, {}, {})
    assert p==settings() and 'relative' in p['disabled']
    assert 'relative' in settings(paired=True)['families']
