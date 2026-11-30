# Data attribution and reuse

The released query pairs, questions and schema descriptions derive from SQLDriller, Spider and BIRD. The derived cohort and schema descriptions in this directory, and the corresponding data projections and witness records, are distributed under [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/). This notice does not change the separate software licenses.

Sources and credit:

- Yicun Yang, Zhaoguo Wang, Yu Xia, Zhuoran Wei, Haoran Ding, Ruzica Piskac, Haibo Chen and Jinyang Li. *Automated Validating and Fixing of Text-to-SQL Translation with Execution Consistency*. SIGMOD 2025, DOI[10.1145/3725271](https://doi.org/10.1145/3725271). [Author artifact](https://github.com/SJTU-IPADS/SQLDriller), pinned at651401923af77db68f7f32b060f57da1b8e1e444. The source software is Apache 2.0; a copy is in `licenses/SQLDriller-Apache-2.0.txt`.
- Tao Yu and coauthors. *Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task*. EMNLP 2018. The [official dataset page](https://yale-lily.github.io/spider) identifies its data license as CC BY-SA 4.0.
- Jinyang Li and coauthors. *Can LLM Already Serve as A Database Interface? A BIg Bench for Large-Scale Database Grounded Text-to-SQLs*. NeurIPS 2023. The [official BIRD page](https://bird-bench.github.io/) records the April 2024 change of the data license to CC BY-SA 4.0. This citation is to the BIRD paper and should not be used to infer that its first author is the NYU professor.

Changes made here: select all non-null corrected SQL pairs from the two released 500-row annotated samples; retain publisher identity and exact SQL text; add deterministic schema-level splits and query hashes; represent the empty database schema declarations in JSON; and generate new bounded synthetic witness rows. The corrections remain the SQLDriller authors' judgments. This project does not independently adjudicate every natural-language question.

No original database records are republished: the twenty source schema databases are empty. New table records are synthetic. Three unsupported foreign-key declarations remain explicitly marked; they have not been repaired. Input acquisition URLs and hashes are recorded in `input-manifest.json`. The complete source PDF and private research/coordination files are excluded from publication.
