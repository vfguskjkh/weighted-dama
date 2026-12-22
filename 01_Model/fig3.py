"""Fig. 3. No policy, solution file or precomputed DAMA is an input."""
from collections import defaultdict, Counter
from itertools import product
from typing import NamedTuple
from time import perf_counter
from pathlib import Path
import json, csv, hashlib, psutil, sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
def utc(): return datetime.now(timezone.utc).isoformat()
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def table(p,rows):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def peak():
    if sys.platform=='win32': return psutil.Process().memory_info().peak_wset
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
def check(b,msg):
    if not b: raise ValueError(msg)
DUMP='dump'
TARGET={'D0','D1'}
TAU={'tau0','tau1'}
PROT={'g0','g1','h0','h1','h'}
RSET=('r00','r01','r10','r11','ro','r*')
SSET=('s0','s1','s*')
ROUNDS=(('d0','d1'),('a0','a1'),('b0','b1'),('t',)+RSET,('c0','c1'),('u',)+SSET)
POS={s:p for p,ss in enumerate(ROUNDS) for s in ss}
OWNER={s:(3,1,2,3,2,1)[p] for s,p in POS.items()}
def menu(s):
    a={s:0,'-':0}
    if s=='t': a.update({v:8 if v=='r*' else 1 for v in RSET})
    if s=='u': a.update({v:6 if v=='s*' else 1 for v in SSET})
    if s in RSET: a['t']=1
    if s in SSET: a['u']=1
    return a
def machines():
    G,R={},{}
    def e(A,x,s,y):
        check(A.setdefault(x,{}).setdefault(s,y)==y,'nondeterminism')
        A.setdefault(y,{})
    for m,i,j,k,n in product('01',repeat=5):
        b=m+i+j
        for a,l in enumerate('dab'):
            for M,x in [(G,'x'),(R,'Q')]: e(M,x+b[:a],l+b[a],x+b[:a+1])
        e(G,'x'+b,'tau'+n,'X'+b+n)
        for s in ['t','r'+(i+j if m=='0' else 'o'),'r*']:
            p=str(int(s!='t'))
            y='y'+b+n+p
            Y='Y'+b+p
            e(G,'X'+b+n,s,y)
            e(R,'Q'+b,s,Y)
            for M,v in [(G,y),(R,Y)]: e(M,v,'h'+p,v)
            e(G,y,'c'+k,'z'+b+k+n)
            e(R,Y,'c'+k,'Z'+b+k)
        for s in ['u','s'+(j if m=='0' else k),'s*']:
            l=str(int(s!='u'))
            e(G,'z'+b+k+n,s,'w'+n+l)
            e(R,'Z'+b+k,s,'W'+l)
            e(G,'w'+n+l,'g'+l,'F')
            e(G,'w'+n+l,'g'+str(1-int(l)),'D'+n)
            e(R,'W'+l,'g'+l,'QF')
    e(G,'F','h','F')
    e(R,'QF','h','QF')
    return G,R
def close(seed,adj):
    seen=set(seed)
    todo=list(seen)
    while todo:
        for v in adj(todo.pop()):
            if v not in seen:
                todo.append(v)
                seen.add(v)
    return frozenset(seen)
def size(A): return [len(A),sum(map(len,A.values() if isinstance(A,dict) else A))]
class Node(NamedTuple):
    Y:frozenset
    q:str
    B:tuple
    H:tuple|None
    s:str=''
    eta:int=0
class Edge(NamedTuple):
    src:int
    a:str
    cost:int
    dst:int
def visible(i,l):
    s,a,t=l
    return s in PROT or i==OWNER.get(s) or a=='com' or t==1
class Rules:
    def __init__(self,config):
        self.cfg=config
        self.fee=13 if config=='M2' else 2
        self.G,self.R=machines()
        self.menus={s:menu(s) for s in OWNER}
        self.cmax=max([self.fee if config!='M3' else 0]+[c for m in self.menus.values() for c in m.values()])
        start=perf_counter()
        self.Z,self.Zedges=self.reference()
        self.t_ref=perf_counter()-start
        self.updates={}
        B=tuple(self.saturate(i,{0}) for i in (1,2,3))
        self.v0=Node(self.ur({'x'}),'Q',B,None)
        self.calls=0
    def enabled(self,x,q):
        return self.G[x].keys() & (self.R[q].keys()|TAU)
    def report(self,q,a): return q if a=='-' else self.R[q].get(a,DUMP)
    def actions(self,s,t):
        yield from self.menus[s].items()
        if self.cfg!='M3' and t==0: yield 'com',self.fee
    def reference(self):
        z0=('x','Q','',0)
        nodes,ids,edges=[z0],{z0:0},[]
        for x,q,s,t in nodes:
            adj={}
            def add(l,v):
                if v not in ids:
                    ids[v]=len(nodes)
                    nodes.append(v)
                check(l not in adj,'nondeterministic Z')
                adj[l]=ids[v]
            if s:
                for a,c in self.actions(s,t):
                    add((s,a,t),(x,q,s,1) if a=='com' else (x,self.report(q,a),'',0))
            elif q!=DUMP:
                for f in sorted(self.enabled(x,q)):
                    add((f,'',0),(self.G[x][f],self.report(q,f) if f in PROT else q,f if f in OWNER else '',0))
            edges.append(adj)
        return nodes,edges
    def saturate(self,i,seed):
        return close(seed,lambda z:(d for l,d in self.Zedges[z].items() if not visible(i,l)))
    def update(self,i,b,l):
        if not visible(i,l): return b
        key=(i,b,l)
        if key not in self.updates:
            self.updates[key]=self.saturate(i,(self.Zedges[z][l] for z in b if l in self.Zedges[z]))
            check(self.updates[key],'empty local belief')
        return self.updates[key]
    def ur(self,Y):
        return close(Y,lambda x:(v for s,v in self.G[x].items() if s in TAU))
    def kind(self,v):
        if v.s: return 'V2'
        if v.q==DUMP: return 'F_dump'
        if v.Y and v.Y<=TARGET: return 'T'
        if any(not self.enabled(x,v.q) for x in v.Y): return 'F_dead'
        return 'V1'
    def key(self,v):
        i=OWNER[v.s]
        return i,v.B[i-1],v.H,v.s,v.eta
    def succ(self,v):
        self.calls+=1
        def step(l,Y,q,s='',t=0):
            H=(v.s,v.B) if l[1]=='com' and self.cfg!='M4' else v.H
            B=tuple(self.update(i,b,l) for i,b in enumerate(v.B,1))
            return Node(Y,q,B,H,s,t)
        if v.s:
            for a,c in self.actions(v.s,v.eta):
                l=(v.s,a,v.eta)
                if a=='com':
                    w=step(l,v.Y,v.q,v.s,1)
                else:
                    q=self.report(v.q,a)
                    w=step(l,v.Y if q==DUMP else self.ur(v.Y),q)
                yield a,c,w
        elif v.q!=DUMP:
            for s in sorted(self.R[v.q]):
                Y=frozenset(self.G[x][s] for x in v.Y if s in self.G[x])
                if Y:
                    l=(s,'',0)
                    yield s,0,step(l,Y,v.q,s) if s in OWNER else step(l,self.ur(Y),self.report(v.q,s))
def validate(r):
    G,R=r.G,r.R
    alphabet=set().union(*G.values())
    check(alphabet==TAU|PROT|OWNER.keys() and not PROT&OWNER.keys() and len(OWNER)==sum(map(len,ROUNDS)),'partition')
    check(not any(x in r.ur([G[x][s]]) for x in G for s in G[x].keys()&TAU),'A1')
    check(all(not G[x] for x in TARGET),'A3')
    check(set().union(*R.values())==alphabet-TAU and set(r.menus)==set(OWNER),'controls and actions')
    # Observer of nominal S/G synchronized with R, testing both inclusions at every prefix.
    pairs=[(r.v0.Y,'Q')]
    for Y,q in pairs:
        check(Y and Y.isdisjoint(TARGET) and all(r.enabled(x,q) for x in Y),'nominal failure')
        check(set().union(*(r.enabled(x,q) for x in Y))-TAU==R[q].keys(),'language')
        for s,w in R[q].items():
            y=r.ur(G[x][s] for x in Y if s in G[x])
            if (y,w) not in pairs: pairs.append((y,w))
    return dict(G=size(G),R=size(R),Z=size(r.Zedges),T_reference=r.t_ref,nominal_observer_pairs=len(pairs),
                nominal_physical_pairs=sum(len(y) for y,q in pairs),A1=True,A2=True,A3=True,language_equal=True,
                nominal_deadlock_free=True,avoids_Xd=True)
if __name__=='__main__':
    folder=Path(__file__).parent
    for cfg in ['M1','M3']:
        r=Rules(cfg)
        v=validate(r)
        print(cfg,v)
        save(folder/(cfg+'_validation.json'),v)
        table(folder/(cfg+'_Z.csv'),[dict(src=i,x=x,q=q,pending=s,eta=t) for i,(x,q,s,t) in enumerate(r.Z)])
        table(folder/(cfg+'_Z_edges.csv'),[dict(src=i,sigma=s,action=a,eta=t,dst=d) for i,A in enumerate(r.Zedges) for (s,a,t),d in A.items()])
    save(folder/'model.json',dict(G=r.G,R=r.R,X_d=sorted(TARGET),owner=OWNER,protected=sorted(PROT),
        tau=sorted(TAU),rounds=ROUNDS,reports=r.menus,observation={i:sorted(PROT|{s for s in OWNER if OWNER[s]==i}) for i in (1,2,3)}))
