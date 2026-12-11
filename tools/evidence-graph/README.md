# Evidence graph

An evidence graph over every record in `reanalyses/`, joined to STRING v12.5,
with deterministic query tools for an agent, a set of gap analyses and a static
explorer page. It is stored in SQLite, so it can be queried with SQL or loaded
into a graph database later.

Live page: https://jeonglab-bcm.github.io/BARCS/evidence-graph/

```sh
tools/evidence-graph/build.sh      # download STRING v12.5 + CEGv2 once (~600 MB), build, analyse, write viz/explorer.html (~8 min)
tools/evidence-graph/build_areas.sh  # then: one pathway map per biology area, re-export the page (~7 min)
cd tools/evidence-graph
uv run python -m barcs_kg.tools get_gene_evidence gene=IL2RA
uv run python -m barcs_kg.tools get_gene_statements gene=IL2RA curated_only=true
uv run python -m barcs_kg.tools get_gene_terms gene=IL2RA max_size=200 most_specific=true independent_only=true
sqlite3 build/barcs_kg.sqlite
```

Needs `uv` and Node. `build/` (SQLite, STRING files) is git-ignored; `reports/`
and `viz/explorer.html` are committed. The site workflow does not run the build:
it copies the committed `viz/explorer.html` to `_site/evidence-graph/`, so rerun
`build.sh` and commit the page after `reanalyses/` changes.

Findings from the first build are in [`reports/FINDINGS.md`](reports/FINDINGS.md).

## Pathway map

The explorer's first tab. `pathways.py` asks which interacting genes are hit
together in screens from different papers. For every STRING physical pair
(score ≥ 700) it counts the papers in which one screen calls both genes, against
the count each paper's hit rate predicts (Poisson, one paper's screens counted
once, BH over all pairs). Replicated pairs join into modules; each module is
shown with the screens that hit it and the direction of every call. Fitness
genes, the rest of each essential machine (ribosome, spliceosome, EIF3) and
frequent hitters are removed before counting.

Module names and themes come from `curation/module_names.tsv`, screen labels
from `curation/screen_labels.tsv`. Both are drafts written while building the
page; edit them and rebuild.

The buttons under the tabs filter every view to one biology area
(`curation/screen_areas.tsv`: one area per GEO series, by the question the screen
asks). The pathway map is not the full map with other screens hidden:
`build_areas.sh` rebuilds it on each area's screens alone, with that area's own
growth genes and frequent hitters, into `viz/pathways_<area>.json`. Areas with
10+ eligible papers use the main settings and the per-pair test; smaller ones
fall back to a shuffled-hit control, admitting focused libraries and, only if
nothing passes otherwise, screens that call over 10% of genes (the page says so).

What the map can and cannot say: requiring a known physical interaction and
replication across papers selects robust, mostly known biology (IFN-γ
receptor–JAK, TAP/B2M and FADD–CASP8 in tumour cells under T or NK cell attack;
IL-2–STAT5 for CD25). It validates the reanalyses and catalogues generic hits
(EMC, Mediator, SAGA in reporter sorts); it is not a discovery screen by itself.

An earlier version of the page correlated whole screens (`similarity.py`, kept
but not run by `build.sh`). Its edges tracked how much growth signal each screen
carried: across 8,546 cross-paper pairs, r correlated 0.72 with the product of
the two screens' fitness loads, and 98.5% of reported edges had the sign that
product predicts. Regressing on more fitness profiles lowered but did not remove
this, so that view was replaced by the gene-level one.

## Findings as nodes, and as sentences

`statements.py` writes the evidence graph in statement form. A screen result
is not one fact but several (this element, perturbed this way, in this
contrast, moved guides this far at this FDR, and the paper did or did not name
it), so each call is a **Finding** node and short edges tie it to the gene, the
contrast and the paper's claim. The perturbation (KO, CRISPRi, CRISPRa) is a
property of the contrast, not an edge type, so every modality shares one schema.

| Node | One per |
|---|---|
| Publication, Series, Contrast | PMID, GEO series, primary contrast |
| Phenotype | `guide_abundance`: primary contrast (its two conditions); `curated_readout`: readout shared by the contrasts that have one (80 contrasts, 56 readouts after merging synonyms in `curation/readout_target.tsv`) |
| Gene | taxon and symbol (`gene:9606:IFNGR1`); no orthology folding |
| Finding | element called at FDR < 0.10 in a primary contrast |
| PaperClaim | gene a paper named, with its `claim_audit` status |

Edges: Finding `perturbs` Gene, Finding `observes` Phenotype (its contrast's
guide-abundance phenotype with the direction, and the curated readout with the
effect the sign means, where there is one), Finding `measured_in` Contrast,
Contrast `part_of` Series `published_in` Publication, Contrast `has_phenotype`
and `has_readout` Phenotype, Phenotype `measures` Gene (a curated readout that is
the gene's product or a reporter of it, e.g. surface CD25 → IL2RA),
PaperClaim `made_in` Contrast and `about` Gene, Finding `calls_claimed_gene`
PaperClaim (BARCS calls the gene the paper named; sign not compared, claims
carry no direction, so this is not agreement). STRING is deliberately not an
edge here: an interaction holds in no screen's context, so a path through it
would chain observations across contexts; it stays in the `string_*` tables,
queried with `get_string_neighbors`. A screen observes gene →
phenotype; a gene → pathway statement would be an inference from findings plus
membership and is not written here.

The same graph, three ways:

- `build/statements/nodes.tsv`, `edges.tsv`: the graph, plain TSV (networkx,
  Cytoscape, Neo4j import).
- `build/statements/sentences.tsv` and the `statement` table: one sentence per
  finding and per claim, in the spirit of CellGemma's serialized STRING triples,
  e.g. *Knockout of IFNGR1 → higher CD25; read as: IFNGR1 represses IL2RA, in
  CD25 level, T cells (high coverage) (GSE242880 …; BARCS estimate +0.24, FDR
  0.0073).* With a curated readout the sentence says what the sign means; without
  one it says which way the guides moved. From a readout's note only a reading of
  the gene is kept; the paper's example groups ("Hippo pathway, e.g. NF2") are
  dropped, since they are not about every hit. Readouts are unreviewed drafts.
- `reports/barcs_findings.gmt`: Enrichr-style gene sets, one per eligible
  primary contrast and direction, 5–500 genes, each species' own symbols.

`curation/readout_target.tsv` has one row per curated readout label: the
canonical name it shares with readouts that measure the same thing (conditions
such as sort round or co-drug stay on the Contrast), its kind (`gene_level`,
`reporter`, `pathway_activity`, `process`), the genes it measures, and for
pathway readouts the pathway and whether a higher readout means more or less of
its activity. The build stops if a curated readout is missing from it. The
pathway columns are recorded for the pathway layer and do not make edges yet.
The table is an unreviewed draft.

### Looking at the graph

The two TSVs are the source of truth. `graph_export.py` derives three views
from them, because the whole graph (about 178k nodes and 430k edges) is too
large to draw at once:

- **Schema:** [`reports/graph_schema.md`](reports/graph_schema.md) draws each
  node kind and relation once, with its count in the current build, as a
  Mermaid diagram that GitHub renders. `build.sh` regenerates it.
- **Whole graph:** `build/statements/statements.graphml`, directed, with node
  columns and edge properties as attributes. Open it in Cytoscape (File →
  Import → Network from File) or Gephi, or with `networkx.read_graphml`.
- **One node's neighbourhood:** Cytoscape JSON for a gene symbol (all species)
  or any node id: its Findings and PaperClaims, and their contrasts,
  phenotypes, series and publications, without fanning out to the other genes
  in each contrast. MYB gives 105 nodes and 143 edges.

```sh
uv run python -m barcs_kg.graph_export graphml build/statements build/statements/statements.graphml
uv run python -m barcs_kg.graph_export neighborhood build/statements MYB build/statements/MYB.cyjs
```

Counts are in `reports/statements_summary.json`.

## What is in the graph

| Layer | Table | Source |
|---|---|---|
| Publication, GEO series | `publication`, `series` | `meta.json` |
| Experiment design, samples | `design`, `sample` | `design*.json` |
| Contrast (with orientation of a positive estimate) | `contrast` | `design*.json` analyses + `run_info.json` |
| Gene-level result, **every tested element** | `result` | `results/<analysis>/genes.csv.gz` |
| Paper claim (named gene) | `claim`, `comparison` | `compare*.json` |
| Why BARCS and the paper part ways (partial / differ records; draft, needs manual check) | `series_disagreement` | `curation/disagreement_reasons.tsv` |
| Organism, modality, selection class | `series_annotation`, `contrast_annotation` | rules in `annotate.py`, each with a `*_basis` |
| Element type and gene identity | `element`, `element_gene` | `annotate.py` (promoters, peaks, pairs, miRNA, lncRNA, Excel-mangled names) |
| Gene → STRING protein | `gene_protein` | STRING aliases; ambiguous and unmapped symbols kept with their match type |
| STRING physical (≥400), functional (≥700), regulatory (≥400, directed, signed channels) | `string_*` | STRING v12.5 bulk files |
| Ontology and pathway terms (GO BP/MF/CC, Reactome, WikiPathways, MSigDB Hallmark), per organism, with term size | `term`, `gene_term` | STRING v12.5 `protein.enrichment.terms` via `ontology.py` |
| Term hierarchy: parent links and ancestor closure (GO is_a/part_of, Reactome part_of) | `term_parent`, `term_ancestor` | GO release 2026-08-05 `go-basic.obo`, Reactome 98 |
| GO evidence for each STRING (protein, GO term): best class, codes, BARCS-corpus PMIDs cited, `independent` of screens | `gene_term_evidence` | GO release 2026-08-05 `<ORG>-uniprot.gaf.gz`, propagated over is_a/part_of |

`independent` = at least one annotation that is not high-throughput (HTP, HDA,
HMP, HGI, HEP), not electronic (IEA) and does not cite a paper in the BARCS
corpus. Use it before calling a link "unexplained" or "known": a GO term a
screen put there cannot explain that screen's hit (for example QRICH1's
unfolded-protein-response terms cite a corpus paper and only it). About 15% of
STRING's human GO pairs have no support in this GO release (release drift);
queries report them as `not in GO release`.

The three sign conventions stay separate: `contrast_annotation.modality`
(what the perturbation does), `contrast.orientation` (what a positive
estimate means for guide abundance), and `string_regulatory.positive/negative`
(biological regulation). The link between the second and a phenotype,
`contrast_annotation.readout` / `positive_estimate_means`, is **not filled
in**; `interpret_perturbation_effect` abstains until it is.

## Curation

`curation/*.template.tsv` are written on every build with what the graph
already knows. Copy one to `contrast_readout.tsv` or `claim_direction.tsv`,
fill the blank columns, and rebuild; `annotate.py` merges whatever is filled.

`curation/disagreement_reasons.tsv` says why BARCS and the paper part ways for
each reanalysis labelled `partial` or `differ`: a `reason`, an optional second
one (`also`) and a `family` (`less_certain`, `evidence_against`,
`not_comparable`; the vocabulary is in the file header). `annotate.py` loads it
into `series_disagreement` and skips rows whose agreement no longer matches
`meta.json`. **It is a draft** written from the agent-written verdicts, not from
the counts: fill `checked_by` row by row after checking, and quote no count
from it in the paper until every row used is checked.

## Modules

| File | Does |
|---|---|
| `barcs_kg/ingest.py` | BARCS records → SQLite |
| `barcs_kg/annotate.py` | organism, modality, selection class, element types, curation merge |
| `barcs_kg/string_db.py` | STRING v12.5 mapping and networks |
| `barcs_kg/analyses.py` | gap analyses → `reports/*.tsv`, `reports/summary.json` |
| `barcs_kg/pathways.py` | pathway map: STRING pairs hit together across papers, grouped into modules |
| `barcs_kg/statements.py` | findings and paper claims as nodes; sentences; GMT gene sets |
| `barcs_kg/graph_export.py` | the statement graph's schema with counts, GraphML, one node's neighbourhood as Cytoscape JSON |
| `barcs_kg/unified.py`, `viz/layout.mjs` | the whole graph as JSON and GraphML, with a ForceAtlas2 layout |
| `barcs_kg/export_viz.py` | inlines the page's data into `viz/explorer.template.html` → `viz/explorer.html` |
| `barcs_kg/similarity.py` | screen-to-screen profile correlation (not in the build; confounded by fitness, see above) |
| `barcs_kg/tools.py` | agent tools (JSON in, JSON out) |
