# Fig. 3 and Table I

Run `python reproduce.py model --out work/model` from the repository root. This generates a fresh model, both Z exports and validation records under `work/model/code/01_Model`, plus transition tables and Graphviz sources in `work/model/tables`. The figures here are generated from the automata. The final typeset drawing is outside the supplied model materials.

| Object | Initial state | States | Edges | Data |
|:--|:--|--:|--:|:--|
| Plant G | x | 102 | 279 | [arcs](tables/G.csv) · [DOT](tables/G.dot) |
| Nominal reference R | Q | 50 | 137 | [arcs](tables/R.csv) · [DOT](tables/R.dot) |
| Z with sessions | index 0 | 790 | 2,045 | [states](M1_Z.csv) · [arcs](M1_Z_edges.csv) |
| Z without sessions | index 0 | 568 | 1,091 | [states](M3_Z.csv) · [arcs](M3_Z_edges.csv) |

[fig3.py](fig3.py) builds G and R in `machines`. The [JSON export](model.json) records all menus, observations, owners and transitions. `Rules.reference` builds Z over plant state, nominal state, pending event and session phase. Z is a reference for belief updates. The initial DAMA contains a single generated vertex and no expanded vertices.

## Events and fees

| Round | Owned true events | Owner | Additional reports and cost |
|--:|:--|:--|:--|
| 1 | d0, d1 | A3 | None |
| 2 | a0, a1 | A1 | None |
| 3 | b0, b1 | A2 | None |
| 4 | t, r00, r01, r10, r11, ro, r* | A3 | t to a regular r costs 1, t to r* costs 8. Any r to t costs 1. |
| 5 | c0, c1 | A2 | None |
| 6 | u, s0, s1, s* | A1 | u to s0 or s1 costs 1, u to s* costs 6. Any s to u costs 1. |

Each owned event permits identity and deletion (`-`) at zero cost. See [Table I export](tables/table_I.csv) for every individual choice. The uncontrollable hidden events `tau0` and `tau1` have no reporting menu. Protected events `g0, g1, h0, h1, h` are visible to all observers and pass unchanged. Each owner sees its own events. All observers see a session and its phase-one report.

A session is available only in phase zero. It costs 2 in M1 and M4–M6, 13 in M2, and is disabled in M3. A session stores the pending symbol and the pre-session belief tuple in the latest packet. M4 suppresses that snapshot. M5 and M6 impose equality constraints on request bits as described in the [algorithm map](../02_Incremental_MILP/ALGORITHM.md).

## Nominal behavior

`validate` checks the alphabet partition, hidden-cycle condition, terminal targets and report domains. It explores the reachable observer pairs (hidden closure of the plant estimate, nominal state). At each pair it compares the entire enabled observable alphabet in both directions and follows every nominal successor. The initial pair and these successor checks establish equality of the prefix languages. Every estimate is nonempty, avoids `{D0,D1}` and has an enabled event at each constituent plant state. The [M1](M1_validation.json) and [M3](M3_validation.json) records each report 50 observer pairs and 100 constituent plant/reference pairs.
