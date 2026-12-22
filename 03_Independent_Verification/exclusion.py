"""Independent exact elimination using all simple paths in the saved relaxation.
No calls to DAMA successors, no import of the MILP code. CNF uses only selectors.
"""
from itertools import combinations
from pysat.solvers import Glucose42
from fig3 import POS,check,sha
import json

def exclude(nodes,edges,menus,keys,cfg,mask,budget,folder=None):
    clauses=[]
    offset=0
    selectors=[]
    first={}
    for dom,key in zip(menus,keys):
        s,t=key[-2:]
        z={a:offset+j+1 for j,a in enumerate(dom)}
        offset+=len(z)
        selectors.append(z)
        clauses.append(list(z.values()))
        clauses.extend([ -u,-v ] for u,v in combinations(z.values(),2))
        if t==0 and cfg in ('M5','M6'):
            v=z['com']
            if mask is not None:clauses.append([v if mask[POS[s]]=='1' else -v])
            else:
                tag=POS[s] if cfg=='M5' else (POS[s],s)
                if tag in first:
                    u=first[tag]
                    clauses.extend([[-u,v],[u,-v]])
                else:first[tag]=v
    out={}
    for i,a,c,j in edges:out.setdefault(i,[]).append((a,c,j))
    stack=set()
    counts=dict(cycle=0,failure=0,over=0,leaves=0)
    def visit(i,rest,path):
        if rest<0:reason='over'
        elif i in stack:reason='cycle'
        elif nodes[i][-2].startswith('F'):reason='failure'
        elif i not in out:
            counts['leaves']+=1
            return
        else:
            stack.add(i)
            k=nodes[i][-1]
            for a,c,j in out[i]:
                visit(j,rest-c,path if k is None else path+[-selectors[k][a]])
            stack.remove(i)
            return
        counts[reason]+=1
        clauses.append(path)
    visit(0,budget,[])
    with Glucose42(bootstrap_with=clauses,with_proof=folder is not None) as s:
        check(not s.solve(),('cheaper policy found',budget))
        result=dict(result='UNSAT',excluded_budget=budget,variables=offset,clauses=len(clauses),paths=counts,stats=s.accum_stats())
        if folder is not None:
            cnf=folder/'lower.cnf'
            proof=folder/'lower.drup'
            with cnf.open('w',newline='\n') as f:
                print('p cnf',offset,len(clauses),file=f)
                for row in clauses:print(*row,0,file=f)
            lines=s.get_proof() or []
            if not lines or lines[-1]!='0': lines.append('0')
            proof.write_text('\n'.join(lines)+'\n',newline='\n')
            result.update(cnf_sha256=sha(cnf),proof_sha256=sha(proof),proof_lines=len(lines))
    return result

def from_graph(g,mask,budget,folder=None):
    return exclude([(v,g.kid.get(i)) for i,v in enumerate(g.types)],g.edges,g.dom,list(g.keys),g.r.cfg,mask,budget,folder)
