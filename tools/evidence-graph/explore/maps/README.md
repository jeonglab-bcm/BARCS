# Screen map: do similar studies cluster?

One point per screen (eligible primary contrast, 161 from 93 papers), coloured
by the biology area of its series (`curation/screen_areas.tsv`). **Exploratory,
not part of `build.sh` or the graph.** Made by [`explore/maps.py`](../maps.py)
(commands in its docstring). The numbers are in
[`maps_stats.json`](maps_stats.json) for the shrunken effect size shown here,
and in [`maps_stats_z.json`](maps_stats_z.json) and
[`maps_stats_estimate.json`](maps_stats_estimate.json) for the other two
scores. The interactive `.html` versions (hover shows each screen) are written
next to the PNGs but not committed.

## Distance

**1 − r**, where r is `similarity.py`'s correlation between two screens'
fitness-removed gene profiles: one score per tested gene, inverse-normal per
contrast, frequent hitters dropped, and the fitness axis regressed out, so
"both screens deplete essential genes" does not make two screens look alike.
The distance runs from 0 to 2, so a negative correlation counts as further apart
than none. 1,322 of the 12,880 pairs share fewer than 1,000 genes and are not
scored; they are set to r = 0 (distance 1).

## Which gene score

The first version scored each gene by the signed z of its p-value. A p-value
mixes the size of an effect with how precisely the screen measured it, so
screens with more replicates, depth or guides look more alike for reasons that
are not biology. The map is now built three ways (`similarity.py`'s last
argument):

| Score | What it is |
|---|---|
| `z` | signed inverse-normal of the gene p-value (the first version) |
| `estimate` | BARCS's gene-level coefficient: the log odds ratio of guide abundance, in effect a log fold change |
| `shrunk` | the estimate shrunk toward zero by its standard error, `est × τ² / (τ² + se²)`, with `se = |est| / |z|` and τ² estimated per screen. Large, precise effects keep their size; noisy ones (few guides, low counts) are pulled in |

The raw estimate is the effect size, but it is noisiest for the genes measured
worst, and those then sit at both ends of every profile. The shrunken estimate
is the effect size with that noise taken out, so it is the one shown here.

The scores were chosen between on the **positive control** (same-paper screens
should be closer than other-paper screens), not on area agreement, which is the
result being tested.

## Results

![Screens, UMAP (shrunken effect size)](screens_umap_by_area.png)

Agreement is the share of each screen's 5 nearest screens *from other papers*
that share its label. Shown as an effect size: the excess over 1,000 shuffles
of the labels between papers, with the shuffle's 95th percentile.

| | `z` (p-value) | `estimate` | **`shrunk`** |
|---|---|---|---|
| Positive control: same-paper pair closer than other-paper pair | 71.3% | 71.6% | **71.8%** |
| Median r, same paper / other papers | 0.027 / 0.000 | 0.030 / 0.000 | 0.017 / 0.000 |
| **Area** agreement, observed vs shuffled (95th pct.) | 26.6% vs 20.9% (26.1%) | 24.6% vs 21.0% (26.0%) | **22.6% vs 21.0% (26.3%)** |
| Area excess over shuffle | **+5.7 points (1.27×)**, p = 0.04 | +3.6 points (1.17×), p = 0.11 | **+1.6 points (1.08×)**, p = 0.30 |
| Selection class excess | +2.8 points, p = 0.23 | +0.6 points, p = 0.44 | +1.3 points, p = 0.36 |
| Species excess | −4.8 points | −4.9 points | −6.5 points |
| PCoA, variance on axes 1 and 2 | 4.6%, 1.8% | | 3.9%, 1.7% |

r between the same pairs agrees well across scores (with `z`: 0.88 for
`estimate`, 0.92 for `shrunk`). Agreement in the 2-D layouts moves with the
random seed (for `shrunk`: UMAP 20–24%, t-SNE 18–23% across three seeds, all
within the shuffle), so read the pictures for orientation only.

**Reading.**
- The distance carries real signal whichever score is used: screens from the
  same paper are closer than screens from different papers, about 72% of the
  time.
- The small area effect of the first version came from the p-values. With
  effect sizes it shrinks from +5.7 to +1.6 points and is no longer
  distinguishable from the shuffle. Screens of the same biology area are not
  measurably more alike than screens of different areas.
- Selection class and species show nothing under any score.

Also: [t-SNE](screens_tsne_by_area.png), [PCoA](screens_pcoa_by_area.png).

## What this suggests for the graph

Similar studies do not cluster by their genome-wide profiles. Context should
stay on each observation (the Contrast) rather than be assumed to carry from one
study to another of the same area.

Gene-level clustering and the development-screen enrichment, which were in an
earlier version of this PR, are left out to be discussed separately.
