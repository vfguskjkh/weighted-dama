"""Small standalone DRUP checker. Standard library only. Ignore deletions (monotone RUP)."""
from collections import defaultdict
from pathlib import Path
import sys

def verify(folder):
    occ=defaultdict(list)
    units=[]
    def register(cl):
        if len(cl)==1:units.append(cl[0])
        for l in cl: occ[-l].append(cl)
    def conflict(cl):
        todo=units+[-l for l in cl]
        known=set()
        for v in todo:
            if -v in known:return True
            if v in known:continue
            known.add(v)
            for c in occ[v]:
                last=None
                for x in c:
                    if x in known:break
                    if -x not in known:
                        if last is not None:break
                        last=x
                else:
                    if last is None:return True
                    todo.append(last)
        return False
    def parse(line):
        a=list(map(int,line.split()))
        if a[-1]!=0 or any(not 1<=abs(x)<=n for x in a[:-1]):raise ValueError('literal')
        return tuple(dict.fromkeys(a[:-1]))
    with (folder/'lower.cnf').open() as f:
        p,cnf,n,m=f.readline().split()
        n,m=int(n),int(m)
        count=0
        for line in f:
            c=parse(line)
            if not c:raise ValueError('unexpected empty input clause')
            register(c)
            count+=1
        if count!=m or p!='p' or cnf!='cnf':raise ValueError('header')
    checked=0
    with (folder/'lower.drup').open() as f:
        for line in f:
            if line.startswith('d'): continue
            c=parse(line)
            if not conflict(c): raise ValueError((folder,'invalid RUP',checked,c))
            checked+=1
            if not c:return checked
            register(c)
    raise ValueError('empty clause missing')
if __name__=='__main__':
    for name in sys.argv[1:]:print(name,verify(Path(name)),'RUP additions, empty clause derived')
