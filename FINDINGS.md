# A fixed edge-case schedule finds more SQL differences at sixteen attempts

The scheduled generator improved held-out discovery by **6.94 percentage points** over uniform relational generation, with a paired 95% schema-bootstrap interval of **4.25–9.90 points**. It met the registered five-point improvement and control-coverage criteria. This measures bounded discovery of differences between two SQL queries, not natural-language interpretation accuracy or the full SQLDriller pipeline.

The primary test contains 244 released original/corrected query pairs across ten held-out schemas. The complete registered cohort contains 455 pairs across twenty schemas, plus 64 equivalent-wrapper controls. Each pair receives eight seeds and sixteen generation attempts per arm. All source pairs remain in the denominator; unsupported declarations and invalid generated databases are explicit outcomes.

## The budget tradeoff

Held-out rates give each test schema equal weight; they are not pooled pair-level percentages.

| Generation attempts | Uniform | Scheduled |
|---|---:|---:|
| 1 | 14.81% | 4.30% |
| 2 | 23.40% | 13.11% |
| 4 | 36.53% | 44.19% |
| 8 | 47.69% | 51.35% |
| 16 | 59.49% | 66.43% |

Uniform generation performs better at one and two attempts. The fixed schedule allocates its first slots to empty and singleton databases; those slots are less effective on this test set. Its advantage appears later. The result does not establish that the schedule is always faster or preferable for every budget.

The registered secondary comparison truncates each replicate to the same number of completed query pairs in both arms. Its held-out discovery difference is **+5.81 points**, at a schema-weighted mean of 13.47 completed pairs per arm. This suggests the primary difference is not explained solely by the scheduled arm constructing more valid databases. No separate confidence interval or success criterion was registered for this secondary measure.

## Validity and size

Of 64 equivalent-wrapper control cases, 58 had at least one completed comparison. None of 12,104 completed control attempts produced a false witness. This passed the registered requirement of at least 48 evaluated control cases and zero observed false witnesses; it is finite test evidence, not a proof of general soundness.

The source schema files are empty. Three schemas (college_completion, hockey and legislator) contain foreign-key declarations SQLite cannot validate. Their 85 corrected-pair cases are retained as unsupported. They all fall in the prespecified development split; the ten test schemas are supported. The source declarations were not repaired.

Across all primary-cohort development and test attempts, the uniform arm executed 37,598 valid database comparisons and the scheduled arm 39,566. Invalid generated databases consumed the attempt budget. Other unsupported slots remain counted separately. Both methods use the same declared-constraint checks and literal-aware relational builder.

The scheduled arm's detected witnesses contain **8.23 rows on average**, versus **6.96** for uniform generation, counting each successful attempt. These are descriptive, differently weighted collections of witnesses. The schedule improves discovery here; this study does not establish smaller or easier-to-read witnesses. Zero-row witnesses occur for differences such as empty aggregation or result arity. Human usefulness has not been evaluated.

## What was reproduced

A separate replay recounted all 1,000 released annotated sample rows. Independent counting matched the pinned author helper and every difficulty cell in paper Table 1: 183/500 Spider and 272/500 BIRD rows marked corrected. Those labels are the authors' judgments.

The new experiment was frozen at `eef0c8c` before released query-pair outcomes. An independent implementation reconstructed every candidate database, re-executed its query comparisons and verified the selection-free discovery rates, budget curves, denominators and bootstrap. Fresh generation and execution reproduced all 519 case records and the complete summary exactly. First outputs remain unchanged.

The native annotation helper and comparator were checked separately. The measured result comparator uses positional columns, unordered bags, duplicate multiplicity, exact NULL identity and numeric value equality. It differs from the author's column-permutation and approximate numeric comparator. The local runtime is Python 3.14.7 / SQLite 3.53.4, whereas the paper reports SQLite 3.45.1. The experiment does not run SQLSolver, VeriEQL, model-based NL execution or model retraining, and does not claim to outperform that complete system.

## Practical use and remaining work

A distinguishing database can become a regression fixture for a query rewrite or a concrete example for reviewing a proposed correction. The review exporter preserves typed values and exact study/query/schema identity. A local consumer rejects altered comparisons before replaying the trusted saved queries. Website and browser-scratchpad verification are separate delivery gates and remain in progress.

The current results cover a fixed authored schedule and released corrected pairs from twenty schemas. Wider SQL dialects, domain-specific value constraints, new schemas, minimization and human review would test whether this is useful beyond this component study. A database witness exposes disagreement; deciding which query expresses the intended question still requires interpretation.
