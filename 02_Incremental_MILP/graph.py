"""Only expand adds DAMA vertices, edges or selectors, after the single initial state."""
from fig3 import *
class Graph:
    def __init__(self,r):
        self.r=r
        self.V=[]
        self.ids={}
        self.types=[]
        self.out={}
        self.keys={}
        self.kid={}
        self.dom=[]
        self.edges=[]
        self.add(r.v0)
    def add(self,v):
        if v not in self.ids:
            self.ids[v]=len(self.V)
            self.V.append(v)
            self.types.append(self.r.kind(v))
        return self.ids[v]
    def expand(self,O):
        check(O and all(self.types[i] in ('V1','V2') and i not in self.out for i in O),'invalid expansion')
        for i in sorted(O):
            v=self.V[i]
            es=[Edge(i,a,c,self.add(w)) for a,c,w in self.r.succ(v)]
            labels=[e.a for e in es]
            if v.s:
                check(labels==[a for a,c in self.r.actions(v.s,v.eta)],'incomplete menu')
                k=self.r.key(v)
                if k not in self.keys:
                    self.keys[k]=len(self.dom)
                    self.dom.append(labels)
                t=self.kid[i]=self.keys[k]
                check(self.dom[t]==labels,'inconsistent domain')
            else:
                check(set(labels)==set().union(*(self.r.enabled(x,v.q) for x in v.Y))-TAU,'environment omitted')
            check(es and len(set(labels))==len(labels),'empty or duplicate edge')
            self.out[i]=es
            self.edges.extend(es)
        check(self.r.calls==len(self.out),'extra successor access')
        check(set(range(len(self.V)))=={0}|self.out.keys()|{e.dst for e in self.edges},'W')
    def trace(self,pi):
        path=set()
        O=set()
        rc={}
        def visit(i):
            check(i not in path and not self.types[i].startswith('F'),'cycle or failure')
            if i in rc: return rc[i]
            path.add(i)
            r=c=0
            if i in self.out:
                for e in self.out[i]:
                    if i in self.kid and e.a!=pi[self.kid[i]]: continue
                    a,b=visit(e.dst)
                    r,c=max(r,1+a),max(c,e.cost+b)
                check(r,'dead end')
            elif self.types[i]!='T': O.add(i)
            path.remove(i)
            rc[i]=r,c
            return r,c
        visit(0)
        return O,rc
    def export(self):
        beliefs,packets={},{}
        def bid(b):return beliefs.setdefault(b,len(beliefs))
        def hid(h):
            if h is None:return None
            k=(h[0],tuple(map(bid,h[1])))
            return packets.setdefault(k,len(packets))
        nodes=[[sorted(v.Y),v.q,list(map(bid,v.B)),hid(v.H),v.s,v.eta,self.types[i],self.kid.get(i)] for i,v in enumerate(self.V)]
        keys=[[i,bid(b),hid(h),s,t] for i,b,h,s,t in self.keys]
        return dict(nodes=nodes,keys=keys,menus=self.dom,beliefs=[sorted(b) for b in beliefs],packets=list(packets),
                    edges=self.edges,initial=0,expanded=list(self.out),cfg=self.r.cfg)

def groups(g,mask):
    """Extra equalities only on request bits at eta=0. Return k, reference k or None, rhs."""
    first={}
    for (_,_,_,s,t),k in g.keys.items():
        if t:continue
        if mask is not None:
            yield k,None,int(mask[POS[s]])
        elif g.r.cfg in ('M5','M6'):
            tag=(POS[s],s if g.r.cfg=='M6' else None)
            j=first.setdefault(tag,k)
            if j!=k: yield k,j,0
