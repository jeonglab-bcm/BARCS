# GSE302084 reanalysis with BARCS 0.2.3

**Paper.** Hong et al., "A CD7-targeted AAV variant enables efficient T and NK cell engineering in vivo", *Nature Biotechnology* (2026), PMID 43040071, doi:10.1038/s41587-026-03344-5 (open access).

**Screens.** Broad GPP genome-wide knockout library (77,441 guides over 19,115 genes, 1,000 non-targeting guides carried as gene `NTC`) in two human lymphoid lines: Jurkat (T lymphocyte, CD7-positive) and NALM-6 (B lymphocyte, CD7-negative), the lineage control the series design names for separating T cell-specific factors. Cells were transduced with EGFP-AAV.APR31 and sorted into four EGFP bins, P4 (low) to P7 (high), in three independent sorting experiments per line, plus unsorted baselines. Knocking out a gene required for AAV.APR31 entry leaves a cell untransduced, so its guides are enriched in the EGFP-low bin. GEO serves one count file per line; both are raw integer counts and need no recovery. Count columns map one-to-one onto the GSM titles after the line prefix (`Cell-1-P4` is `Jurkat-Cell-1-P4`, GSM9095680, `sorting: EGFP_low`).

**Design.** `~ replicate + condition`, EGFP-low (P4) against EGFP-high (P7), 3 vs 3, paired by sorting experiment, matching the paper's MAGeCK `test` of the EGFP-low against the EGFP-high bin with `--paired` and non-targeting guides as controls. The mid bins (P5, P6) and the unsorted baselines are left out. The same design is run on NALM-6 as a second analysis, because the paper's headline claim is that CD7 is a *lineage-specific* entry factor, which rests on the contrast between the two lines.

**Checks.** Calibration is clean and needed no correction: non-targeting guides at p < 0.05 are 3.9% (Jurkat) and 2.7% (NALM-6), both under the 7.5% threshold. Composition is flat, the top 1% of guides holding 3.8-4.7% of reads in every library, so library totals are appropriate and depletion is interpretable. Guide correlation is 0.000 and 0.001, consistent with a correct column mapping. Residual df is 2 in both analyses, the minimum for a moderated fit. Controls sit within 0.08 z of the targeting guides, so both control nulls are centred on the controls.

## Results

| Screen | BARCS at FDR 0.10 | Top genes |
|---|---|---|
| Jurkat (main) | 29 genes (59 control null) | CD7, PAPSS1, TM9SF2, ATP2C1, KMT2D, HELQ, GPR108, KIAA0319L |
| NALM-6 (lineage control) | 73 genes (154 control null) | ATP2C1, TM9SF2, ST3GAL4, VPS52, KIAA0319L, NAA10, JTB, VPS51 |

Top genes and every rank below are the enriched-direction ranking used by `compare_results.R`, by signed -log10(p). `run_barcs.R` prints its own summary without regard to sign, so a strongly depleted gene can appear there: in NALM-6 that is TMEM127, which is last of 19,114 in the enriched direction (effect -1.30, FDR 2.9e-05).

**Named hits.** Per `GLOSSARY.md`, named hits are the genes the paper itself puts forward as its screen's findings, in the title, abstract or validation experiments. That gives two genes:

- **CD7**, in the title and in the abstract ("CRISPR screening identified CD7 as a lineage-specific entry enhancer"), and the most heavily validated gene in the paper: CRISPR KO in Jurkat against an AAVS1 control, KO in primary human T cells from two donors, Cd7 KO in mouse T cells, anti-CD7 antibody blocking, a gain-of-function rescue in which CD7 overexpression in CD7-negative NALM-6 restores transduction, and a transduction-versus-CD7-abundance series across Jurkat, K-562 and NALM-6.
- **KIAA0319L (AAVR)**, named in the abstract as the "canonical AAVR pathway" and validated by dose-dependent blocking with soluble AAVR PKD1-5 domains and by surface plasmon resonance (397 nM for AAV.APR31 against 230 nM for AAV6). It is a known AAV receptor the paper treats as a positive control rather than a new finding.

The fifteen further genes listed in the Fig. 4c,d sentence (TM9SF2, VPS52, VPS51, VPS16, ATP2C1, TRAPPC1, GPR108, KPNA6, NR4A1, HELQ, KMT2D, SASH3, COG4, OSBPL8, SLC35B2) are **not** counted as named hits. The paper reports them only as "strongly enriched" and "previously implicated in AAV biology", with no experiment of their own; they are corroborating mentions, which `GLOSSARY.md` separates from named hits ("_Avoid_: top genes"). Scoring against all seventeen instead would make the agreement `partial`, because VPS16, OSBPL8, COG4, TRAPPC1, NR4A1, KPNA6 and SASH3 do not reach FDR 0.10 in BARCS.

## Where BARCS agrees with the paper

- **Both named hits are recovered, and CD7 tops the screen.** CD7 is BARCS rank 1 in Jurkat (effect +2.53, FDR 2.0e-04) and KIAA0319L rank 8 (+1.85, FDR 9.0e-04).
- **The lineage-specificity claim reproduces exactly.** CD7 is rank 1 in Jurkat and rank 10,435 of 19,114 in NALM-6 (effect -0.16, FDR 1.00), while the canonical receptor KIAA0319L is rank 8 in Jurkat and rank 5 in NALM-6 (+2.51, FDR 2.4e-04). This is the differential result the paper built the NALM-6 counter-screen to produce, and it is what the abstract's "lineage-specific entry enhancer alongside the canonical AAVR pathway" asserts.
- **The gene-level tables track each other.** Against the paper's own MAGeCK tables (Supplementary Tables 2 and 3) the Spearman correlation of gene scores is 0.61 (Jurkat) and 0.66 (NALM-6), with 12 of the top 25 shared in Jurkat and 17 of 25 in NALM-6.
- **Known AAV entry machinery recurs**, as in the paper: TM9SF2, GPR108, VPS51, VPS52, ATP2C1, SLC35B2 and ST3GAL4 all appear among the BARCS calls.

## Where BARCS differs

- **A much shorter hit list.** By its own rule (FDR < 0.05 and median |log2FC| > 0.5) the paper calls 245 genes in Jurkat, 96 of them enriched; BARCS calls 29 at FDR 0.10 and 14 at FDR 0.05. With three replicate sorts and a paired fit, the replicate-aware degrees of freedom and dispersion moderation in BARCS are stricter than MAGeCK's permutation-based gene ranking.
- **PAPSS1 is BARCS rank 2** (+1.44, FDR 2.0e-04) but is not among the genes the paper names in its text, although it is rank 10 in the paper's own Supplementary Table 2. It catalyses PAPS synthesis for heparan-sulfate sulfation, the same route as SLC35B2 and ST3GAL4, so it looks like a real entry factor the paper simply did not single out.
- **Seven of the paper's corroborating Fig. 4 genes miss FDR 0.10**, most clearly VPS16 (FDR 0.95), OSBPL8 (0.95) and COG4 (0.65).

## Limits

- Residual df is 2 on each contrast (3 vs 3, with a replicate term), the minimum for a moderated fit, so the dispersion estimates lean on moderation across guides.
- Only the extreme bins are used. The mid bins P5 and P6 carry information about intermediate effects that neither the paper nor this reanalysis uses.
- The screen measures EGFP reporter signal, so it cannot separate genes required for viral entry from genes required for transgene expression; both show up as enriched in the EGFP-low bin.
