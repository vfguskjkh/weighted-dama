"""No in-process reuse. Run from project root, setting PYTHONHASHSEED=17."""
from pathlib import Path
import subprocess,sys,os,argparse
ap=argparse.ArgumentParser()
ap.add_argument('--base',default='.')
ap.add_argument('--phase',choices=['main','plans','all'],default='all')
ap.add_argument('--resume',action='store_true')
args=ap.parse_args()
base=Path(args.base).resolve()
for cfg,mask in ([(f'M{m}',None) for m in range(1,7)] if args.phase!='plans' else [])+(
        [('M5',format(i,'06b')) for i in range(64)] if args.phase!='main' else []):
    for j in [1,2,3]:
        name='_'.join(filter(None,[cfg,mask,str(j)]))
        if args.resume and (base/'05_Optimality_Certificates'/name/'frozen.json').exists():continue
        cmd=[sys.executable,str(Path(__file__).with_name('run.py')),cfg,name,'--base',str(base)]
        if mask:cmd.extend(['--mask',mask])
        print(name,flush=True)
        subprocess.run(cmd,check=True,env=dict(os.environ,PYTHONHASHSEED='17'))
