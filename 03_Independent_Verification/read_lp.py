"""Read the six exported original LPs in HiGHS. This is a matrix check, not a solve."""
from pathlib import Path
import json,sys,csv,tempfile,gzip
import highspy as hp
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
folder=base/'03_Independent_Verification'
def read(p):return json.loads(p.read_bytes())
def integer(x):
    if x!=int(x):raise ValueError(x)
    return int(x)
def test(row,target):
    cfg=row['cfg']
    d=base/'05_Optimality_Certificates'/(cfg+'_1')
    g=read(d/'partial.json')
    cert=read(d/'upper.json')
    target.write_bytes(gzip.decompress((folder/'matrices'/cfg/'budget.lp.gz').read_bytes()))
    m=hp.Highs()
    m.setOptionValue('output_flag',False)
    m.setOptionValue('threads',1)
    if m.readModel(str(target))!=hp.HighsStatus.kOk:raise ValueError('import')
    m.ensureRowwise()
    p=m.getLp()
    A=p.a_matrix_
    assert A.format_==hp.MatrixFormat.kRowwise
    nb=int(row['binary_variables'])
    assert p.num_col_==nb+int(row['continuous_variables']) and p.num_row_==int(row['constraints'])
    assert len(set(p.col_names_))==p.num_col_
    x=[]
    ints,lb,ub,cost=p.integrality_,p.col_lower_,p.col_upper_,p.col_cost_
    for j,n in enumerate(p.col_names_):
        if n.startswith('z'):
            k,l=map(int,n[1:].split('_'))
            v=int(cert['extension'][k]==g['menus'][k][l])
        else:
            rc=cert['rank_cost'].get(n[1:])
            v=int(rc is not None) if n[0]=='h' else (0 if not rc else rc['rC'.index(n[0])])
        assert (ints[j]==hp.HighsVarType.kInteger)==(n[0] in 'hz')
        expected={'h':1,'z':1,'r':len(g['nodes']),'C':len(g['nodes'])*int(row['cmax'])}
        assert 0==lb[j]<=v<=ub[j]==expected[n[0]]
        assert cost[j]==int(n=='C0')
        x.append(v)
    failed=[]
    col,val,ptr=A.index_,A.value_,A.start_
    lo,hi=p.row_lower_,p.row_upper_
    for i in range(p.num_row_):
        activity=sum(integer(val[k])*x[col[k]] for k in range(ptr[i],ptr[i+1]))
        if not lo[i]<=activity<=hi[i]:failed.append((i,activity,integer(lo[i])))
    assert failed==[(p.num_row_-1,-cert['cost'],1-cert['cost'])]
    return dict(cfg=cfg,columns=p.num_col_,rows=p.num_row_,original_nonbudget_rows_satisfied=p.num_row_-1,
                C0=cert['cost'],excluded_budget=cert['cost']-1,only_budget_violated_by=1)
if not __debug__:raise ValueError('enable assertions')
with tempfile.TemporaryDirectory() as tmp:
    results=[test(row,Path(tmp)/'check.lp') for row in csv.DictReader((base/'07_Paper_Tables'/'median.csv').open())]
    (folder/'lp_check.json').write_text(json.dumps(results,indent=2)+'\n',newline='\n')
    print(results)
