# Weighted DAMA

Reproduction materials for Yirui Song, *Cost-Optimal Synthesis of Distributed Covert Sensor Attacks with Selective Communication in Discrete-Event Systems*. The scope is the abstract Fig. 3 example. Version 1.0.0 includes the first M1 trial and its optimality certificates for offline verification.

### Table II · Incremental synthesis

| Configuration | Optimum | Expanded S | Generated W | Iterations | Median s |
|:--|--:|--:|--:|--:|--:|
| M1 · Selective, fee 2 | 4 | 2,739 | 6,524 | 105 | 4.889 |
| M2 · Selective, fee 13 | 14 | 879 | 2,384 | 43 | 0.463 |
| M3 · No communication | 14 | 451 | 838 | 20 | 0.129 |
| M4 · No snapshot | 6 | 3,156 | 7,493 | 120 | 7.359 |
| M5 · Fixed rounds | 6 | 5,721 | 12,309 | 137 | 14.529 |
| M6 · Static symbols | 6 | 5,395 | 12,725 | 152 | 21.189 |

From the repository root, use a fresh CPython 3.10.7 environment with assertions enabled. Each `--out` directory must be new.

```sh
python -m pip install -r requirements.txt
python reproduce.py quick
python reproduce.py m1 --out work/m1
python reproduce.py full --out work/full
```

**Quick** verifies M1 cost 4 and excludes budget 3. **m1** synthesizes from the model in a clean process. **full** runs 210 syntheses, verifies them, then enumerates the full DAMA in 18 separate processes and writes `work/full/07_Paper_Tables/compact.tex`. All three commands run without external data.

| Paper result | Evidence and entry point |
|:--|:--|
| Fig. 3 and Table I | [Model and checks](01_Model/README.md) · [G](01_Model/tables/G.csv) · [R](01_Model/tables/R.csv) · [Menus](01_Model/tables/table_I.csv) |
| Algorithm 1 and Eq. (5) | [Code map](02_Incremental_MILP/ALGORITHM.md) · [Driver](02_Incremental_MILP/run.py) · [Rows](02_Incremental_MILP/milp.py) |
| M1 upper and lower bounds | [Verifier](03_Independent_Verification/README.md) · [Trace](04_Experiments/M1_1/iterations.csv) · [Certificates](05_Optimality_Certificates/M1_1/) |
| Enumeration after synthesis | [Gate](06_Full_DAMA_Benchmark/gate.json) · [Full counts](06_Full_DAMA_Benchmark/full.csv) · [Isolation](06_Full_DAMA_Benchmark/isolation.json) |
| Table II and fixed plans | [LaTeX](07_Paper_Tables/compact.tex) · [18 runs](07_Paper_Tables/main_18.csv) · [210 runs](07_Paper_Tables/raw_210.csv) · [64 masks](07_Paper_Tables/fixed64_solved.csv) |
| Section V-B · Direct MILP cross-check | [HiGHS budget checks](03_Independent_Verification/HiGHS_Budget_Checks/README.md) · [Verification script](03_Independent_Verification/HiGHS_Budget_Checks/verify_final_milps.py) · [Results](03_Independent_Verification/HiGHS_Budget_Checks/final_milps.csv) · [M6 extended run](03_Independent_Verification/HiGHS_Budget_Checks/m6_extended.csv) |
| Section V-C | [Synthesized M1 and separate local rule](08_Reports/STRATEGIES.md) · [M1 edges](08_Reports/M1/edges.csv) · [Alternative replay](08_Reports/alternative/records.csv) |

## What the numbers measure

At each expansion, Algorithm 1 adds every optimistic terminal reachable under the current candidate policy to $S$. Table II counts the final infeasibility check as an iteration. For M1, iteration 104 produced a closed policy of cost 4. Iteration 105 excluded budget 3 on the same partial graph.

The original medians use three cold runs per configuration. M1 expands 2,739 of 64,106 states (4.27%) and generates 6,524 (10.18%). Full enumeration counts 94,838 edges. The closed M1 policy has 386 states and 488 edges. Its worst-case cost falls from 6 under either M5 or M6 to 4, a 33.3% reduction for this example.

M5 optimizes all request bits jointly. The independent sweep solves 64 fixed plans three times each. Four masks achieve 6, namely `000101`, `000110`, `001001` and `001010`. Read the bits from left to right in round order `d, a, b, t/r, c, u/s`. A one requires a session. Keep leading zeros when reading the CSV.

## Computing environment

The Table II experiments used Windows 11 x64, an Intel Core i7-1260P with 16 GiB RAM, CPython 3.10.7 and one thread per solver. The driver sets `PYTHONHASHSEED=17` for child processes. The measured interval includes policy replay, budget exclusion and certificate generation within the synthesis loop. It excludes process startup, imports, final metadata and hash writes, independent postchecks and full enumeration. Separate controls ran in the background during parts of M1 trials 1 and 2 and M6 trial 2. See [environment.json](08_Reports/environment.json).

Allow a few seconds for M1 and several minutes for the full workflow on comparable hardware. Preserve the new timings separately. See the [reproduction guide](08_Reports/REPRODUCTION.md) for archived-data verification, resource estimates, mask timings, control results and test scope.

## Independent HiGHS budget checks

The exact decomposition in Section IV-C uses MiniSat for the Boolean master problem and graph traversal to evaluate rank and cost constraints. Glucose independently checks budget exclusion.

After synthesis, HiGHS 1.16.1 directly solved the six saved Big-M MILPs on the final partial graphs with $C_{v_0}\leq U-1$, where $U$ is the cost of the verified winning policy. HiGHS reported infeasibility for M1–M5 within 30 seconds. M6 reached the time limit, leaving feasibility unresolved. A separate run on the same matrix with a 120-second limit reported infeasibility in 37.944 seconds. Both M6 records are retained.

These numerical checks supplement the M1 and M3 controls archived in v1.0.0. Table II excludes the post-synthesis checks. The replay witnesses and independently checked budget-exclusion proofs provide the exact optimality certificates.

The [six-configuration study](03_Independent_Verification/HiGHS_Budget_Checks/README.md) used Linux, CPython 3.10.22, one solver thread and seed 17. To reproduce it, run the commands separately from the repository root on `main`. A timeout yields a nonzero exit code.

```sh
python 03_Independent_Verification/HiGHS_Budget_Checks/verify_final_milps.py . > my_final_milps.csv
python 03_Independent_Verification/HiGHS_Budget_Checks/verify_final_milps.py . --only M6 --limit 120 > my_m6_extended.csv
```

## Minimal proof check

```sh
python 03_Independent_Verification/rup.py 05_Optimality_Certificates/M1_1
```

This uses only the Python standard library and proves unsatisfiability of the supplied CNF. Use `quick` to check its connection to the model and the upper witness.

## Files and integrity

The [repository manifest](SHA256SUMS) covers all distributed files except itself. The two separate [asset digests](08_Reports/ASSET_SHA256SUMS) cover the complete frozen records and direct HiGHS controls. Only M1 trial 1 is duplicated so that the quick check works offline. The cold reproduction requires only the repository and the pinned dependencies.

To verify the archived measurements, download the two ZIP files and `SHA256SUMS` from the [v1.0.0 release](https://github.com/vfguskjkh/weighted-dama/releases/tag/v1.0.0). Place them in an `assets` directory alongside the repository.

- `weighted-dama-v1.0.0-frozen-210.zip` contains the iteration logs, policy witnesses and lower-bound proofs for all 210 trials.
- `weighted-dama-v1.0.0-highs-controls.zip` contains the direct HiGHS controls for M1 and M3.
