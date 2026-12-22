"""Serial raw HiGHS runs. No other algorithms or data are consulted."""
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.extend([str(root/'01_Model'),str(root/'03_Independent_Verification')])
from milp import *
from replay import replay
def baseline(cfg,out,limit):
    start=perf_counter()
    r=Rules(cfg)
    g=Graph(r)
    U=None
    logs=[]
    with (out/'highs.log').open('w',encoding='utf8') as f:
        for it in range(1,100000):
            B=None if U is None else U-1
            p=MILP(g,B,None)
            f.write(f'\n===== iteration {it} =====\n')
            status,pi,obj,elapsed=p.highs(f,limit)
            f.flush()
            row=dict(iteration=it,budget=B,expanded_states=len(g.out),generated_states=p.n,generated_edges=len(g.edges),
                  optimistic_frontier_states=p.frontier,local_decision_keys=len(g.keys),binary_variables=p.nb,
                  continuous_variables=2*p.n,constraints=p.nrows,solver_status=status,milp_time=elapsed,
                  reached_optimistic_states=0,objective=obj,incumbent=U,expansion_time=0,replay_time=0,exact_check_time=0,lower_bound=0)
            if pi is not None:
                tick=perf_counter()
                O,rc=g.trace(pi)
                p.witness(pi,rc)
                check(abs(obj-rc[0][1])<1e-4,'objective mismatch')
                row['reached_optimistic_states']=len(O)
                if O:
                    tick=perf_counter()
                    g.expand(O)
                    row['expansion_time']=perf_counter()-tick
                else:
                    best=replay(g,pi,None)
                    row['incumbent']=U=best['cost']
                    row['replay_time']=perf_counter()-tick
                    save(out/'upper.json',best)
                with (out/'trace.jsonl').open('a') as trace:
                    print(json.dumps(dict(iteration=it,pi=pi,O=sorted(O))),file=trace)
            row.update(cumulative_time=perf_counter()-start,peak_memory=peak())
            logs.append(row)
            table(out/'iterations.csv',logs)
            print(it,p.n,len(g.out),status,obj,elapsed,flush=True)
            if pi is None or U==0:break
    save(out/'partial.json',g.export())
    save(out/'timing.json',dict(T_reference=r.t_ref,T_total=perf_counter()-start,limit_per_problem=limit,peak=peak(),utc=utc()))
if __name__=='__main__':
    out=Path(sys.argv[2])
    out.mkdir(parents=True,exist_ok=False)
    baseline(sys.argv[1],out,float(sys.argv[3]))
