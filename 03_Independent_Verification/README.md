# What each verification step establishes

Run `python reproduce.py quick` from the repository root. It checks the package manifest and validates M1 trial 1, including its configuration, mask, initial counters and closing budget. The expected initial rank is 14 and the worst cost is 4.

1. [check.py](check.py) checks hashes from `frozen.json` and rebuilds the sequence of partial graphs from the model and the recorded choices. It compares the frontier, vertex and edge ranges, local keys and objective witnesses. It checks the final graph against `partial.json`. This stage shares the model and graph implementation with synthesis.
2. [replay.py](replay.py) follows the concrete reference transitions. It recomputes local closures and packets, enforces one action at each reachable key, retains all environment choices and checks every output prefix against R. It excludes deadlock, cycles, failed states and open frontiers. Each final estimate must be a nonempty subset of the target. The rank and worst cost satisfy the backward recurrences with zero terminal values.
3. [exclusion.py](exclusion.py) constructs a selector-only CNF directly from the serialized partial graph. It includes one-hot choices, communication restrictions and clauses excluding all paths to failure, a cycle or a budget violation. The checker compares the regenerated CNF digest with the archived one and solves the exclusion with Glucose 4.2. M1 budget 3 gives 2,902 variables and 10,282 clauses.
4. [rup.py](rup.py) checks the archived proof by reverse unit propagation through the empty clause. It keeps deleted clauses, which preserves each RUP implication. M1 has 23 additions. The standalone command below checks only the given CNF and proof. It cannot establish the graph encoding or feasibility of the upper witness.
5. [policies.py](../scripts/policies.py) independently traverses exported Z and the retained graph using the standard library. It checks key agreement, actual reachable vertices and edges, concrete trajectories, terminal estimates, fees and ranks. The archive and full workflows do this for all six main solutions and 64 fixed plans, using the first trial of each. This public cross-check requires only the exported model and certificates.

```sh
python 03_Independent_Verification/rup.py 05_Optimality_Certificates/M1_1
```

## Coverage

[checks.csv](checks.csv) contains 210 rows. Repetitions share a verification result only when their traces, partial graphs, upper and lower files, CNFs and proofs have identical hashes. All run manifests and non-timing iteration and result fields are checked. The 70 distinct certificate sets cover 5,955 rounds across the 210 runs. Intermediate cheaper budgets are tested at solve time. Separate permanent proofs cover the final exclusions. Replay of an earlier candidate checks its feasibility and value.

For each main configuration, `check.py --lp` exports the final budget model. [read_lp.py](read_lp.py) imports the six matrices with HiGHS, substitutes the upper witness and checks the domains, objective and row activities. In each case only the tightened budget row fails, by exactly one unit. See [lp_check.json](lp_check.json). The lower proof supplies the exclusion of every cheaper choice.
