"""Algorithm 1. A new process for each configuration, mask and repetition."""
from pathlib import Path
import sys,argparse
root=Path(__file__).resolve().parents[1]
sys.path.extend([str(root/'01_Model'),str(root/'03_Independent_Verification')])
from milp import *
from exact_milp import optimize
from exclusion import from_graph
from replay import replay
def solve(cfg,mask,out,cert):
    started=utc()
    start=perf_counter()
    r=Rules(cfg)
    g=Graph(r)
    init=perf_counter()-start-r.t_ref
    U=None
    L=0
    rows=[]
    with (out/'trace.jsonl').open('w',encoding='utf8',newline='\n') as ev, (out/'iterations.csv').open('w',newline='') as f:
        while U!=0:
            it=len(rows)+1
            b=None if U is None else U-1
            old=U
            t=perf_counter()
            p=MILP(g,b,mask)
            build=perf_counter()-t
            status,pi,obj,dt,stats=optimize(p)
            n,m,s,k=p.n,len(g.edges),len(g.out),len(g.keys)
            O=set()
            rc={}
            rt=gt=0.
            tick=perf_counter()
            if pi is not None:
                O,rc=g.trace(pi)
                check(rc[0][1]==obj,'objective')
                p.witness(pi,rc)
                outcome='frontier' if O else 'closed'
            else:
                check(U is not None,'no incumbent at infeasibility')
                outcome='exclude'
            trace=perf_counter()-tick
            tick=perf_counter()
            # Independent all-path refutation with a different SAT engine.
            test=b if pi is None else obj-1
            proof=from_graph(g,mask,test,cert if pi is None else None) if test>=0 else dict(result='nonnegative')
            et=perf_counter()-tick
            L=max(L,test+1)
            if O:
                tick=perf_counter()
                g.expand(O)
                gt=perf_counter()-tick
            elif pi is not None:
                tick=perf_counter()
                best=replay(g,pi,mask)
                check(best['cost']==obj and rc==best['rank_cost'],'independent replay')
                rt=perf_counter()-tick
                U=best['cost']
                save(cert/'upper.json',best)
            check(U is None or U>=L,'gap')
            print(json.dumps(dict(iteration=it,policy=pi,reached=sorted(rc),expanded=sorted(O),
                        new_states=[n,len(g.V)],new_edges=[m,len(g.edges)],solver=stats,exclusion=proof),
                        separators=(',',':')),file=ev,flush=True)
            row=dict(iteration=it,budget='inf' if b is None else b,incumbent_before='inf' if old is None else old,
              incumbent='inf' if U is None else U,lower_bound=L,expanded_states=s,generated_states=n,generated_edges=m,
              optimistic_frontier_states=p.frontier,reached_optimistic_states=len(O),local_decision_keys=k,
              binary_variables=p.nb,continuous_variables=2*n,constraints=p.nrows,Mr=p.Mr,Mc=p.Mc,
              solver_status=status,objective=obj,outcome=outcome,milp_time=dt,model_time=build,expansion_time=gt,
              trace_time=trace,replay_time=rt,exact_check_time=et,cumulative_time=perf_counter()-start,peak_memory=peak(),
              exact_result=proof['result'],expanded_after=len(g.out),generated_after=len(g.V),edges_after=len(g.edges))
            if not rows:
                w=csv.DictWriter(f,fieldnames=list(row),lineterminator='\n')
                w.writeheader()
            w.writerow(row)
            f.flush()
            rows.append(row)
            if it%20==0 or not O: print(cfg,mask,it,s,n,m,len(O),L,U,round(row['cumulative_time'],2),flush=True)
            if pi is None:break
    check(U==L and (U==0 or b==U-1),'unclosed gap')
    doc=g.export()
    doc['mask']=mask
    (cert/'partial.json').write_text(json.dumps(doc,separators=(',',':'))+'\n',encoding='utf8',newline='\n')
    save(cert/'lower.json',proof)
    totals=lambda key:sum(row[key] for row in rows)
    result=dict(run=out.name,cfg=cfg,mask=mask,start_utc=started,fee=None if cfg=='M3' else r.fee,initial_S=0,initial_W=1,
        initial_U='inf',Z_states=len(r.Z),Z_edges=size(r.Zedges)[1],cmax=r.cmax,lower=L,upper=U,excluded=b,
        S=len(g.out),W=len(g.V),E=len(g.edges),Wopt=p.frontier,keys=len(g.keys),calls=r.calls,iterations=it,
        policy_states=len(best['rank_cost']),policy_edges=len(best['edges']),targets=len(best['targets']),
        policy_keys=len(best['policy']),rank=best['rank'],com_edges=sum(e[1]=='com' for e in best['edges']),
        T_reference=r.t_ref,T_initial_other=init,T_generation=totals('expansion_time'),T_model=totals('model_time'),
        T_MILP=totals('milp_time'),T_trace=totals('trace_time'),T_replay=totals('replay_time'),T_exact=totals('exact_check_time'),
        T_total=perf_counter()-start,peak_memory=peak(),end_utc=utc())
    save(out/'result.json',result)
    hashes={p.name:sha(p) for folder in (out,cert) for p in folder.iterdir() if p.is_file()}
    save(cert/'frozen.json',dict(utc=utc(),hashes=hashes))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cfg',choices=['M'+str(i) for i in range(1,7)])
    ap.add_argument('name')
    ap.add_argument('--mask')
    ap.add_argument('--base',type=Path,default=root)
    a=ap.parse_args()
    if a.mask is not None:check(a.cfg=='M5' and len(a.mask)==6 and set(a.mask)<={'0','1'},'mask')
    out=a.base/'04_Experiments'/a.name
    cert=a.base/'05_Optimality_Certificates'/a.name
    for folder in (out,cert): folder.mkdir(exist_ok=False,parents=True)
    solve(a.cfg,a.mask,out,cert)
