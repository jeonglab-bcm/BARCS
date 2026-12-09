# Screen map: do similar studies cluster?

One point per screen (eligible primary contrast, 161 from 93 papers), coloured
by the biology area of its series (`curation/screen_areas.tsv`). **Exploratory,
not part of `build.sh` or the graph.** Made by [`explore/maps.py`](../maps.py)
(command in its docstring); the numbers are in
[`maps_stats.json`](maps_stats.json). The interactive `.html` versions (hover
shows each screen) are written next to the PNGs but not committed.

## Distance

**1 − r**, where r is `similarity.py`'s correlation between two screens'
fitness-removed gene profiles: a signed z for every tested gene, inverse-normal
per contrast, frequent hitters dropped, and the fitness axis regressed out, so
"both screens deplete essential genes" does not make two screens look alike.
The distance runs from 0 to 2, so a negative correlation counts as further apart
than none.

- 5,644 of the 12,880 pairs have a negative r and keep it.
- 1,322 pairs are not scored by `similarity.py`, because they share fewer than
  1,000 genes; they are set to r = 0 (distance 1).

## Results

![Screens, UMAP](screens_umap_by_area.png)

| Check | Result |
|---|---|
| Positive control: a same-paper pair is closer than an other-paper pair | 71% of the time (50% = chance); median r 0.027 vs 0.000 |
| **Area agreement:** nearest 5 screens from *other* papers share the screen's area | **26.6%**; areas shuffled between papers: 20.9% (95th percentile 26.1%), p = 0.04 |
| Same test for selection class (sort, fitness, drug, …) | 28.2% vs 25.4%, p = 0.23 |
| Same test for species | 65.7% vs 70.5%, p = 0.81 |
| PCoA of the distance | axis 1 explains 4.6%, axis 2 1.8% |

Agreement is computed on the distances themselves, not on the 2-D layout.
In the layouts it moves with the random seed (UMAP 23–30%, t-SNE 22–26% across
three seeds), so read the pictures for orientation only.

**Reading.**
- The distance carries real signal: screens from the same paper are closer
  than screens from different papers.
- Screens of the same biology area are only slightly more alike than chance,
  and the effect is at the edge of significance. Selection class and species
  show none.
- Correlations between screens are small for almost every pair (median r 0
  across papers), so most of what a screen finds is specific to it.

Also: [t-SNE](screens_tsne_by_area.png), [PCoA](screens_pcoa_by_area.png).

## What this suggests for the graph

Similar studies barely cluster by their genome-wide profiles. Context should
stay on each observation (the Contrast) rather than be assumed to carry from one
study to another of the same area.

Gene-level clustering and the development-screen enrichment, which were in an
earlier version of this PR, are left out to be discussed separately.
