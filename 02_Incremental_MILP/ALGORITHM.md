# Algorithm 1 and Eq. (5)

| Step | Implementation | Invariant |
|:--|:--|:--|
| Initialize | [run.solve](run.py), [Graph](graph.py) | `S` is empty, `W` contains only the initial state, `L=0` and `U` is infinite. |
| Build the current relaxation | [MILP.__init__, rows](milp.py) | One selector vector per local key. Failure vertices are disabled. Targets and unexpanded live vertices have zero rank and cost. |
| Optimize | [optimize](exact_milp.py) | MiniSat 2.2 handles the binary master. Longest paths solve the activated difference constraints. |
| Follow and refine | [Graph.trace, Graph.expand](graph.py) | Retain all environment outcomes and the selected report or session. Expand the reached live frontier and generate all of its successors. |
| Certify | [replay](../03_Independent_Verification/replay.py), [exclude](../03_Independent_Verification/exclusion.py) | A closed witness yields an upper bound. Glucose 4.2 checks exclusion independently on the current relaxation. |

## Binary master and continuous rows

The binary variables `h` cover the initial vertex and its active successors. A one-hot `z` selects an action for each key `(owner, local belief, latest packet, pending symbol, phase)`. At phase zero, `groups` links the session bit by round in M5 and by round and symbol in M6. A supplied M5 mask fixes this bit. Report choices stay local.

For an edge from `i` to `j` with fee `w`, set `d=1-h_i` and add `1-z(key,action)` for a decision edge. With `N=|W|` and maximum edge fee `cmax`, the three rows in Eq. (5) are

```text
h_j       >= 1 - d
r_i - r_j >= 1 - (N+1) d
C_i - C_j >= w - (N+1) cmax d
```

The bounds are `0 <= r <= N` and `0 <= C <= N cmax`. These make each inactive row redundant. With selectors fixed one can take the least reachable closure. An active cycle contradicts strict rank descent. On an acyclic closure the least feasible ranks and costs are longest path lengths and maximum path fees to the zero boundary. Integral fees give an integral minimum for `C_0`. `MILP.witness` checks the resulting assignment, including inactive edges.

## Cuts, budgets and the stopping test

An activated initial path into a cycle cannot occur in a terminating policy. An initial path already over budget cannot be repaired by nonnegative future fees. The disjunction of the negated decision literals along either witness excludes every selection inducing that path. Environment transitions are compulsory. A reachable self-loop already supplies a rank cut. The finite master is solved again after adding cuts. A feasible value `v` tightens the cutoff to `v-1`. Exhaustion certifies the best value at the given budget.

The partial graph grows across rounds. The optimization model and solver are rebuilt for each round. Relaxing the frontier to zero permits every full feasible policy to restrict to the partial graph. Thus infeasibility there rules out the same budget in the full model. After a closed replay with value `U`, the next budget is `U-1`. Final exclusion at this budget and the witness establish optimality. No precomputed DAMA, selector, bound, certificate or full-count file enters synthesis.

[baseline.py](baseline.py) is the separate direct HiGHS interface to the same rows. In M1, the direct HiGHS control timed out at iteration 49 without a verified upper bound. At the 30 s per-subproblem limit, 1,229 vertices had been expanded and 3,472 generated. An independent post-check on the saved partial graph excluded budget 3, establishing a lower bound of 4. The M3 control verified a cost of 14 and excluded budget 13.
