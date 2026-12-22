"""Replay a candidate via concrete Z transitions. No call to the DAMA successor oracle."""
from fig3 import *
def replay(g,pi,mask):
    r=g.r
    # Work directly with sets of compatible concrete Z states. Recompute local closure
    # with an independent worklist, using only Def.2; do not consult r.updates.
    def sees(i,l):
        s,a,t=l
        if not a: return s in PROT or OWNER.get(s)==i
        return a=='com' or t==1 or OWNER[s]==i
    def sat(zs,ignore):
        work=list(zs)
        seen=set(work)
        for z in work:
            for l,d in r.Zedges[z].items():
                if ignore(l) and d not in seen:
                    seen.add(d)
                    work.append(d)
        return frozenset(seen)
    def tau(l):return l[0] in TAU
    def local(j,zs):return sat(zs,lambda l:not sees(j,l))
    B=tuple(local(i,[0]) for i in (1,2,3))
    stack=set()
    visited={}
    rc={}
    used={}
    arcs=[]
    requests={}
    targets=[]
    def visit(zs,B,H,nom):
        phases={(r.Z[z][1:]) for z in zs}
        check(len(phases)==1 and all(zs<=b for b in B),'inconsistent phase or estimate')
        q,s,t=phases.pop()
        Y=frozenset(r.Z[z][0] for z in zs)
        check(q==nom and q in r.R and Y,'non-nominal prefix')
        node=Node(Y,q,B,H,s,t)
        i=g.ids[node]
        check(i not in stack,'nonterminating cycle')
        if i in rc:return i
        stack.add(i)
        visited[i]=True
        rank=cost=0
        if not s and Y<=TARGET:
            check(all(not r.Zedges[z] for z in zs),'nonterminal target')
            targets.append(i)
        else:
            check(i in g.out and all(r.Zedges[z] for z in zs),'frontier or deadlock')
            if s:
                owner=OWNER[s]
                k=g.keys[owner,B[owner-1],H,s,t]
                a=pi[k]
                check(used.setdefault(k,a)==a,'key conflict')
                if not t and r.cfg in ('M5','M6'):
                    tag=(POS[s],s if r.cfg=='M6' else '')
                    check(requests.setdefault(tag,a=='com')==(a=='com'),'nonstatic request')
                    if mask is not None: check(int(mask[POS[s]])==(a=='com'),'wrong schedule')
            by=defaultdict(set)
            for z in zs:
                for l,d in r.Zedges[z].items():
                    if l[0] not in TAU and (not s or a==l[1]): by[l].add(d)
            check(len(by)==1 if s else bool(by),'missing successor')
            for l,I in by.items():
                f,u,eta=l
                pre=(f,B) if u=='com' and r.cfg!='M4' else H
                post=tuple(local(j,[r.Zedges[z][l] for z in b if l in r.Zedges[z]]) if sees(j,l) else b
                           for j,b in enumerate(B,1))
                out=f if f in PROT else u if u not in ('','com','-') else ''
                nextq=r.R[nom][out] if out else nom
                nxt=sat(I,tau)
                j=visit(nxt,post,pre,nextq)
                c=r.fee if u=='com' else menu(f)[u] if u else 0
                check(Edge(i,u or f,c,j) in g.out[i],'D and Z disagree')
                arcs.append([i,u or f,c,j])
                rank=max(rank,1+rc[j][0])
                cost=max(cost,c+rc[j][1])
        stack.remove(i)
        rc[i]=rank,cost
        return i
    check(visit(sat([0],tau),B,None,'Q')==0 and targets,'initial/target')
    for i,l,c,j in arcs: check(rc[i][0]>rc[j][0] and rc[i][1]>=c+rc[j][1],'rank or cost')
    check(all(rc[i]==(0,0) for i in targets),'terminal')
    return dict(initial=0,policy=used,extension=pi,rank_cost=rc,targets=sorted(targets),edges=arcs,
                cost=rc[0][1],rank=rc[0][0],requests=[[p,s,int(b)] for (p,s),b in requests.items()])
