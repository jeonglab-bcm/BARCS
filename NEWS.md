# BARCS 0.2.4

## New features

* `barcs_quant()` now counts libraries whose guides are not all the same
  length. Each length present is indexed separately and tried at every
  position in the read, longest first, and `library$guide_lengths` reports
  the lengths found.

  Previously a single length was enforced: the modal length won and every
  other guide was dropped before scanning, so it counted zero in every
  sample. The drop was reported as `n_wrong_length`, but a library that mixes
  lengths on purpose looked like a library with a large defect. Pooled oligo
  libraries commonly mix lengths; on a library with 17- to 20-base spacers,
  more than half of the guides were dropped, and the rest carried counts for
  the whole screen.

  `n_wrong_length` now counts only guides that cannot be encoded at all:
  empty, or longer than the 31 bases the two-bit code holds.

* `barcs_quant()` reports `library$n_nested`, the number of guides that are
  the suffix of a longer guide. Reads carrying the longer guide are credited
  to it, because the longest window at a position is tried first, so the
  shorter guide is unreachable in those reads. The count makes that visible
  rather than silent.

## Documentation

* `?barcs_quant` gains a section on guides that overlap each other, covering
  both the suffix case above and libraries that tile one site at single-base
  offsets. In both, one read can contain two library guides, and the earliest
  window wins. The guides involved are usually guides of the same gene, so
  gene-level summaries are unaffected, but guide-level counts can move
  between them.

# BARCS 0.2.3

## Bug fixes

* The between-gene baseline of the guide correlation that `bb_screen()`
  records now averages every pair of guides from different genes, computed
  exactly from column sums. It used to sample pairs at fixed offsets in sorted
  gene order, so the estimate, and the gene p-values widened by it, changed
  with the row order of the input and with the collation locale (#8).

# BARCS 0.2.2

## Gene-level summaries

* New `bb_gene_empirical_null()` reads gene p-values off an empirical null
  built from negative-control pseudo-genes (control guides drawn to each
  gene's guide count and summarized like a real gene), with signed
  two-sided conformal ranks and Benjamini-Hochberg FDR. It is for screens
  whose control tail stays heavier than the model after
  `bb_calibrate_controls()`, typically when replicates are split from one
  infected population and share clone sizes. Pseudo-genes are widened to the
  within-gene guide correlation so they match a real gene's null variance.
  Defaults are unchanged; the function is opt-in.
  - In simulated sort screens whose replicates share heavy-tailed clonal
    noise, it held the realized FDP at 0.09 where control calibration gave
    0.22 and the model 0.52 (`tools/empirical-null-sim/`).
  - On the 11 recorded reanalyses with at least 100 usable controls, every
    named hit the model called stayed called except in GSE302335 (one guide
    per element, 1,026 controls), where the null's resolution floor of
    2 / (n + 1) leaves nothing passing FDR. Where the model was conservative
    relative to the controls it called more genes (GSE316868 1,151 -> 1,629).
* `bb_gene_empirical_null(centre = "targets")` takes the null's location from
  the targeting guides and its shape from the controls, and the
  `"empirical_null"` attribute reports `control_shift`. Non-cutting controls
  in knockout screens can sit 0.3-0.6 z away from every targeting guide; centred
  on them, the null called 3,733 genes in an erythroid time course (GSE288230)
  where the calibrated model called none, and 170 against 10 in an EXO1
  dropout screen (GSE255664). Centred on the targets it called 0 and 13.
* `tools/screen-reanalysis/run_barcs.R` reports the empirical-null FDR next
  to the model FDR, skips it when fewer than 100 controls are usable, and
  centres it on the targeting guides when the controls are offset by more
  than 0.25 z.

# BARCS 0.2.1

## Guide-level inference

* `bbreg()` gains `firth = TRUE`. A guide with zero reads in every library of
  one condition is completely separated: it has no finite maximum likelihood
  estimate, IRLS stopped converging, and `bb_screen()` dropped it from the
  gene summary. Such fits are now refitted with Firth's correction (half a
  leverage-weighted pseudo-count per sample), giving finite estimates and
  standard errors; fits that do not separate are unchanged. New elements
  `separated`, `firth`, `response_count` and `response_total` record what was
  done. In a PRCC-TFE3 senescence screen (GSE316868), two of the three
  consistent CCNC guides had been dropped this way.

* `bb_screen()` gains `test = c("wald", "lr", "auto")`. `"lr"` tests the
  coefficient by the likelihood ratio of the fits with and without it, both at
  the guide's fitted dispersion, and reports the standard error that ratio
  implies, so moderation and the gene summaries apply unchanged. `"auto"` uses
  the likelihood ratio only for guides whose fitted proportions span more than
  `lr_fold` (default 100-fold). With one dispersion per guide, the Wald
  standard error grows faster than the estimate when abundance changes by
  orders of magnitude (the Hauck-Donner effect); in a venetoclax screen with
  two replicates (GSE291338), BAX rose about 400-fold in every guide and both
  replicates yet tested at gene p = 0.79 under Wald and 0.27 under `"auto"`.
  On the CRISPulator FACS benchmark `"auto"` switched 0.1% of guides and gave
  the same ranking and calls as Wald; `"lr"` for every guide matched the
  ranking but was slightly more liberal (null guide p < 0.05 of 6-7% against
  1-4% for Wald in simulation), so `"wald"` stays the default.

# BARCS 0.2.0

## Guide-level inference

* `bb_screen()` now moderates guide dispersions with
  `bb_moderate_dispersion()` by default whenever at least 50 guides are usable
  (`moderate = NULL`). On the four replicate-complete Cas13 screens of
  Liang et al. (2026), moderation raised the macro-average precision for
  essential genes from 0.838 to 0.876 and directional recall at gene FDR 0.10
  from 0.61 to 0.77, level with limma-voom and edgeR-QL on the same input.
  Use `moderate = FALSE` for the previous behaviour. The `"moderated"`
  attribute records which was used.
* `bb_moderate_dispersion()` refuses to moderate a result twice, and no longer
  warns when guides share the same abundance.
* `bb_screen()` estimates the within-gene correlation of guide residuals when
  `gene` is supplied, net of the between-gene baseline, and stores it as the
  `"guide_correlation"` attribute. A real gene effect is absorbed by the fitted
  mean and does not inflate the estimate.

## Gene-level summaries

* `bb_gene_stouffer()` is the recommended guide-to-gene summary: a directional
  Stouffer combination of guide tests with the median guide coefficient as the
  gene effect. It widens the null variance of the combined score from `m` to
  `m + m(m - 1)r` using the `"guide_correlation"` estimated by `bb_screen()`,
  which keeps the gene-level type I error near nominal when guides share
  noise; in simulated null screens with within-gene correlation 0.4 and five
  guides per gene the uncorrected rate was about 0.2. It is the summary benchmarked in the BARCS manuscript and ranked
  genes best in simulated FACS screens with known truth. `bb_gene_original()`
  remains as an alias; its `method` column now reads `"stouffer"`.
* `bb_gene_normal()`, `bb_gene_consistency()`, `bb_gene_partial_pool()`, and
  `bb_gene_eb_moderate()` are marked experimental and documented as
  sensitivity analyses.
* `bb_gene_consistency()` now drops guides whose fit did not converge, like
  the other summaries, and reports `converged_fraction` over all of a gene's
  guides.

## Denominators

* New `barcs_control_totals()` builds beta-binomial denominators that hold a
  chosen control class (non-targeting or safe-harbour guides) at a constant
  share of each library, removing composition shifts. Pass the result to
  `bb_screen(totals = )`. The main vignette shows it on `evers_rt112` with
  held-out controls.

## Package

* Kyu-Won Lee added as an author.
* Copyright holder named in `LICENSE`.
* Added `inst/CITATION` and `CITATION.cff`.

# BARCS 0.1.0

First release. BARCS began as the regression layer inside CB2 and is now a
standalone package with no dependency on it.

## Modelling

* `bbreg()` fits guide-level beta-binomial regression on an arbitrary
  full-rank design matrix, with `coef()`, `vcov()`, `fitted()`,
  `residuals()`, and `summary()` methods.
* `bb_contrast()` tests any linear combination of fitted coefficients.
* `bb_screen()` applies the fit across a count matrix and returns one tidy row
  per guide with a Benjamini-Hochberg FDR.
* `bb_calibrate_controls()` estimates an empirical-null scale from
  negative-control guides, by far-tail quantile or by quantile-quantile slope.
* `bb_moderate_dispersion()` shrinks guide dispersion toward a library-wide
  abundance trend using the scaled-F moment estimator of Smyth (2004).
* `bb_gene_original()`, `bb_gene_normal()`, `bb_gene_consistency()`,
  `bb_gene_partial_pool()`, and `bb_gene_eb_moderate()` provide guide-to-gene
  summaries, each labelled with the null it assumes.

## Quantification

The guide-barcode scanner is derived from the AdaptiveHash index in CB2 and
produces identical counts on well-formed input. Four defects in that
implementation are fixed here:

* Reverse-complement counts were tallied and then discarded, so a library
  sequenced on the reverse strand returned counts of nearly zero. The
  orientation with more matches now decides the reported counts, and
  `reverse_complement` reports which was used.
* The FASTA parser read whitespace-delimited tokens, so a header carrying a
  description consumed the description as the guide sequence, and sequences
  wrapped over several lines were truncated. Parsing is now line-oriented.
* Bases were encoded with a bit trick that mapped every byte into `0:3`, so a
  degenerate IUPAC code silently hashed as a valid base. Non-ACGT characters
  are now rejected.
* The guide length was taken from the last FASTA entry, so a library with
  mixed lengths was encoded on inconsistent scales. The modal length is now
  enforced and off-length entries are reported.

Also new: long scans are interruptible, unreadable files raise an error
instead of returning zeros, and `barcs_quant()` separates mapped-guide
`totals` from FASTQ-record `reads` so the model denominator cannot be confused
with sequencing yield.

* `barcs_quant()` maps FASTQ reads onto a guide library, transparently
  handling gzip and optionally forking across samples.
* `barcs_mappability()` reports the per-sample mapping rate.
* `barcs_cpm()` normalises counts for display.

## Dependencies

Imports only `parallel`, `Rcpp`, `stats`, `tools`, and `utils`. The
tidyverse, `pheatmap`, `metap`, and `R.utils` dependencies of CB2 are gone;
the plotting helpers that required them are not carried over.

## Data

* `evers_rt112`, a 961-guide CRISPRn dropout screen with reference essential
  and non-essential gene sets.
* `inst/extdata/toydata`, a small synthetic FASTQ screen for the
  quantification examples.
