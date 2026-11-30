# SQL Diff Bench design contract

30 November 2026. The owner wants a distinct, expressive research application with real results, useful actions, finite animation and concise default reading. Design decisions are assumed under the standing instruction to implement without repeated questions.

## Research and application hierarchy

Opening: “SQL Diff Bench”. Description: “Find a table that makes two queries disagree.” The measured finding is +6.94 percentage points at sixteen generation attempts, with a 95% interval of 4.25–9.90. The budget curve must also show that uniform generation is better at one and two attempts. Do not claim that the schedule is always faster, produces smaller witnesses, determines NL intent or beats the full SQLDriller system.

Primary actions: “Inspect a witness” and “Try your SQL”. A source-specific six-row illustration (bird-8796, scheduled arm, replicate 0, attempt 12) was selected after the run and must be labeled as such. The main explorer covers all 455 registered pairs, including unsupported cases. Eight seeds and sixteen attempts remain accessible; aggregate results summarize all seeds. Display source annotations, generated tables, observed outputs and user experiments as separate kinds of evidence.

Default page: short opening, one working comparison bench and a compact measured budget curve. Ordered disclosures contain the complete case browser; the study charts and exact tables; methods, source links and reproduction. Details must remain accessible without turning the default page into a long report.

## Visual direction

A table workshop with generous surfaces and precise ink, rather than repeated result cards. Use an asymmetric opening, a full-width table stage and two query/result tracks. Warm paper dominates; wine ink and a small citron action accent distinguish this page from Answer Budget's celadon and Counterexample Desk's mustard instrument. No gradients, glass cards, decorative badges or stock illustrations.

Target palette: paper #fff6e4, raised surface #efe2cb, foreground #2c1d24, muted #66525a, wine #642b46, citron #e8cd57, strong boundary #927780. Verify all final text and UI pairs before publication. Dark mode uses a warm wine-black surface, cream text and restrained citron; declare exact colors and check them during implementation. Initial preference is light, with a scoped theme toggle.

Use self-hosted licensed fonts: Bricolage Grotesque for display, Source Sans 3 for body and a restrained monospace face for SQL/data. Verify actual licenses and font files before bundling. Display clamp(36px,5vw,68px)/1.05; headings 28px/1.2; body 18px/1.55; labels 14px/1.4. Spacing 4/8/12/16/24/32/48/64px. Minimum 44px interactive targets. Inputs and SVG labels scale with the portfolio font controls.

## Saved comparison bench

A searchable case browser shows full wrapping questions, schema and source ID, rather than many identical short labels. Case selection has URL identity and retains keyboard focus. Method uses two segmented buttons. Seed and attempt controls show the actual recorded coordinates; an explicit “first witness” action can navigate to a saved distinguishing attempt. No witness means “No difference found in these attempts”, not an equivalence claim. Unsupported/invalid attempts show their actual reason and consume a visible budget slot.

Tables have real names, column headers, typed values and explicit empty states. Preserve duplicate rows and SQL NULL. Large tables scroll inside labeled regions and offer a compact initial column view with access to every field. Show both SQL texts and result bags side by side on desktop, in reading order on phone. Explain multiplicity/arity differences with text and shape, not color alone. The six-row diagram illustrates saved input-to-query-to-output flow; it must not imply instrumented row-level lineage.

Use custom SVG for a finite replay: input tables assemble, two query tracks resolve, then their result bags align for comparison. Play/Pause/Next/Reset and a textual step description work without animation. Stop on document hide or leaving the viewport. Reduced motion gives a static view with stepping. Animate transforms/strokes, not readable-text opacity or layout dimensions. Each chart has an adjacent exact HTML table.

## Useful actions

“Export this comparison” downloads the versioned review manifest consumed by review.py. The manifest binds the input freeze, summary, raw case, schema, queries, selected attempt and observed outputs. Integer values and 64-bit seeds use decimal strings; real/text/NULL/blob cells retain explicit types. Forged fields or extra fields are rejected by the local verifier. The actual CLI export/replay roundtrip has passed on the chosen measured witness; browser-download parity is still required.

The optional scratchpad is actual browser-local computation, excluded from study totals. Lazy-load pinned sql.js 1.17.0 only after deliberate activation. Its SQLite 3.54.1 runtime differs from the measured native SQLite 3.53.4; show the version and “Your scratchpad” state. Keep original recorded results available separately and provide Reset to saved input. Let readers edit the two SQL queries and choose which input rows to retain, with integrity feedback. Rebuild a fresh database for each query so one query cannot change the other's input. Enforce one read-only statement, a small SQLite heap limit, a result-row cap and a main-thread worker deadline; verify those controls against the actual package.

Use BigInt binding and Statement.get(null,{useBigInt:true}), verified against the package. The initial db.exec(sql,{useBigInt:true}) assumption was wrong for this release; preserve its diagnostic and use the tested API. A browser scratchpad result is not a rerun of the registered native experiment. Manual snapshot export has a separate schema and must not pass the saved-study verifier.

## States, tooling and release checks

Design loading, empty search, lazy-load failure/retry, invalid schema, invalid generated database, query error, no difference, actual witness, cancelled/stale request, worker timeout and reset states. A newer case selection must invalidate old fetch/worker responses. No false-success toast.

Retain the scoped portfolio editor toolbar, source editor, Apply/Cancel/reset, font/theme controls and code copying. Rebind after restored content without resetting unrelated page edits. No shared local-storage keys with other projects. Hide editing chrome when printing.

Before release: source/result projection against every registered case and attempt; meaningful worker/consumer tests; screenshots and interaction checks on desktop/tablet/phone, both themes and large text; keyboard/focus and reduced-motion branch; real fetch/worker failure and recovery; an actual browser-download consumer roundtrip; automated accessibility with manual gaps stated; first official mobile/desktop performance reports; exact-head CI/deployment and actual artifact/local/hosted file equality. Spoken screen-reader use and human usability remain separate unverified gates unless actually tested.
