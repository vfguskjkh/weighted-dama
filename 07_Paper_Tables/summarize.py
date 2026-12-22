"""Generate tables strictly from archived outputs. No solver imports."""
import json,csv,statistics,sys
from pathlib import Path
med=statistics.median
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
dest=base/'07_Paper_Tables'
dest.mkdir(exist_ok=True,parents=True)
def read(p):return json.loads(p.read_bytes())
def records(p):
    with p.open(encoding='utf8') as f:return list(csv.DictReader(f))
def write(name,rows):
    with (dest/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
full=records(base/'06_Full_DAMA_Benchmark'/'full.csv')
checks={row['run']:row for row in records(base/'03_Independent_Verification'/'checks.csv')}
raw=[]
cases=[]
plans=[]
for tag in [f'M{i}' for i in range(1,7)]+[f'M5_{j:06b}' for j in range(64)]:
    trials=[]
    for i in range(1,4):
        name=tag+'_'+str(i)
        exp=base/'04_Experiments'/name
        item=read(exp/'result.json')
        fields=records(exp/'iterations.csv')
        assert item['upper']==item['lower']==item['excluded']+1 and int(checks[name]['RUP'])>0
        assert item['S']==item['calls'] and item['W']==int(fields[-1]['generated_states'])
        for k,c in [('T_generation','expansion_time'),('T_MILP','milp_time'),('T_exact','exact_check_time'),
                    ('T_model','model_time'),('T_trace','trace_time'),('T_replay','replay_time')]:
            assert abs(item[k]-sum(float(r[c]) for r in fields))<1.e-8
        last=fields[-1]
        item.update({key:int(last[key]) for key in ('binary_variables','continuous_variables','constraints','Mr','Mc')})
        item.update(peak_MiB=item['peak_memory']/2**20,RUP=int(checks[name]['RUP']))
        trials.append(item)
        raw.append(item)
    group=[v for v in full if v['cfg']==tag[:2]]
    assert len(group)==3
    res={}
    for k in trials[0]:
        if k.startswith('T_') or k.startswith('peak_'):res[k]=med([row[k] for row in trials])
        elif k not in ['run','start_utc','end_utc']:
            a,b,c=[row[k] for row in trials]
            assert a==b==c
            res[k]=a
    for k in ['N_full','E_full','N_expandable','F_dump','F_dead','T','loops']:
        a,b,c=[int(r[k]) for r in group]
        assert a==b==c
        res[k]=a
    assert res['T']+res['F_dead']+res['F_dump']+res['N_expandable']==res['N_full']
    res.update(expansion_pct=100*res['S']/res['N_full'],generation_pct=100*res['W']/res['N_full'],
        expandable_pct=100*res['S']/res['N_expandable'],edge_pct=100*res['E']/res['E_full'],
        T_full=med([float(r['T_full']) for r in group]),full_peak_MiB=med([int(r['peak_memory'])/2**20 for r in group]))
    if res['mask']:
        res['sessions']=res['mask'].count('1')
        res['max_edit']=res['upper']-res['fee']*res['sessions']
        plans.append(res)
    else:cases.append(res)
write('raw_210.csv',raw)
write('main_18.csv',raw[:18])
write('median.csv',cases)
write('fixed64_solved.csv',plans)
wins=[d['mask'] for d in plans if d['upper']==min(e['upper'] for e in plans)]
assert min(d['upper'] for d in plans)==cases[4]['upper']==cases[5]['upper']
x=dict(cases=cases,three_cold_runs_per_case=True,algorithm='Algorithm 1, exact decomposition of (5)',
    times='component-wise medians in seconds',number_of_cold_runs=len(raw),iterations=sum(r['iterations'] for r in raw),
    winning_masks=wins,plans=plans,fixed64_total_solver_wall_per_pass=[sum(r['T_total'] for r in raw[18+j::3]) for j in range(3)])
if (base/'03_Independent_Verification'/'archive_comparison.json').exists():
    report=read(base/'03_Independent_Verification'/'archive_comparison.json')
    x['crosscheck']=dict(main=report['main'],fixed64_matches=report['fixed64_matches'],fixed_paths=report['fixed_paths'])
for tag in ['M1','M3']:
    d=base/'04_Experiments'/('raw_HiGHS_'+tag)
    if (d/'postcheck.json').exists():
        a=read(d/'postcheck.json')
        x['raw_HiGHS_'+tag]={**read(d/'timing.json'),**{k:a[k] for k in ['last_status','lower_bound','verified_upper']}}
(base/'summary.json').write_text(json.dumps(x,indent=2)+'\n',newline='\n')
titles=[r'Selective ($\lambda=2$)',r'High fee ($\lambda=13$)','No communication','No snapshot','Fixed rounds','Static symbols']
def emit(name,wide,caption,layout,headers,lines,foot):
    env='table*' if wide else 'table'
    tex=[r'% Requires booktabs.',r'\begin{'+env+'}[t]',r'\caption{'+caption+'}',r'\label{tab:figthree-'+name+'}',
        r'\centering\footnotesize',r'\setlength{\tabcolsep}{2.5pt}\renewcommand{\arraystretch}{1.09}',
        r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}'+layout+r'@{}}',r'\toprule',headers+r'\\',r'\midrule']
    for line in lines:tex.append(' & '.join(map(str,line))+r'\\')
    tex += [r'\bottomrule',r'\end{tabular*}\par',r'\smallskip\begin{minipage}{\linewidth}\footnotesize '+foot+
           r'\end{minipage}',r'\end{'+env+'}']
    (dest/(name+'.tex')).write_text('\n'.join(tex)+'\n',newline='\n')
def cols(row,*fields):return [row[k] for k in fields]
emit('compact',False,'Incremental synthesis for the model in Fig.~3','lrrrrr',
     r'Configuration & $B^*$ & $|S|$ & $|W|$ & Iter. & Time (s)',
     [[titles[i],*cols(r,'upper','S','W','iterations'),format(r['T_total'],'.3f')] for i,r in enumerate(cases)],
     r'Algorithm~1 starts with $S=\emptyset$ and $U=\infty$. Times are medians of three cold runs with exact MILP decomposition, including replay and lower-bound checks. The session fee is two unless indicated.')
emit('detail',True,'Partial and full DAMA sizes and independently certified budgets','lrrrrrrrrrrrr',
     r'Case & $B^*$ & Excl. & $|S|$ & $|W|$ & $|E_S|$ & $|W_{\rm opt}|$ & $|R_\pi|$ & $|V|$ & $|E|$ & Exp.\,(\%) & Gen.\,(\%) & MiB',
     [[*cols(r,'cfg','upper','excluded','S','W','E','Wopt','policy_states','N_full','E_full'),
       format(r['expansion_pct'],'.2f'),format(r['generation_pct'],'.2f'),format(r['peak_MiB'],'.1f')] for r in cases],
     r'M1--M6 denote selective requests, high fee, no communication, no payload, fixed rounds and static symbols. Excl.\ is the infeasible budget $B^*-1$. Expansion and generation use $|V|$ as denominator. Memory is the median peak working set. Full graphs were counted only after the synthesis runs were frozen.')
print(x['iterations'],wins,x['fixed64_total_solver_wall_per_pass'])
for r in cases:
    print(r['cfg'],*(f'{r[k]:.5f}' for k in ('expansion_pct','generation_pct','expandable_pct','edge_pct','T_reference','T_generation','T_model','T_MILP','T_trace','T_replay','T_exact','T_total','peak_MiB','T_full','full_peak_MiB')))
