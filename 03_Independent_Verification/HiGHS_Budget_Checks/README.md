# Section V-B — independent HiGHS budget checks

This supplement covers the direct numerical checks performed after synthesis. Table II excludes these checks. The independent SAT exclusions and replay witnesses in the main archive provide the exact certificates.

## Inputs and results

Each input is the final partial MILP of one configuration, with the budget row C0 <= U - 1. The six inputs are already in the weighted-dama repository under 03_Independent_Verification/matrices. The script checks the input digests and dimensions. Every solve starts from scratch.

The file final_milps.csv records the first pass with a 30 s limit per instance. HiGHS reported infeasibility for M1 through M5 and reached the time limit for M6. The file m6_extended.csv records a separate M6 run with a 120 s limit, which returned Infeasible in 37.944 s. Both M6 runs use the same input digest. The run_s column gives individual solver times and excludes loading. The recorded environment was Linux, CPython 3.10.22, HiGHS 1.16.1, one solver thread, seed 17.

## Reproduction

Use a Python environment with highspy 1.16.1. Replace REPOSITORY_ROOT below with the path to the weighted-dama repository containing SHA256SUMS and 03_Independent_Verification. Run from a writable directory.

```sh
python verify_final_milps.py REPOSITORY_ROOT > my_final_milps.csv
python verify_final_milps.py REPOSITORY_ROOT --only M6 --limit 120 > my_m6_extended.csv
```

A nonzero exit code can indicate that a solve reached its time limit. Inspect the status column for each model. A timeout leaves feasibility unresolved. Runtime varies with hardware and load.
