"""An exact decomposition solver of the same MILP, specialized to (5).
Binary master h,z. Dual path/cycle cuts from the continuous difference LP.
Only references the current in-memory matrix / graph. No graph generation.
"""
from itertools import combinations
from pysat.solvers import Minisat22
from milp import MILP,check,perf_counter

def optimize(p:MILP):
    t=perf_counter()
    g=p.g
    # All indices are shifted by +1 for the SAT master's literals.
    h=range(1,p.n+1)
    z=[{a:j+1 for a,j in dom.items()} for dom in p.z]
    stats=dict(binary_calls=0,rank_cuts=0,cost_cuts=0,trial_bounds=[])
    with Minisat22() as m:
        add=m.add_clause
        add([h[0]])
        for i in p.F:add([-h[i]])
        for dom in z:
            add(list(dom.values()))
            for x,y in combinations(dom.values(),2):add([-x,-y])
        for k,l,b in p.restrictions:
            x=z[k]['com']
            if l is None:add([x if b else -x])
            else:
                y=z[l]['com']
                add([-x,y])
                add([x,-y])
        for i,a,c,j in g.edges:
            gate=[-h[i]]
            if i in g.kid:gate.append(-z[g.kid[i]][a])
            add(gate+[h[j]])
            if i==j: # Cancel identical r columns in (5).
                add(gate)
                stats['rank_cuts']+=1
        # Fixed binary master: least closed h is w.l.o.g.; inactive rows are
        # redundant by Mr=N+1, Mc=(N+1)*cmax. Each infeasible dual ray below
        # is an activated path exceeding the objective cutoff or a cycle.
        cutoff=p.b
        best=pi=None
        stats['trial_bounds'].append(cutoff)
        while True:
            stats['binary_calls']+=1
            if not m.solve():break
            x=m.get_model()
            choices=[next(a for a,j in d.items() if x[j-1]>0) for d in z]
            cuts=set()
            value=0
            active=set()
            def lp(i,paid,gates):
                nonlocal value
                if i in active:
                    cuts.add(('rank',gates))
                    return
                if cutoff is not None and paid>cutoff:
                    cuts.add(('cost',gates))
                    return
                if i not in g.out:
                    value=max(value,paid)
                    return
                active.add(i)
                if i in g.kid:
                    k=g.kid[i]
                    a=choices[k]
                    e=next(e for e in g.out[i] if e.a==a)
                    lp(e.dst,paid+e.cost,gates+(-z[k][a],))
                else:
                    for e in g.out[i]:
                        lp(e.dst,paid+e.cost,gates)
                active.remove(i)
            lp(0,0,())
            if cuts:
                for reason,cl in sorted(cuts):
                    add(list(cl))
                    stats[reason+'_cuts']+=1
                continue
            best,pi=value,choices
            if value==0:break
            cutoff=value-1
            stats['trial_bounds'].append(cutoff)
        stats.update(m.accum_stats())
    return ('Optimal' if pi is not None else 'Infeasible'),pi,best,perf_counter()-t,stats
