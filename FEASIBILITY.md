# SQL Diff Bench — source intake

The planned direction is counterexample generation for SQL validation, grounded in *Automated Validating and Fixing of Text-to-SQL Translation with Execution Consistency* (SIGMOD2025, DOI10.1145/3725271), coauthored by Jinyang Li. The author-hosted 28-page PDF is acquired with SHA25682bd0acc6bbfe5716200a2705d1555c0cb386f0f99714859b2dd63cbcf344117. All1654physical text lines and all12numberedfigures have now been read/visually inspected. Twenty-three selected source paths are fully read; remaining relevant helpers still need reading. This is not a claim to have read all795repository blobs.

The author artifact is SJTU-IPADS/SQLDriller at commit651401923af77db68f7f32b060f57da1b8e1e444. Its complete Git tree inventory has795blobs and is not truncated. No dependency driver or SQL benchmark has been executed. The repository Apache2.0 license and README are fully read; further helper reading and input checks remain before reuse.

The archived project card mixes unrelated source leads: arXiv2504.05419 is the coauthored hidden-state self-verification paper, not SQLDriller; arXiv2312.05516 concerns Pensieve. Preserve those leads as history, but ground this project in the verified SQLDriller DOI and author artifact. The official publication page confirms authorship. No application submission, SOP mention, prior contact, available position or unpaid-work eligibility is inferred.

The initial reading establishes execution consistency as a necessary rather than sufficient condition. SQLDriller uses candidate SQL differences and solver-generated databases, then asks a language model to execute the natural-language intent. Witnessing two SQL queries disagree does not by itself establish which interpretation of the natural-language question is correct. The future application must keep these claims distinct.

A proposed extension is a constraint-aware database witness scheduler under equal execution budget, with explicit NULL, duplicate, empty and tie cases. This is not yet an experimental protocol: first read the full paper and relevant artifact, verify licenses and identify released comparable query pairs, semantics and constraints. A useful UI would show concrete input tables, both executed results and row-level differences, with a checked witness export. No benefit is assumed before measurement. No second model job is started while Rajesh's collection uses local resources.


## Source findings before any benchmark

The pinned implementation uses the same necessary-condition distinction as the paper. Its hybrid checker can return an equivalence-style tag after finite test-suite execution or an unavailable/failed bounded checker; this is not a universal equivalence proof. The code first tries bound3, falls back to an existing test suite, then bound10; the diagram describes an increasing bound loop. These are source observations, not newly measured defects.

The selected minimizer preserves at least one row per table, checks query disagreement, and follows foreign-key relationships when removing rows. Allowing a table to become empty while checking actual integrity constraints is a possible readability extension, separate from better witness discovery. The result comparator permits column permutations and approximate numeric normalization; any strict positional comparator used here must be labeled as an adaptation. Its eval-based value parsing and provider clients will not be blindly imported or executed.

The released annotated500-row samples from Spider and BIRD and schema metadata are now pinned. They supply real original/corrected SQL pairs, but an author correction is not a universal semantic inequivalence proof or independent resolution of natural-language ambiguity. No query outputs have been evaluated yet. Candidate directions are equal-budget constraint-aware witness discovery and a distinct row-minimization comparison; choose and freeze only after schema/input feasibility and remaining helper reading.

Source inconsistencies are retained: the BIRD detection paragraph says48false negatives, while272minus207and the subsequent breakdown give65; Figure9shows AVG results that do not match the printed numeric inputs. Neither is a reproduced system defect or grounds for altering released annotations. The first project should measure database witnesses directly rather than repeat unverified paper numbers.


## Initial actual replay and input compatibility

The first annotation replay executed over all1000released sample rows. An independently written count matched the pinned native get_error_rates helper and all8difficulty cells in paper Table1:183/500Spider and272/500BIRD annotations marked corrected. These are the authors' labels, not fresh semantic judgments, full pipeline inference or model retraining. The first output is retained in results/annotation-replay.json with separate post-execution provenance.

All20sample schemas and their108tables were acquired with Git blob identity checks. The bundled SQLite schema databases contain zero records. Read-only foreign_key_check fails on declarations in college_completion, hockey and legislator; the first failure and complete compatibility inventory are retained. No schema/data repair or source-row removal occurred. The novel experiment must account for unsupported integrity declarations explicitly before measuring discovery or minimization.
