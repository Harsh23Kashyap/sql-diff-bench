# SQL Diff Bench

[Study website](https://harsh23kashyap.github.io/sql-diff-bench/)

Find a small generated database on which two SQL queries return different result bags. This independent study extends one database-generation subproblem from [SQLDriller](https://haoran-ding.github.io/assets/pdf/sqldriller.pdf), rather than reproducing the complete text-to-SQL system.

On 244 corrected query pairs across ten held-out schemas, a fixed edge-case schedule improved schema-macro discovery by **6.94 percentage points** at sixteen attempt slots, with a paired 95% bootstrap interval of **4.25–9.90 pp**. Uniform generation did better at one and two attempts. The schedule did not produce smaller witnesses on average.

The study includes 455 author-corrected pairs, 64 equivalent-wrapper controls, eight replicates and two generation arms. All 519 case records passed independent reconstruction and fresh deterministic reproduction. Three unsupported source schemas remain in the development cohort with zero discovery.

## Use the comparison desk

The static website lets you search all corrected pairs, inspect every saved attempt, compare exact typed tables and outputs, and download a source-bound review manifest. The optional browser scratchpad runs edited read-only SQL in a disposable local worker. Its SQLite 3.54.1 runtime and user experiments are separate from the registered native SQLite 3.53.4 results.

```sh
python3 website/build.py
python3 website/check_projection.py
node website/test_scratch.cjs
python3 -m http.server 8000 --directory dist
```

The full build deliberately checks the recorded native Python/SQLite runtime. To assemble already checked site projections on another machine, without rerunning the experiment:

```sh
python3 website/check_release.py
python3 website/check_projection.py
python3 -c 'import runpy; runpy.run_path("website/build.py")["release"]()'
```

## Verify an exported comparison

```sh
python3 review.py check your-comparison.json --replay
```

This checks the manifest against the saved source record before executing trusted local queries on reconstructed inputs. It rejects modified fields and additional fields. A user scratchpad snapshot has a different schema and is not accepted as registered evidence.

## Research records

- [Protocol](PROTOCOL.md): prospective cohort, budgets, split, comparison and success criterion.
- [Findings](FINDINGS.md): results, negative early-budget results, controls and limitations.
- [Input freeze](results/freeze.json): 76 scientific files frozen before released outcomes.
- [First-output manifest](results/first-output-manifest.json): first outputs protected before fresh reproduction.
- [Independent validation](results/validation.json) and [fresh reproduction](results/reproduction.json).

The selected opening case, `bird-8796`, is a post-run presentation example. It is not a representative sample. A distinguishing input proves disagreement on that input, not natural-language correctness or universal equivalence. Generated values satisfy declared constraints, not all real-world business rules.

The first execution and reproduction outputs are retained separately. Do not overwrite existing result directories to rerun a study; use a new explicitly documented output destination and preserve the original evidence.

## Dependencies and attribution

The core study uses Python’s standard library. Selected upstream helpers are fetched from the pinned author commit by the scripts in `scripts/`; those scripts verify source hashes. No upstream provider clients are required for the witness study.

Derived Spider, BIRD and SQLDriller annotation/schema/witness data is distributed under CC BY-SA 4.0; see [data attribution](data/NOTICE.md). Code is Apache-2.0, with SQLDriller attribution in [third-party notices](THIRD_PARTY_NOTICES.md). Browser runtime and font notices are in [website/BROWSER_NOTICES.md](website/BROWSER_NOTICES.md) and accompany the bundled files.
