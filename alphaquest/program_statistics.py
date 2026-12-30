"""Development diagnostics for the complete final training matrix, including failures."""
from itertools import combinations
from math import e, sqrt
from statistics import NormalDist, fmean, stdev


def sharpe(xs):
    deviation=stdev(xs)
    return fmean(xs)/deviation if deviation else None


def deflated(matrix,trials):
    """Daily, zero benchmark. Use the full count as a sensitivity assumption."""
    ratios={k:sharpe(x) for k,x in matrix.items()}
    usable={k:v for k,v in ratios.items() if v is not None}
    result=dict(trials=trials,defined=len(usable),ratios=ratios,value=None)
    if len(usable)<2 or not stdev(usable.values()):
        return dict(result,reason='Insufficient cross-trial Sharpe dispersion.')
    best=max(usable,key=usable.get)
    xs=matrix[best]
    sr=ratios[best]
    mu=fmean(xs)
    sigma=sqrt(fmean((x-mu)**2 for x in xs))
    skew=fmean(((x-mu)/sigma)**3 for x in xs)
    kurt=fmean(((x-mu)/sigma)**4 for x in xs)
    normal=NormalDist()
    gamma=0.5772156649015329
    hurdle=stdev(usable.values())*((1-gamma)*normal.inv_cdf(1-1/trials)
                                  +gamma*normal.inv_cdf(1-1/(trials*e)))
    variance=1-skew*sr+(kurt-1)*sr**2/4
    result.update(best=best,skew=skew,kurtosis=kurt,hurdle=hurdle,sessions=len(xs))
    if variance<=0 or len(xs)<30:
        return dict(result,reason='Insufficient evidence for the moment adjustment.')
    result['value']=normal.cdf((sr-hurdle)*sqrt((len(xs)-1)/variance))
    return result


def pbo(matrix):
    """Eight equal chronological blocks. Score average daily stressed P&L, ties by midrank."""
    size=len(next(iter(matrix.values())))//8
    result=dict(block_size=size,value=None,splits=[])
    if size<4 or len({tuple(v) for v in matrix.values()})<2:
        return dict(result,reason='Insufficient sessions or distinct return paths.')
    sums={k:[sum(x[i*size:(i+1)*size]) for i in range(8)] for k,x in matrix.items()}
    for inside in combinations(range(8),4):
        train={k:sum(v[i] for i in inside) for k,v in sums.items()}
        test={k:sum(v)-train[k] for k,v in sums.items()}
        winners=[k for k,v in train.items() if v==max(train.values())]
        def rank(k):
            return (sum(t<test[k] for t in test.values())+
                    (1+sum(t==test[k] for t in test.values()))/2)/(len(test)+1)
        result['splits'].append(dict(blocks=list(inside),winners=winners,
                                    below_median=fmean(rank(k)<0.5 for k in winners)))
    result['value']=fmean(row['below_median'] for row in result['splits'])
    return result
