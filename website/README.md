# Website implementation

The saved comparison explorer contains every registered pair and control. Each case file is a deterministic gzip projection of all 256 attempt slots, with typed table and outcome pools. `check_projection.py` compares all 132,864 slots against first-run records. Large integers and seeds use decimal strings.

The scratchpad lazy-loads the pinned sql.js runtime. Each query gets a fresh database, read-only mode, a 32 MiB SQLite heap cap, one statement and at most 2,048 result rows. The main thread terminates a busy worker after three seconds; loading has a separate thirty-second limit. Source-bound exports and user snapshots use different schemas.

The presentation example was chosen after the study. Diagram motion is a schematic explanation, not instrumented row lineage. It stops after six seconds, on document hide or when offscreen. Reduced-motion users can step the same explanation.

Private QA fixtures are excluded by `.gitignore` and never copied to `dist`. Automated accessibility results do not establish a spoken screen-reader audit or human usability.
