# BARCS versus published results

BARCS genes: `results/EGFPlow_vs_EGFPhigh/genes.csv` (19114 genes, direction: enriched)

## Genes the paper highlights

| Gene | BARCS rank | of | Effect | p | FDR |
|---|---|---|---|---|---|
| CD7 | 1 | 19114 | 2.525 | 2.6e-08 | 0.0002 |
| KIAA0319L | 8 | 19114 | 1.854 | 3.7e-07 | 0.0009 |

## Agreement with the published table

Published: `paper/jurkat_gene_summary.tsv` (score `pos|score`, lower is stronger); 19112 genes, 19086 shared with BARCS.

Spearman correlation of gene scores: **0.61**


Effect direction agreement: 79.5% of 19086 genes


| Top N | Shared | Jaccard | BARCS only | Published only |
|---|---|---|---|---|
| 25 | 12 | 0.32 | 13 | 13 |
| 50 | 23 | 0.30 | 27 | 27 |
| 100 | 38 | 0.23 | 62 | 62 |
| 200 | 76 | 0.23 | 124 | 124 |

### In the BARCS top 25 but not the published top 25

Gene (BARCS rank / published rank): GPR108 (7 / 36), OR4N2 (10 / 38), VPS51 (11 / 61), SLC35B2 (12 / 30), SETD2 (14 / 29), SLC35A1 (16 / 73), SLC5A3 (17 / 177), ID3 (18 / 165), EIF5A (19 / 33), PSEN1 (21 / 143), ST3GAL4 (22 / 50), TM9SF3 (23 / 397), ACVR2B (25 / 278)

### In the published top 25 but not the BARCS top 25

Gene (published rank / BARCS rank): KPNA6 (5 / 28), NR4A1 (6 / 29), GREM1 (12 / 75), OSGIN1 (13 / 762), RRP1 (14 / 1162), TTC37 (15 / 407), RAD9A (16 / 48), GET4 (18 / 151), SIX6 (19 / 204), TRAPPC1 (20 / 31), PTPN22 (21 / 153), CDCA4 (22 / 239), COG4 (23 / 120)

## BARCS calls

Genes at FDR 0.05: 14; at FDR 0.10: 29. Top 15: CD7, PAPSS1, TM9SF2, ATP2C1, KMT2D, HELQ, GPR108, KIAA0319L, VEZF1, OR4N2, VPS51, SLC35B2, VPS52, SETD2, TESPA1
