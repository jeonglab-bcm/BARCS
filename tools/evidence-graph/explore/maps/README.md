# Exploratory maps: screens and genes

UMAP, t-SNE and PCA maps of BARCS results, made to see how much signal our
screens share. **Exploratory, not part of `build.sh` or the graph.** Made by
[`explore/maps.py`](../maps.py) (command in its docstring); numbers are in
[`maps_stats.json`](maps_stats.json). The interactive `.html` versions (hover
shows each point) are written next to the PNGs but not committed.

Inputs follow `barcs_kg/similarity.py`: every gene a contrast tested gets a
signed z, inverse-normal per contrast, frequent hitters dropped and the fitness
axis regressed out, so "both screens deplete essential genes" does not make two
screens look alike.

## 1. Screens (161 eligible contrasts)

Distance is the permutation-calibrated similarity from `similarity.py`
(block permutation over STRING components). Colour is the biology area from
`curation/screen_areas.tsv`; grey lines join screens from the same paper.

![Screens, UMAP](screens_umap_by_area.png)

| Check | Result |
|---|---|
| Same-paper pairs vs a typical pair (positive control) | 4.3× closer in UMAP, 7.6–8.9× in t-SNE, across three seeds |
| Nearest 8 neighbours share the biology area | 32.9% (21.5% after shuffling labels), p = 0.005 |
| … share the selection class | 33.2% (23.9%) |
| … come from the same paper | 8.7% (1.0%) |
| PCA of the fitness-removed profiles | PC1 2.2%, PC2 1.5%, PC3 1.4% of the variance |

**Reading.** The measure works: screens from the same paper sit well
together. Beyond that, screens share little. Biology area groups only
modestly, and no axis dominates. The first three PCs are each driven by a
handful of screens (NK-cell co-culture; gemcitabine + cisplatin; TGEV infection
with CD25), not by a shared biology. A few papers (e.g. GSE284239) spread across
the map, because their contrasts select for different things.

Also: [t-SNE](screens_tsne_by_area.png), [PCA](screens_pca_by_area.png).

## 2. Genes (1,445 recurrent non-essential hits)

Genes hit in ≥ 2 papers, not fitness genes or frequent hitters, embedded by
their fitness-removed profiles across screens. Known modules are coloured.

![Genes, UMAP](genes_umap_modules.png)

| Check | Result |
|---|---|
| Small complexes and pathways (Reactome, GO:CC; 4–40 tested members) scored | 403 |
| Members ≥ 5× enriched among each other's 10 nearest neighbours | **199 of 403** (32 for random gene sets of the same sizes) |
| Strongest | EMC complex (111×), GATOR2 (72×), IFN-γ → MAPK (72×), TNFR1 → NF-κB (60×), core Mediator (58×) |
| Module neighbours in UMAP (3 seeds) | IFN-γ/JAK-STAT 52–72%, EMC 47–67%; antigen presentation, Hippo and UFMylation do not co-cluster |

**Reading.** Recurrent hits organize into known complexes far more than chance,
so a module or complex is a better unit for linking studies than a single gene.
Also: [t-SNE](genes_tsne_modules.png), [UMAP, another seed](genes_umap_modules_seed23.png).

## 3. Development screens

GO:BP enrichment of each development screen's hits, tested against **that
screen's own tested genes** (so focused libraries are not mistaken for
enrichment).

![Development enrichment](development_term_heatmap.png)

Developmental terms come up where the readout is developmental:

- TUBB3 neuronal reporter (CRISPRa): glial cell differentiation / gliogenesis (q = 2 × 10⁻⁴) in one contrast, digestive system development (q = 5 × 10⁻⁴) in the other
- Reporter silencing, establishment and maintenance: heterochromatin formation (q = 0.002 and 0.008)

Screens with very few hits (5–13) give terms that are probably chance
(e.g. sperm motility with 5 hits), so read the heatmap row by row.

## Depends on the ontology layer

The complex and pathway scoring in section 2 and all of section 3 read the
`term` and `gene_term` tables, which come from the ontology layer on
`kelly/ontology-layer-review` and are not on `main` yet. On a database built
from `main` the script makes the screen maps and the gene maps, and skips those
parts. The figures here were made from a database that has them.

## What this suggests for the graph

- Chaining through one readout gene has little to work with, because screens
  rarely share signal.
- Complexes and modules are where shared signal is, so a module node is a
  better bridge between studies than a single gene.
- Context should stay on each observation (the Contrast), not be assumed to
  carry across studies.
