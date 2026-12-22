# Reproduction guide

Use the pinned [requirements](../requirements.txt) and the commands in the [README](../README.md). Run from the repository root. The entry point refuses to replace a previous output directory. Keep assertions enabled. A short directory path is recommended on Windows. All timings below are in seconds.

## Choose a workflow

| Command after `python reproduce.py` | What is read | Result |
|:--|:--|:--|
| `quick` | Package manifest, M1 trial 1 and model | Console verification, no persistent output |
| `m1 --out work/m1` | Python sources | Fresh M1 trace, policy, proof and replay |
| `full --out work/full` | Python sources | 18 main runs, 192 mask runs, postchecks, 18 counts, matrices, policies and Table II |
| `model --out work/model` | Python sources | Rebuilt reference exports, validation, transition tables and DOT |
| `alternative --out work/alternative` | Model and the hand rule | Separate witness and execution records |

Allow roughly 100 MiB of working space per complete reproduction, plus the Python environment. A local test from the first solve through the final full-count check took about 3.4 minutes. Startup, machine load, file scanning and postprocessing affect elapsed time. The run uses the pinned libraries in [environment.json](environment.json), including python-sat 1.9.dev27 and HiGHS 1.16.1. MiniSat and Glucose use their bundled defaults. No explicit SAT seed or randomized heuristic is selected. Each solver runs on one thread. HiGHS controls use seed 17 and zero absolute and relative MIP gaps.

The cold driver copies only an explicit list of Python modules into the new output tree. It reconstructs the reference model. Each solve starts with one generated vertex, zero expansions and no incumbent. The full traversal reads the model only after [full.py](../06_Full_DAMA_Benchmark/full.py) has verified the 210 freeze manifests. [gate.json](../06_Full_DAMA_Benchmark/gate.json) records their times and digests. [full.csv](../06_Full_DAMA_Benchmark/full.csv) records the 18 later traversals. [isolation.json](../06_Full_DAMA_Benchmark/isolation.json) binds the gate digest and records a second integrity check. No full graph is serialized or used by synthesis.

## Verify the original measurements offline

Place the two named ZIPs in an `assets` directory next to the repository. Use new output directories.

```sh
python reproduce.py archive --bundle ../assets/weighted-dama-v1.0.0-frozen-210.zip --out work/archive
python reproduce.py controls --bundle ../assets/weighted-dama-v1.0.0-highs-controls.zip --out work/controls
```

The archive command checks the package digest list, exact ZIP member set and every member hash, restores the original directory structure, checks the freeze order, verifies every certificate set and rebuilds all four CSV tables and both LaTeX files. It requires byte equality with the frozen tables. It imports all six LPs and recomputes the physical execution summaries for the six main cases and 64 fixed plans. The control command checks the two archived direct-solver experiments and runs their postchecks on copies.

To restore without a numerical postcheck, use the standard-library helper. Its first argument can also be a confirmed HTTPS asset URL when available. It checks the pinned archive hash before extracting members. No network access is needed with a local path.

```sh
python scripts/restore.py ../assets/weighted-dama-v1.0.0-frozen-210.zip work/restored
python scripts/restore.py ../assets/weighted-dama-v1.0.0-highs-controls.zip work/restored-controls --kind highs-controls
python scripts/exports.py work/restored work/graphs
```

| Digest list | Coverage |
|:--|:--|
| [ORIGINAL_SHA256SUMS](ORIGINAL_SHA256SUMS) | 50 unchanged files, including the [original dependency list](original/requirements.txt) archived for provenance |
| [ASSET_SHA256SUMS](ASSET_SHA256SUMS) | Two ZIP files |
| [FROZEN_SHA256SUMS](FROZEN_SHA256SUMS) | 210 runs with nine files each under directories 04 and 05 |
| [CONTROL_SHA256SUMS](CONTROL_SHA256SUMS) | 17 files for the two direct HiGHS controls |

Every run includes `iterations.csv`, `trace.jsonl` and `result.json` under 04 and `partial.json`, `upper.json`, `lower.json`, `lower.cnf`, `lower.drup` and `frozen.json` under 05. The final file binds the other eight. Original data and new measurements stay in separate trees. The root [summary.json](../summary.json) includes the original cross-check and control summaries. The new `summary.json` contains synthesized results and table inputs. New physical histograms are stored in `crosscheck.json`.

## Interpreting the tables

[compact.tex](../07_Paper_Tables/compact.tex) and [detail.tex](../07_Paper_Tables/detail.tex) use LaTeX with `booktabs`. In M4, "no payload" in the detailed table and "no snapshot" in Table II both refer to the absence of a stored belief snapshot. The session and the subsequent report remain observable.

The [median table](../07_Paper_Tables/median.csv) reports component-wise medians. M5 joint optimization selected `001001` and took 14.529 s at the median. Independently solving all 64 masks gives totals of 12.051, 11.957 and 12.228 s per pass, each the sum of 64 solve intervals excluding process startup. All 64 fixed schedules admit a winning policy. Exactly four attain the minimum worst-case cost of 6, namely `000101`, `000110`, `001001`, and `001010`. Their two sessions cost 4 and their maximum edit cost is 2. The `winning_masks` field in `summary.json` lists exactly the fixed schedules that attain this minimum. The sweep is an independent comparison. Its output is never used to select the joint solution.

In M1, the direct HiGHS control timed out at iteration 49 without a verified upper bound. At the 30 s per-subproblem limit, 1,229 vertices had been expanded and 3,472 generated. An independent post-check on the saved partial graph excluded budget 3, establishing a lower bound of 4. The M3 control verified a cost of 14 and excluded budget 13. The primary results use exact decomposition throughout.

Different solver versions or tie breaking can produce different policies at the same optimum. Verify each new upper witness and its matching lower exclusion separately. Compare local choices, reachable graphs and costs before comparing timings. The original table builder requires agreement across repetitions on non-timing results. Investigate any rejected grouping and retain each original run.

## Verification results

A clean CPython 3.10.7 environment reproduced all 210 synthesis runs (5,955 iterations). All 18 full DAMA counts began after the synthesis results were frozen. All 1,260 trace and certificate files matched the archived bytes. The six decompressed LP matrices and 30 policy exports also matched. The archive check reproduced Table II exactly. The direct HiGHS controls were verified from the saved records. These checks cover the Fig. 3 example.
