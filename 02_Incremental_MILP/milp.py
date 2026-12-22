"""Section IV-C. Implicit sparse rows, with two solver interfaces."""
from graph import *
class MILP:
    def __init__(self,g,budget,mask):
        self.g=g
        self.b=budget
        self.n=n=len(g.V)
        self.Mr=n+1
        self.Mc=(n+1)*g.r.cmax
        self.h=range(n)
        self.z=[]
        j=n
        for dom in g.dom:
            self.z.append({a:j+i for i,a in enumerate(dom)})
            j+=len(dom)
        self.nb=j
        self.r=range(j,j+n)
        self.c=range(j+n,j+2*n)
        self.ub=[1]*j+[n]*n+[n*g.r.cmax]*n
        self.restrictions=list(groups(g,mask))
        self.F=[i for i,t in enumerate(g.types) if t.startswith('F')]
        self.zero=[i for i,t in enumerate(g.types) if t=='T' or (t[0]=='V' and i not in g.out)]
        self.frontier=len(self.zero)-g.types.count('T')
        self.nrows=1+len(self.F)+2*len(self.zero)+len(self.z)+len(self.restrictions)+3*len(g.edges)+(budget!=None)
    def rows(self):
        # Equality flag, right hand side, coefficients. Inequalities use >=.
        yield True,1,[(0,1)]
        for i in self.F: yield True,0,[(i,1)]
        for i in self.zero:
            yield True,0,[(self.r[i],1)]
            yield True,0,[(self.c[i],1)]
        for d in self.z:yield True,1,[(j,1) for j in d.values()]
        for k,l,b in self.restrictions:
            yield True,b,[(self.z[k]['com'],1)]+([] if l is None else [(self.z[l]['com'],-1)])
        for i,a,c,j in self.g.edges:
            sw=[i]
            if i in self.g.kid:sw.append(self.z[self.g.kid[i]][a])
            for rhs,M,terms in ((1,1,[(j,1)]),(1,self.Mr,[(self.r[i],1),(self.r[j],-1)]),
                                (c,self.Mc,[(self.c[i],1),(self.c[j],-1)])):
                d=dict()
                for col,coef in terms+[(v,-M) for v in sw]:d[col]=d.get(col,0)+coef
                yield False,rhs-M*len(sw),[(v,a) for v,a in d.items() if a]
        if self.b is not None:yield False,-self.b,[(self.c[0],-1)]
    def witness(self,pi,rc):
        # Substitute the integral canonical witness in (5), including inactive edges.
        x=[0]*len(self.ub)
        for k,a in enumerate(pi):x[self.z[k][a]]=1
        for i,(r,c) in rc.items():x[i],x[self.r[i]],x[self.c[i]]=1,r,c
        check(len(pi)==len(self.z) and x[0]==1 and all(0<=a<=b for a,b in zip(x,self.ub)),'bounds')
        check(all(x[i]==0 for i in self.F) and all(x[self.r[i]]==x[self.c[i]]==0 for i in self.zero),'fixed')
        check(self.b is None or x[self.c[0]]<=self.b,'budget')
        for k,l,b in self.restrictions:check(x[self.z[k]['com']]==(b if l is None else x[self.z[l]['com']]),'request restriction')
        for i,a,c,j in self.g.edges:
            d=1-x[i]
            if i in self.g.kid:d+=1-x[self.z[self.g.kid[i]][a]]
            check(x[j]>=1-d and x[self.r[i]]>=1+x[self.r[j]]-self.Mr*d and
                  x[self.c[i]]>=c+x[self.c[j]]-self.Mc*d,'row (5)')
        return x
    def highs(self,log,limit):
        import highspy as hp
        solver=hp.Highs()
        def ok(s):check(s==hp.HighsStatus.kOk,s)
        for key,v in dict(log_to_console=False,threads=1,random_seed=17,mip_abs_gap=0.,mip_rel_gap=0.,
                          time_limit=float(limit)).items():ok(solver.setOptionValue(key,v))
        solver.cbLogging+=lambda e:log.write(e.message)
        ok(solver.addVars(len(self.ub),[0]*len(self.ub),self.ub))
        ok(solver.changeColsIntegrality(self.nb,list(range(self.nb)),[1]*self.nb))
        ok(solver.changeColCost(self.c[0],1.))
        starts,idx,val,lo,hi=[0],[],[],[],[]
        for eq,rhs,row in self.rows():
            lo.append(rhs)
            hi.append(rhs if eq else hp.kHighsInf)
            for j,a in row:
                idx.append(j)
                val.append(a)
            starts.append(len(idx))
        check(len(lo)==self.nrows,'rows')
        ok(solver.addRows(len(lo),lo,hi,len(idx),starts,idx,val))
        t=perf_counter()
        s=solver.run()
        elapsed=perf_counter()-t
        status=solver.modelStatusToString(solver.getModelStatus())
        if status!='Optimal':return status,None,None,elapsed
        ok(s)
        x=solver.getSolution().col_value
        check(all(abs(v-round(v))<1e-6 for v in x[:self.nb]),'fractional')
        pi=[next(a for a,j in d.items() if x[j]>.5) for d in self.z]
        return status,pi,solver.getObjectiveValue(),elapsed
