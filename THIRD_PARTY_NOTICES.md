# Third-party material

The research foundation and selected native helper functions come from [SJTU-IPADS/SQLDriller](https://github.com/SJTU-IPADS/SQLDriller) at commit `651401923af77db68f7f32b060f57da1b8e1e444`. Retain its Apache 2.0 terms in [the supplied license](licenses/SQLDriller-Apache-2.0.txt). The native comparator is loaded only as selected AST definitions for authored parity fixtures, with `ast.literal_eval` substituted for unrestricted value evaluation. The original source files are fetched by identity and are not silently rewritten.

Questions, SQL pairs, schemas and their derived data retain the data terms and attribution in [data/NOTICE.md](data/NOTICE.md). Software licensing does not replace those terms. The paper itself is cited, not bundled or republished.

The local environment uses Python and its SQLite standard-library module. No SQLDriller provider client, paid API, Docker service, SQLSolver or VeriEQL service is invoked by this bounded component study. That scope is distinct from the full paper's inference and retraining pipeline.
