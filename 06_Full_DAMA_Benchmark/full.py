"""Post-freeze only. One fresh child process per full traversal. No main-solver import."""
import sys,subprocess,argparse
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'01_Model'))
from fig3 import *

def frozen(base):
    names=[f'M{m}_{j}' for m in range(1,7) for j in range(1,4)]
    names += [f'M5_{i:06b}_{j}' for i in range(64) for j in range(1,4)]
    freeze={}
    for name in names:
        d=base/'05_Optimality_Certificates'/name
        exp=base/'04_Experiments'/name
        f=d/'frozen.json'
        obj=json.loads(f.read_bytes())
        for a,h in obj['hashes'].items():
            check(sha((d if (d/a).exists() else exp)/a)==h,name)
        freeze[name]=(obj['utc'],sha(f))
    return freeze

def run(cfg,j):
    start=utc()
    timer=perf_counter()
    r=Rules(cfg)
    t=perf_counter()
    nodes=[r.v0]
    seen={r.v0}
    types=Counter()
    labels=Counter()
    loops=0
    failure_edges=0
    for v in nodes:
        kind=r.kind(v)
        types[kind]+=1
        # Definition 4, including non-exposed failures if any still have outgoing edges.
        for a,c,w in r.succ(v):
            labels['com' if a=='com' else 'report' if v.s else 'plant']+=1
            loops+=int(w==v)
            failure_edges+=int(kind.startswith('F'))
            if w not in seen:
                seen.add(w)
                nodes.append(w)
    end=perf_counter()
    return dict(cfg=cfg,trial=j,N_full=len(nodes),E_full=sum(labels.values()),N_expandable=types['V1']+types['V2'],
        V1_live=types['V1'],V2=types['V2'],T=types['T'],F_dump=types['F_dump'],F_dead=types['F_dead'],
        F_out=failure_edges,loops=loops,plant=labels['plant'],report=labels['report'],com=labels['com'],
        T_reference=r.t_ref,T_full=end-t,T_total=end-timer,peak_memory=peak(),start_utc=start,end_utc=utc())
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--base',type=Path,default=root)
    ap.add_argument('--child',nargs=2)
    a=ap.parse_args()
    dest=a.base/'06_Full_DAMA_Benchmark'
    if a.child:
        cfg,j=a.child
        check((dest/'gate.json').exists(),'no freeze record')
        print(json.dumps(run(cfg,int(j))))
    else:
        gate=frozen(a.base)
        dest.mkdir(parents=True,exist_ok=True)
        check(not (dest/'gate.json').exists(),'choose a fresh output root')
        save(dest/'gate.json',dict(checked_utc=utc(),frozen=gate))
        rows=[]
        for m in range(1,7):
            for j in range(1,4):
                row=json.loads(subprocess.check_output([sys.executable,__file__,'--base',str(a.base),'--child',f'M{m}',str(j)]))
                print(row,flush=True)
                rows.append(row)
                table(dest/'full.csv',rows)
        check(frozen(a.base)==gate,'main outputs changed')
        save(dest/'isolation.json',dict(checked_utc=utc(),unchanged=True,gate_sha256=sha(dest/'gate.json')))
