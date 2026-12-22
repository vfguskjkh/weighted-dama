"""Post-freeze checker. Regenerates S only, checks concrete Z replay and all stored proofs."""
from pathlib import Path
import sys,tempfile,argparse,gzip
root=Path(__file__).resolve().parents[1]
sys.path.extend([str(root/'01_Model'),str(root/'02_Incremental_MILP')])
from milp import *
from replay import replay
from exclusion import exclude,from_graph
from rup import verify

def load(p):return json.loads(p.read_bytes())
def normal(x):return json.loads(json.dumps(x))

def export_lp(p,folder):
    # Preserve even F edges and the zero-difference rows of self-loops.
    names=['h'+str(i) for i in p.h]+['z%d_%d'%(k,j) for k,d in enumerate(p.z) for j in range(len(d))]
    names+=['r'+str(i) for i in p.h]+['C'+str(i) for i in p.h]
    target=folder/'budget.lp.gz'
    with gzip.open(target,'wt',encoding='ascii',newline='\n') as f:
        f.write('Minimize\n obj: C0\nSubject To\n')
        for m,(eq,rhs,terms) in enumerate(p.rows(),1):
            line=' '.join(('+ ' if a>0 else '- ')+(str(abs(a))+' ' if abs(a)!=1 else '')+names[i] for i,a in terms)
            print(' c'+str(m)+':',line,'=' if eq else '>=',rhs,file=f)
        check(m==p.nrows,'row count')
        print('Bounds',file=f)
        for j in range(p.nb,len(names)):print(' 0 <=',names[j],'<=',p.ub[j],file=f)
        print('Binary',file=f)
        for x in names[:p.nb]:print(' '+x,file=f)
        print('End',file=f)
    return sha(target)

def integrity(base,name):
    cert=base/'05_Optimality_Certificates'/name
    out=base/'04_Experiments'/name
    h=load(cert/'frozen.json')['hashes']
    for f,d in h.items():check(sha((out if (out/f).exists() else cert)/f)==d,(name,f))
    return h
def check_case(base,name,write_lp=False):
    start=perf_counter()
    cert=base/'05_Optimality_Certificates'/name
    out=base/'04_Experiments'/name
    doc=load(cert/'partial.json')
    result=load(out/'result.json')
    mask=doc['mask']
    cfg=doc['cfg']
    r=Rules(cfg)
    g=Graph(r)
    upper=None
    lower=0
    rows=list(csv.DictReader((out/'iterations.csv').open()))
    with (out/'trace.jsonl').open() as f:
        for it,line in enumerate(f,1):
            e=json.loads(line)
            d=rows[it-1]
            b=None if upper is None else upper-1
            check(str(d['budget'])==('inf' if b is None else str(b)) and it==e['iteration']==int(d['iteration']),'budget')
            p=MILP(g,b,mask)
            for k,x in dict(expanded_states=len(g.out),generated_states=p.n,generated_edges=len(g.edges),
                     optimistic_frontier_states=p.frontier,local_decision_keys=len(g.keys),binary_variables=p.nb,
                     continuous_variables=p.n*2,constraints=p.nrows,Mr=p.Mr,Mc=p.Mc).items():
                check(int(d[k])==x,k)
            n,m=p.n,len(g.edges)
            pi=e['policy']
            if pi is None:
                check(it==len(rows) and not e['expanded'] and b is not None,'premature infeasible')
                lower=b+1
            else:
                O,rc=g.trace(pi)
                check(sorted(O)==e['expanded'] and sorted(rc)==e['reached'],'frontier differs')
                check(int(d['objective'])==rc[0][1],'candidate value')
                p.witness(pi,rc)
                lower=max(lower,rc[0][1])
                if O:g.expand(O)
                else:
                    pol=replay(g,pi,mask)
                    check(normal(pol)==load(cert/'upper.json'),'serialized replay')
                    upper=pol['cost']
            check(e['new_states']==[n,len(g.V)] and e['new_edges']==[m,len(g.edges)],'edge origins')
            check(int(d['lower_bound'])==lower and d['incumbent']==('inf' if upper is None else str(upper)),'bounds')
    check(it==len(rows)==result['iterations'] and result['lower']==lower==upper==result['upper'],'final')
    check([result[k] for k in ('S','W','E','Wopt','calls')]==[len(g.out),p.n,len(g.edges),p.frontier,r.calls],'counters')
    check(normal(dict(**g.export(),mask=mask))==doc,'partial graph differs')
    # Reconstruct CNF strictly from the serialized partial, never query the oracle.
    with tempfile.TemporaryDirectory() as temp:
        ans=exclude(doc['nodes'],doc['edges'],doc['menus'],doc['keys'],cfg,mask,b,Path(temp))
    check(ans['cnf_sha256']==sha(cert/'lower.cnf')==load(cert/'lower.json')['cnf_sha256'],'CNF mismatch')
    t=perf_counter()
    nr=verify(cert)
    dur=perf_counter()-t
    lp=''
    if write_lp and mask is None:
        lpdir=base/'03_Independent_Verification'/'matrices'/cfg
        lpdir.mkdir(exist_ok=True,parents=True)
        lp=export_lp(p,lpdir)
        # In the preceding iteration the only row absent is C0 <= U-1.
        p0=MILP(g,None,mask)
        X=p0.witness(pol['extension'],pol['rank_cost'])
        for eq,rhs,row in p0.rows():
            v=sum(a*X[j] for j,a in row)
            check(v==rhs if eq else v>=rhs,'explicit matrix')
        check(X[p0.c[0]]==b+1,'tight')
    return dict(canonical=name,rounds=it,generated=p.n,expanded=r.calls,excluded=b,RUP=nr,proof_time=dur,
                lp_sha256=lp,check_seconds=perf_counter()-start)
def raw_audit(base,name):
    folder=base/'04_Experiments'/name
    cfg=name.rsplit('_',1)[-1]
    t=perf_counter()
    g=Graph(Rules(cfg))
    rows=list(csv.DictReader((folder/'iterations.csv').open()))
    checks=[]
    for line in (folder/'trace.jsonl').read_text().splitlines():
        e=json.loads(line)
        row=rows[e['iteration']-1]
        O,rc=g.trace(e['pi'])
        check(sorted(O)==e['O'],'O')
        p=MILP(g,None,None)
        p.witness(e['pi'],rc)
        cost=rc[0][1]
        check(abs(cost-float(row['objective']))<0.0001,'raw value')
        if cost:from_graph(g,None,cost-1)
        checks.append(cost)
        if O:g.expand(O)
        else:check(normal(replay(g,e['pi'],None))==load(folder/'upper.json'),'raw policy')
    check(normal(g.export())==load(folder/'partial.json'),'raw graph')
    b=max(checks)-1
    lower=from_graph(g,None,b,folder)
    n=verify(folder)
    save(folder/'postcheck.json',dict(exact_objectives=checks,last_status=rows[-1]['solver_status'],lower_bound=b+1,
        verified_upper=load(folder/'upper.json')['cost'] if (folder/'upper.json').exists() else 'inf',
        proof=lower,RUP=n,time=perf_counter()-t,utc=utc()))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',type=Path,default=root)
    parser.add_argument('--raw')
    parser.add_argument('--lp',action='store_true')
    parser.add_argument('names',nargs='*')
    a=parser.parse_args()
    if a.raw:raw_audit(a.base,a.raw)
    else:
        verified={}
        report=[]
        for name in a.names or sorted(p.name for p in (a.base/'05_Optimality_Certificates').iterdir() if p.is_dir()):
            h=integrity(a.base,name)
            k=tuple(h[f] for f in ('trace.jsonl','partial.json','upper.json','lower.json','lower.cnf','lower.drup'))
            if k not in verified:verified[k]=check_case(a.base,name,a.lp)
            else:
                # Every row's non-timing fields are also identical for duplicates.
                def numeric(n):
                    with (a.base/'04_Experiments'/n/'iterations.csv').open() as f:
                        return [{x:y for x,y in d.items() if not x.endswith('_time') and x!='peak_memory'} for d in csv.DictReader(f)]
                ref=verified[k]['canonical']
                check(numeric(name)==numeric(ref),'different run')
                def read(n):
                    return {x:y for x,y in load(a.base/'04_Experiments'/n/'result.json').items()
                            if x not in ('run','start_utc','end_utc','peak_memory') and not x.startswith('T_')}
                check(read(name)==read(ref),'summary')
            report.append(dict(run=name,**verified[k]))
            print(name,verified[k]['RUP'],verified[k]['canonical'],flush=True)
        if not a.names:table(a.base/'03_Independent_Verification'/'checks.csv',report)
