"""Public, non-overwriting entry points for the Fig. 3 experiments."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'scripts'))
from policies import CASES, EXP, CERT, crosscheck, export, read, require, rows
from restore import restore, verify_list

MODEL = '01_Model'
SOLVE = '02_Incremental_MILP'
CHECK = '03_Independent_Verification'
FULL = '06_Full_DAMA_Benchmark'
TABLES = '07_Paper_Tables'
REPORT = '08_Reports'


def run(script, *args, cwd=ROOT, log=None):
    env = dict(os.environ, PYTHONHASHSEED='17', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    cmd = [sys.executable, '-B', str(script), *map(str, args)]
    if log is None:
        subprocess.run(cmd, cwd=cwd, check=True, env=env)
    else:
        with log.open('xb') as out:
            subprocess.run(cmd, cwd=cwd, check=True, env=env, stdout=out)


def new(folder):
    require(folder is not None, 'Pass --out with a new directory')
    folder = folder.resolve()
    folder.mkdir(exist_ok=False, parents=True)
    return folder


def verify_identity(base, series, j):
    name = f'{series}_{j}'
    cfg, _, mask = series.partition('_')
    path = base / CERT / name
    out = base / EXP / name
    meta = read(out / 'result.json')
    graph = read(path / 'partial.json')
    actual = (meta['run'], meta['cfg'], meta['mask'], graph['cfg'], graph['mask'])
    require(actual == (name, cfg, mask or None, cfg, mask or None), 'wrong experiment identity ' + name)
    require(meta['upper'] == meta['lower'] == meta['excluded']+1 == read(path / 'upper.json')['cost'],
            'open interval ' + name)
    proof = read(path / 'lower.json')
    require(proof['excluded_budget'] == meta['excluded'] and proof['result'] == 'UNSAT', 'budget')
    require(meta['fee'] == (None if cfg == 'M3' else 13 if cfg == 'M2' else 2), 'fee')
    data = rows(out/'iterations.csv')
    require([data[0][k] for k in ('budget', 'incumbent_before', 'expanded_states', 'generated_states',
            'generated_edges', 'local_decision_keys')] == ['inf', 'inf', '0', '1', '0', '0'], 'cold start')
    require(data[-2]['outcome'] == 'closed' and data[-1]['outcome'] == 'exclude', 'last two rounds')
    require(len(data) == meta['iterations'] and int(data[-1]['budget']) == meta['excluded'], 'iterations')
    return meta


def check_set(base):
    for tag in CASES + [f'M5_{i:06b}' for i in range(64)]:
        for j in range(1, 4):
            verify_identity(base, tag, j)


def show(base, code, name, model):
    verify_identity(base, name, 1)
    run(code / CHECK / 'check.py', '--base', base, name+'_1')
    files, counts = export(base / CERT / (name+'_1'), model)
    if base == ROOT:
        for k, data in files.items():
            require(data == (ROOT / REPORT / 'M1' / k).read_bytes(), 'derived table ' + k)
    result = read(base / EXP / (name+'_1') / 'result.json')
    print(f"{name} upper = {result['upper']}, budget {result['excluded']} excluded, "
          f"policy = {result['policy_states']} states / {result['policy_edges']} edges, "
          f"rank = {result['rank']}, terminal records by cost = {counts}")


def isolated_code(base):
    # Allowlist of Python files only. No policy, graph or result is copied.
    code = base / 'code'
    for d, names in [(MODEL, ['fig3']), (SOLVE, ['graph','batch','run','milp','exact_milp']),
                     (CHECK, ['check','exclusion','replay','rup','read_lp']),
                     (FULL, ['full']), (TABLES, ['summarize'])]:
        (code/d).mkdir(parents=True)
        for n in names:
            shutil.copyfile(ROOT/d/(n+'.py'), code/d/(n+'.py'))
    return code


def lp_check(code, base):
    # HiGHS on Windows can reject a non-ASCII absolute temporary path.
    # Pass it relative paths, without modifying the archived LP reader.
    wrapper = ("import os,runpy,sys,tempfile;tempfile.tempdir='.';"
               "sys.argv=[sys.argv[1],'.'];runpy.run_path(sys.argv[0],run_name='__main__')")
    subprocess.run([sys.executable,'-B','-c',wrapper,str(code/CHECK/'read_lp.py')],
                   cwd=base, check=True, stdout=subprocess.DEVNULL)


def full_run(base):
    code = isolated_code(base)
    run(code / MODEL / 'fig3.py', cwd=code, log=base/'model.log')
    print('1/4  Cold synthesis in 210 separate processes', flush=True)
    run(code / SOLVE / 'batch.py', '--base', base, cwd=code, log=base/'cold.log')
    check_set(base)
    print('2/4  Replay, lower-bound reconstruction and proof checking', flush=True)
    run(code / CHECK / 'check.py', '--base', base, '--lp', cwd=code, log=base/'checks.log')
    print('3/4  Post-freeze counts in 18 separate processes', flush=True)
    run(code / FULL / 'full.py', '--base', base, cwd=code, log=base/'full.log')
    print('4/4  Tables, matrix readback and policy exports', flush=True)
    run(code / TABLES / 'summarize.py', base, cwd=code, log=base/'summary.log')
    lp_check(code, base)
    (base/'crosscheck.json').write_text(json.dumps(crosscheck(base,code/MODEL),indent=2)+'\n',
                                        encoding='utf8',newline='\n')
    for cfg in CASES:
        files, hist = export(base/CERT/(cfg+'_1'), code/MODEL)
        folder = base/REPORT/cfg
        folder.mkdir(parents=True)
        for f, data in files.items():
            (folder/f).write_bytes(data)
        print(cfg, 'record counts by cost', hist)
    print('New Table II:', base/TABLES/'compact.tex')


def archived(base, bundle):
    restore(bundle, base, 'frozen-210')
    for folder in (CHECK, FULL):
        (base/folder).mkdir(exist_ok=True)
    for name in ('full.csv','gate.json','isolation.json'):
        shutil.copyfile(ROOT/FULL/name, base/FULL/name)
    check_set(base)
    gate = read(base/FULL/'gate.json')
    end = read(base/FULL/'isolation.json')
    counts = rows(base/FULL/'full.csv')
    require(set(gate['frozen']) == {p.name for p in (base/CERT).iterdir()} and end['unchanged'],
            'incomplete gate')
    require(end['gate_sha256'] == hashlib.sha256((base/FULL/'gate.json').read_bytes()).hexdigest(), 'gate')
    require({(r['cfg'], int(r['trial'])) for r in counts} == {(c,j) for c in CASES for j in (1,2,3)}
            and len(counts) == 18, 'full runs')
    require(min(r['start_utc'] for r in counts) > gate['checked_utc']
            and max(r['end_utc'] for r in counts) < end['checked_utc'], 'benchmark order')
    for key, (utc, digest) in gate['frozen'].items():
        frozen = base/CERT/key/'frozen.json'
        require(utc == read(frozen)['utc'] and utc < gate['checked_utc']
                and hashlib.sha256(frozen.read_bytes()).hexdigest() == digest, 'freeze '+key)
    run(ROOT/CHECK/'check.py', '--lp', '--base', base, log=base/'checked.log')
    run(ROOT/TABLES/'summarize.py', base, log=base/'tables.log')
    for name in ('main_18.csv','raw_210.csv','median.csv','fixed64_solved.csv','compact.tex','detail.tex'):
        require((base/TABLES/name).read_bytes() == (ROOT/TABLES/name).read_bytes(), 'table '+name)
    summary = read(ROOT/'summary.json')
    expected = {k:v for k,v in summary.items() if k not in ('crosscheck','raw_HiGHS_M1','raw_HiGHS_M3')}
    require(read(base/'summary.json') == expected, 'summary')
    report = crosscheck(base)
    require(report == summary['crosscheck'], 'physical path counts')
    (base/'crosscheck.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n')
    for cfg in CASES:
        files, hist = export(base/CERT/(cfg+'_1'))
        for name, data in files.items():
            require(data == (ROOT/REPORT/cfg/name).read_bytes(), cfg+' policy export')
    lp_check(ROOT,base)
    require(read(base/CHECK/'lp_check.json') == read(ROOT/CHECK/'lp_check.json'), 'matrix readback')
    print('Verified 210 frozen runs, 70 distinct certificate sets, 18 full-count records and Table II.')


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions.')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=['quick','m1','full','archive','alternative','model','controls'])
    ap.add_argument('--out', type=Path)
    ap.add_argument('--bundle', type=Path)
    a = ap.parse_args()
    if a.mode in ('quick','archive','controls'):
        verify_list(ROOT/'SHA256SUMS',ROOT)
    if a.mode == 'quick':
        show(ROOT, ROOT, 'M1', ROOT/MODEL)
        return
    if a.mode in ('archive','controls'):
        require(a.bundle and a.bundle.is_file(), 'Pass --bundle PATH to the checksummed asset.')
    base = new(a.out)
    if a.mode == 'full':
        full_run(base)
    elif a.mode == 'm1':
        code = isolated_code(base)
        run(code/MODEL/'fig3.py',cwd=code)
        run(code/SOLVE/'run.py','M1','M1_1','--base',base,cwd=code)
        show(base,code,'M1',code/MODEL)
    elif a.mode == 'archive':
        archived(base,a.bundle)
    elif a.mode == 'controls':
        restore(a.bundle,base,'highs-controls')
        for name in ('raw_HiGHS_M1','raw_HiGHS_M3'):
            # Preserve extracted evidence. The original audit writes its own outputs.
            run(ROOT/CHECK/'rup.py',base/EXP/name)
            scratch=base/'rechecked'
            shutil.copytree(base/EXP/name,scratch/EXP/name)
            run(ROOT/CHECK/'check.py','--base',scratch,'--raw',name)
            old = read(base/EXP/name/'postcheck.json')
            fresh = read(scratch/EXP/name/'postcheck.json')
            for k in ('exact_objectives','last_status','lower_bound','verified_upper'):
                require(old[k] == fresh[k],name+' '+k)
            merged = dict(read(base/EXP/name/'timing.json'))
            merged.update({k:old[k] for k in ('last_status','lower_bound','verified_upper')})
            require(merged == read(ROOT/'summary.json')[name], 'control summary')
            print(name,fresh['last_status'],fresh['lower_bound'],fresh['verified_upper'])
    elif a.mode == 'model':
        code = isolated_code(base)
        run(code/MODEL/'fig3.py',cwd=code)
        run(ROOT/MODEL/'export.py',code/MODEL/'model.json',base/'tables')
    elif a.mode == 'alternative':
        run(ROOT/REPORT/'alternative.py',base/'witness')
        files, hist = export(base/'witness')
        for f,data in files.items():
            (base/f).write_bytes(data)
        print('Separate V-C witness, record counts by cost',hist)


if __name__ == '__main__':
    main()
