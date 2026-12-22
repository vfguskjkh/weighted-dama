"""Direct post-synthesis HiGHS check of the six final budget MILPs.

Run with the project's Python 3.10 environment:
    python verify_final_milps.py PATH_TO_WEIGHTED_DAMA > final_milps.csv

The six matrices are taken from the archived final partial graphs, not
from the complete DAMA. No solver starts, fixed selectors, converted costs,
extra cuts, or modifications to the supplied MILPs are used. The solver
statuses provide numerical corroboration, not formal infeasibility proofs.
"""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import highspy as hp


def require(condition, message):
    if not condition:
        raise ValueError(message)


def test(root, out, limit, only):
    check_dir = root / '03_Independent_Verification'
    summaries = json.loads((check_dir / 'lp_check.json').read_text(encoding='utf-8'))
    require([r['cfg'] for r in summaries] == ['M' + str(i) for i in range(1, 7)], 'Unexpected configurations')
    hashes = {n: h for h, n in (s.split('  ', 1) for s in (root / 'SHA256SUMS').read_text(encoding='utf-8').splitlines())}
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['cfg', 'archived_upper', 'budget', 'rows', 'columns', 'binary_columns', 'solver', 'threads', 'seed', 'limit_s', 'status', 'run_s', 'input_gzip_sha256'])
    all_infeasible = True
    with tempfile.TemporaryDirectory(dir='.') as tmp:
        target = Path(tmp).relative_to(Path.cwd()) / 'model.lp' if Path(tmp).is_absolute() else Path(tmp) / 'model.lp'
        for item in summaries:
            cfg = item['cfg']
            if only and cfg != only:
                continue
            src = check_dir / 'matrices' / cfg / 'budget.lp.gz'
            data = src.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            require(hashes[src.relative_to(root).as_posix()] == digest, cfg+' input checksum')
            target.write_bytes(gzip.decompress(data))
            solver = hp.Highs()
            for key, val in dict(output_flag=False, threads=1, random_seed=17, mip_abs_gap=0.0, mip_rel_gap=0.0, time_limit=float(limit)).items():
                require(solver.setOptionValue(key, val) == hp.HighsStatus.kOk, key)
            require(solver.readModel(str(target)) == hp.HighsStatus.kOk, cfg+' LP read')
            solver.ensureRowwise()
            lp = solver.getLp()
            require(lp.num_col_ == item['columns'] and lp.num_row_ == item['rows'], cfg+' dimensions')
            nb = sum(t == hp.HighsVarType.kInteger for t in lp.integrality_)
            require(nb > 0 and all(t == (hp.HighsVarType.kInteger if n.startswith(('h','z')) else hp.HighsVarType.kContinuous) for n,t in zip(lp.col_names_,lp.integrality_)), cfg+' integrality')
            A = lp.a_matrix_
            start, end = A.start_[lp.num_row_-1], A.start_[lp.num_row_]
            budget = item['excluded_budget']
            require(end == start+1 and lp.col_names_[A.index_[start]] == 'C0' and A.value_[start]==-1 and lp.row_lower_[-1]==-budget and budget+1==item['C0'], cfg+' budget row')
            solver.run()
            status = solver.getModelStatus()
            writer.writerow([cfg, item['C0'], budget, lp.num_row_, lp.num_col_, nb, 'HiGHS '+solver.version(), 1, 17, limit, solver.modelStatusToString(status), round(solver.getRunTime(),6), digest])
            out.flush()
            all_infeasible &= (status == hp.HighsModelStatus.kInfeasible)
    return all_infeasible


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--limit', type=int, default=30, help='Seconds per instance')
    parser.add_argument('--only', choices=['M'+str(i) for i in range(1,7)])
    args = parser.parse_args()
    sys.exit(0 if test(args.root.resolve(), sys.stdout, args.limit, args.only) else 1)
