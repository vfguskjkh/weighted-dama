# Section V-C · Two local policies

## M1 trial 1, synthesized by Algorithm 1

The frozen [upper witness](../05_Optimality_Certificates/M1_1/upper.json) uses 129 reachable local keys, split across A1, A2 and A3 as 68, 38 and 23. The [decision table](M1/decisions.csv) gives the exact local implementation. A key contains an owner, a belief index, the latest packet index (blank if empty), a pending symbol and a phase. Look up the indices in [partial.json](../05_Optimality_Certificates/M1_1/partial.json). Node and key numbers are local to this certificate.

| Physical prefix class | Session in the retained graph | Global records | Total fee per record |
|:--|:--|--:|--:|
| d0, either c value | A3 at the first branch | 72 | 4 |
| d1, c0 | A2 on c0 | 36 | 4 |
| d1, c1 | None | 36 | 2 |

These rows describe the executions after replay. The decision inputs are precisely the local keys. Keys 6–11 request at A3, and 15 and 17 request at A2. Eight requesting keys induce 20 session edges because several vertices can share a key. The d, a, b and c symbols are reported unchanged. At the first branch every r becomes t and t becomes the designated regular r. At the second branch every s becomes u and u becomes s0 or s1. Each record pays for two unit edits.

The [386 nodes](M1/nodes.csv) and [488 edges](M1/edges.csv) form the closed policy graph. It starts at vertex 0 with rank 14 and cost 4. All 21 terminal vertices have estimate `{D0,D1}`. In [records.csv](M1/records.csv), record 0 contains a session and two edits, while record 75 has just the two edits. Each represents both hidden branches. The 144 records split into 108 costing 4 and 36 costing 2. The corresponding 288 physical executions split into 216 and 72, respectively. The [DOT source](M1/policy.dot) labels vertices with their original IDs, ranks and costs to go.

## Separate hand-specified policy

The following local rule was reconstructed for the second Section V-C example. It is a separate feasible witness under M1. It was added during artifact preparation and never supplied to Algorithm 1.

* Report d, a, b and c unchanged.
* At the first branch, A3 reads the mode from its own belief restricted to the pending symbol and pre-session phase. For mode 0 request a session. For mode 1 proceed directly. Report any r as t. Report t as `ro` without a session or as `r_ij` using the early packet's A1 and A2 beliefs.
* At the second branch, A1 requests exactly when its latest packet is empty. Report every s as u. On u, read the packet tag. An early packet supplies j from A2's belief, giving `s_j`. A late packet supplies k from A2's belief, giving `s_k`. A1 has no global mode input.

[alternative.py](alternative.py) decodes a coordinate only when every compatible Z state gives the same bit. It checks all decisions with the same local key for agreement and compares the selected edge multiset, ranks, costs and terminal estimates against a separate concrete replay. Run `python reproduce.py alternative --out work/alternative`.

| Witness | States | Edges | Keys | Terminal vertices | Initial rank | Cost | Records |
|:--|--:|--:|--:|--:|--:|--:|:--|
| M1 trial 1 | 386 | 488 | 129 | 21 | 14 | 4 | 108 at 4, 36 at 2 |
| Hand rule | 489 | 552 | 147 | 60 | 14 | 4 | 144 at 4 |

The [hand-rule report](alternative/witness/result.json), [decisions](alternative/decisions.csv), [edges](alternative/edges.csv) and [records](alternative/records.csv) use their own indices. The associated partial graph also contains unselected siblings. Only the retained graph is counted above. Optimality follows from the separately verified M1 budget-3 exclusion. The hand-rule replay alone establishes feasibility.
