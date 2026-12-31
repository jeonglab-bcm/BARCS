# BARCS versus published results

BARCS genes: `results/nalm6_EGFPlow_vs_EGFPhigh/genes.csv` (19114 genes, direction: enriched)

## Genes the paper highlights

| Gene | BARCS rank | of | Effect | p | FDR |
|---|---|---|---|---|---|
| CD7 | 10424 | 19114 | -0.156 | 0.91 | 1 |
| KIAA0319L | 5 | 19114 | 2.510 | 7.4e-08 | 0.00024 |

## Agreement with the published table

Published: `paper/nalm6_gene_summary.tsv` (score `pos|score`, lower is stronger); 19112 genes, 19086 shared with BARCS.

Spearman correlation of gene scores: **0.66**


Effect direction agreement: 80.1% of 19086 genes


| Top N | Shared | Jaccard | BARCS only | Published only |
|---|---|---|---|---|
| 25 | 17 | 0.52 | 8 | 8 |
| 50 | 35 | 0.54 | 15 | 15 |
| 100 | 63 | 0.46 | 37 | 37 |
| 200 | 109 | 0.37 | 91 | 91 |

### In the BARCS top 25 but not the published top 25

Gene (BARCS rank / published rank): CAMLG (12 / 39), RNF121 (13 / 47), AP2S1 (16 / 52), KMT2B (18 / 37), MED9 (20 / 44), SCFD1 (22 / 29), YKT6 (23 / 50), MAPK14 (24 / 49)

### In the published top 25 but not the BARCS top 25

Gene (published rank / BARCS rank): WDR24 (11 / 41), GPR107 (12 / 39), MAX (14 / 35), MED14 (20 / 70), PRPF4 (22 / 335), WDR20 (23 / 45), RPL27 (24 / 52), YY1 (25 / 66)

## BARCS calls

Genes at FDR 0.05: 48; at FDR 0.10: 73. Top 15: ATP2C1, TM9SF2, ST3GAL4, VPS52, KIAA0319L, NAA10, JTB, VPS51, VPS29, COPS6, TSSC1, CAMLG, RNF121, SYS1, ASNA1
