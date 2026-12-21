# QuantLab Step-by-Step Buildout Plan

## Goal

Finish the evidence-first QuantLab app as a reliable local CSV analysis tool.
Each phase has one job, one check, and no work on later phases until the check
passes.

## Status

- Phase 1: done
- Phase 2: done
- Phase 3: done
- Phase 4: done
- Phase 5: done
- Phase 6: done (704 tests pass, Ruff clean on changed files, demo artifacts written)

## Phase 1: Stability gate

- Fix the two full-suite failures: backtest start-cash contract and wheels
  missing top-level modules.
- Run the backtest tests, the clean-install test, and the existing CLI tests.
- Acceptance: all three groups pass.

## Phase 2: Engine cleanup

- Remove duplicated calculation code between `StatisticalEngine.run()` and
  `StatisticalEngine.run_from_plan()`.
- Add an `analyses_run` record so callers can see what was actually computed.
- Keep existing serialization keys and results unchanged.
- Acceptance: statistical engine, evidence, report, and SDK tests pass.

## Phase 3: Evidence output in the main workflow

- Print an evidence summary in the console run output.
- Export `${dataset}_findings.json` from the main CSV run.
- Add a report timestamp/run metadata line that names the findings count.
- Acceptance: focused app/report tests pass, and a sample CSV run writes the
  findings JSON.

## Phase 4: Standalone evidence command

- Add `evidence <file>` to the CLI.
- It runs `StatisticalEngine.run()`, prints a compact findings table, and
  writes `${dataset}_evidence.json` with findings and raw result metadata.
- Accept `--column`, `--window`, `--bootstrap`, `--alpha`, and `--seed`.
- Acceptance: parser tests, command smoke test, and JSON validity pass.

## Phase 5: Documentation and demo assets

- Make the README and user guide match the real CLI commands and outputs.
- Add one repeatable demo script that creates sample OHLCV data, runs the main
  pipeline, overfit checks, simulation, and prints the artifact paths.
- Acceptance: demo script exits 0 and writes all listed artifacts.

## Phase 6: Final verification

- Run the full test suite in the background and wait for the result.
- Run Ruff on all changed files.
- Run the demo script.
- Acceptance: full suite passes, lint on changed files passes, demo artifacts
  exist.

## Out of scope for this pass

- Live trading, broker connections, cloud services, and databases.
- New quantitative models beyond the evidence and overfitting layer.
- Rewriting the scoring engine's heuristics.
