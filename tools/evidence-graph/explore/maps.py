"""Exploratory maps of BARCS screens and genes (UMAP, t-SNE, PCA). Not part of build.sh.

    cd tools/evidence-graph
    uv run python -m barcs_kg.similarity build/barcs_kg.sqlite reports build/similarity.json
    PYTHONPATH=. uv run --with umap-learn --with scikit-learn --with plotly --with kaleido \\
        python explore/maps.py build/barcs_kg.sqlite reports build/similarity.json explore/maps

1. Screens: UMAP / t-SNE on similarity.py's permutation-calibrated z, coloured by
   biology area (curation/screen_areas.tsv), same-paper pairs drawn as lines as a
   positive control; PCA of the fitness-removed profiles alongside.
2. Genes: recurrent non-essential hits (hit in >= 2 papers), known modules
   highlighted; small complexes and pathways scored for co-clustering against
   random gene sets of the same sizes.
3. Development: per-screen GO:BP enrichment over each screen's own tested genes.

The gene matrix follows similarity.py: signed z from p, inverse-normal per
contrast, frequent hitters dropped, fitness axis regressed out.

The term scoring in 2 and all of 3 read the `term` and `gene_term` tables of the
ontology layer (branch kelly/ontology-layer-review, not yet on main). On a
database built without them those parts are skipped.
"""

import csv, sqlite3, sys, json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import norm, mannwhitneyu
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.neighbors import NearestNeighbors
import umap
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from barcs_kg.analyses import Graph
from barcs_kg.similarity import inverse_normal, TAXA, MIN_GENES

DB, REPORTS, SIM, OUT = sys.argv[1:5]

SEED = 7
con = sqlite3.connect(DB)
g = Graph(con)
human = {n.upper(): s for s, n in g.name.items() if s.startswith("9606.")}
rec = list(csv.DictReader(open(f"{REPORTS}/recurrence.tsv"), delimiter="\t"))
drop = {human[r["gene"].upper()] for r in rec
        if r["taxon"] == "9606" and float(r["q"]) < 0.05 and int(r["n_selection_classes"]) >= 3
        and r["gene"].upper() in human}

profiles = {}
for c in g.contrast.values():
    if not c["eligible"] or c["taxon"] not in TAXA or not g.res.get(c["cid"]):
        continue
    v = {}
    for s, (est, p, fdr, _) in g.res[c["cid"]].items():
        hs = human.get(g.name[s].upper())
        if hs is None or p is None or hs in drop:
            continue
        z = -norm.ppf(max(p, 1e-300) / 2) * (1.0 if est > 0 else -1.0)
        if hs not in v or abs(z) > abs(v[hs]):
            v[hs] = z
    if len(v) >= MIN_GENES:
        profiles[c["cid"]] = v

cids = sorted(profiles)
proteins = sorted({s for v in profiles.values() for s in v})
pidx = {p: i for i, p in enumerate(proteins)}
X = np.zeros((len(proteins), len(cids))); M = np.zeros_like(X)
for j, cid in enumerate(cids):
    rows = np.fromiter((pidx[s] for s in profiles[cid]), int, len(profiles[cid]))
    X[rows, j] = inverse_normal(np.fromiter(profiles[cid].values(), float, len(profiles[cid])))
    M[rows, j] = 1.0

fit_cols = [j for j, cid in enumerate(cids)
            if g.contrast[cid]["selection"] == "fitness_time" and g.contrast[cid]["modality"] == "KO"
            and g.contrast[cid]["taxon"] == 9606 and (g.contrast[cid]["genes"] or 0) >= 15000]
cover, tot = M[:, fit_cols].sum(1), X[:, fit_cols].sum(1)
fitness = np.divide(tot, cover, out=np.zeros(len(proteins)), where=cover > 0)
R = X.copy()
for j in range(len(cids)):
    if j in fit_cols:
        c2, t2 = cover - M[:, j], tot - X[:, j]
        axis, ok = np.divide(t2, c2, out=np.zeros(len(proteins)), where=c2 > 0), c2 >= 2
    else:
        axis, ok = fitness, cover >= 2
    m = (M[:, j] > 0) & ok
    if m.sum() < MIN_GENES:
        R[:, j] = 0; continue
    a, x = axis[m], X[m, j]
    beta = np.dot(a - a.mean(), x - x.mean()) / max(np.dot(a - a.mean(), a - a.mean()), 1e-9)
    R[m, j] = x - beta * (a - a.mean()); R[~m, j] = 0
R *= M
print(f"matrix: {len(proteins)} genes x {len(cids)} eligible contrasts, {len(fit_cols)} define fitness axis")

from scipy.stats import hypergeom
OUT = Path(OUT); OUT.mkdir(parents=True, exist_ok=True)
SEEDS = (7, 11, 23)
stats = {}

PAL = ["#2a6fdb", "#e3622f", "#1f9e77", "#c03a8e", "#8a6d00", "#6a51a3", "#0f8fa8", "#b5402a",
       "#5a8f29", "#9c6ade", "#d18a00", "#4c4c4c"]

def knn_fold(E, labels, k=8, n_shuffle=200, metric="euclidean"):
    labels = np.asarray(labels)
    nn = NearestNeighbors(n_neighbors=k + 1, metric=metric).fit(E).kneighbors(E, return_distance=False)[:, 1:]
    obs = (labels[nn] == labels[:, None]).mean()
    rng = np.random.default_rng(1)
    null = np.array([(l[nn] == l[:, None]).mean() for l in (rng.permutation(labels) for _ in range(n_shuffle))])
    return dict(observed=float(obs), shuffled=float(null.mean()), p=float((np.sum(null >= obs) + 1) / (n_shuffle + 1)))

# ============ 1. screens ============
sim = json.load(open(SIM))
scids = [c["id"] for c in sim["contrasts"]]
n = len(scids)
Z = np.zeros((n, n)); has = np.zeros((n, n), bool)
same_paper = []
for p in sim["pairs"]:
    Z[p["a"], p["b"]] = Z[p["b"], p["a"]] = p["z"]; has[p["a"], p["b"]] = has[p["b"], p["a"]] = True
    if p["same_paper"]:
        same_paper.append((p["a"], p["b"]))
D = np.where(has, 1.0 / (1.0 + np.clip(Z, 0, None)), 1.0)
np.fill_diagonal(D, 0)

area = {}
for line in open("curation/screen_areas.tsv"):
    if line.startswith("#") or line.startswith("gse"):
        continue
    f = line.rstrip("\n").split("\t")
    if len(f) >= 2:
        area[f[0]] = f[1]
ann = {r[0]: r[1] for r in con.execute("SELECT contrast_id, readout FROM contrast_annotation")}
labels_tsv = {r["contrast_id"]: r["label"] for r in csv.DictReader(open("curation/screen_labels.tsv"), delimiter="\t")}
SPECIES = {9606: "human", 10090: "mouse", 10116: "rat", 9913: "cow"}
smeta = []
for cid in scids:
    c = g.contrast[cid]
    smeta.append(dict(cid=cid, area=area.get(c["gse"], "unassigned"), modality=c["modality"],
                      selection=c["selection"], species=SPECIES.get(c["taxon"], str(c["taxon"])),
                      pmid=c["pmid"], label=ann.get(cid) or labels_tsv.get(cid) or cid))

semb = {}
for s in SEEDS:
    semb[("UMAP", s)] = umap.UMAP(metric="precomputed", n_neighbors=10, min_dist=0.4, random_state=s).fit_transform(D)
    semb[("t-SNE", s)] = TSNE(metric="precomputed", init="random", perplexity=12, random_state=s).fit_transform(D)
# PCA on the screens' residual profiles (genes tested in most screens), for the readable axes
cols = [cids.index(c) for c in scids]
rows = M[:, cols].mean(1) >= 0.8
Rs = R[rows][:, cols]
Rs = (Rs - Rs.mean(0)) / np.maximum(Rs.std(0), 1e-9)
pca = PCA(n_components=5, random_state=0).fit(Rs.T)
spc = pca.transform(Rs.T)
gl = [g.name[proteins[i]] for i in np.flatnonzero(rows)]
pc_genes = {f"PC{k+1}": dict(var=float(pca.explained_variance_ratio_[k]),
                             top_pos=[gl[i] for i in np.argsort(-pca.components_[k])[:12]],
                             top_neg=[gl[i] for i in np.argsort(pca.components_[k])[:12]],
                             top_screens=[smeta[i]["label"] for i in np.argsort(-np.abs(spc[:, k]))[:6]])
            for k in range(3)}
stats["screens"] = {"n": n, "pca": pc_genes, "knn": {}}
for (meth, s), E in semb.items():
    for f in ("area", "selection", "species", "pmid"):
        stats["screens"]["knn"][f"{meth} seed{s} {f}"] = knn_fold(E, [m[f] for m in smeta])
# same-paper check in layout space: median distance same-paper vs all pairs
for (meth, s), E in semb.items():
    d_all = np.linalg.norm(E[:, None] - E[None], axis=-1)
    sp = np.median([d_all[a, b] for a, b in same_paper]); al = np.median(d_all[np.triu_indices(n, 1)])
    stats["screens"][f"{meth} seed{s} same_paper_distance_ratio"] = float(sp / al)

def screen_fig(E, title, fname, color="area"):
    fig = go.Figure()
    for a, b in same_paper:
        fig.add_trace(go.Scatter(x=E[[a, b], 0], y=E[[a, b], 1], mode="lines", showlegend=False,
                                 line=dict(color="rgba(120,120,120,0.35)", width=1), hoverinfo="skip"))
    order = [l for l, _ in Counter(m[color] for m in smeta).most_common()]
    for i, l in enumerate(order):
        idx = [k for k, m in enumerate(smeta) if m[color] == l]
        fig.add_trace(go.Scatter(
            x=E[idx, 0], y=E[idx, 1], mode="markers+text", name=l,
            marker=dict(size=10, color=PAL[i % len(PAL)], symbol=["circle", "square", "diamond", "triangle-up"][
                0], line=dict(width=0.5, color="white")),
            text=[smeta[k]["label"][:28] for k in idx], textposition="top center", textfont=dict(size=7, color="#555"),
            hovertext=[f"{smeta[k]['cid']}<br>{smeta[k]['label']}<br>{smeta[k]['area']} · {smeta[k]['selection']} · "
                       f"{smeta[k]['modality']} · {smeta[k]['species']}" for k in idx], hoverinfo="text"))
    fig.update_layout(title=title, height=900, width=1200, template="plotly_white",
                      xaxis=dict(showticklabels=False, title=""), yaxis=dict(showticklabels=False, title=""))
    fig.write_html(OUT / f"{fname}.html", include_plotlyjs="cdn")
    fig.write_image(OUT / f"{fname}.png", scale=2)

screen_fig(semb[("UMAP", 7)], f"Screens ({n}): UMAP on permutation-calibrated similarity, coloured by biology area; "
           "grey lines join screens from the same paper", "screens_umap_by_area")
screen_fig(semb[("t-SNE", 7)], f"Screens ({n}): t-SNE on permutation-calibrated similarity, by biology area",
           "screens_tsne_by_area")
screen_fig(spc[:, :2], f"Screens: PCA of fitness-removed profiles (PC1 {pca.explained_variance_ratio_[0]:.0%}, "
           f"PC2 {pca.explained_variance_ratio_[1]:.0%})", "screens_pca_by_area")

# ============ 2. genes ============
rec = list(csv.DictReader(open(f"{REPORTS}/recurrence.tsv"), delimiter="\t"))
papers_hit = defaultdict(int); fit_prior = set()
for r in rec:
    hs = human.get(r["gene"].upper())
    if hs:
        papers_hit[hs] = max(papers_hit[hs], int(r["papers_hit"]))
        if r["fitness_prior"] == "1":
            fit_prior.add(hs)
keep = np.array([i for i, p in enumerate(proteins)
                 if papers_hit.get(p, 0) >= 2 and p not in fit_prior and p not in drop
                 and M[i].mean() >= 0.3 and abs(fitness[i]) < 2])
Gm = R[keep]
Gm = Gm / np.maximum(np.linalg.norm(Gm, axis=1, keepdims=True), 1e-9)
P = PCA(n_components=30, random_state=0).fit_transform(Gm)
gsym = [g.name[proteins[i]] for i in keep]
print(f"genes kept: {len(keep)}")

MODULES = {
    "IFN-γ / JAK-STAT": "IFNGR1 IFNGR2 JAK1 JAK2 STAT1 IRF1",
    "Antigen presentation": "B2M TAP1 TAP2 TAPBP HLA-A HLA-B HLA-C NLRC5",
    "Hippo": "NF2 LATS1 LATS2 AMOTL2 TAOK1 SAV1 MOB1A MOB1B PTPN14 YAP1 TEAD1 WWTR1",
    "GATOR / mTORC1": "NPRL2 NPRL3 DEPDC5 MIOS WDR24 WDR59 SEH1L SZT2 KPTN ITFG2 RRAGA RRAGC LAMTOR1 LAMTOR2 LAMTOR3 LAMTOR4 LAMTOR5 RPTOR TSC1 TSC2",
    "KEAP1-NRF2": "KEAP1 NFE2L2 CUL3",
    "ER membrane complex": "EMC1 EMC2 EMC3 EMC4 MMGT1 EMC6 EMC7 EMC8 EMC9 EMC10",
    "UFMylation": "UFM1 UFL1 UFC1 UBA5 DDRGK1 CDK5RAP3",
    "HUSH": "TASOR MPHOSPH8 PPHLN1 MORC2 SETDB1",
}
sym_idx = {s.upper(): k for k, s in enumerate(gsym)}
glabel = ["other"] * len(keep)
present = {}
for mname, genes in MODULES.items():
    hit = [x for x in genes.split() if x in sym_idx]
    present[mname] = hit
    for x in hit:
        glabel[sym_idx[x]] = mname

HAS_TERMS = con.execute("SELECT count(*) FROM sqlite_master WHERE name IN ('term', 'gene_term')").fetchone()[0] == 2
if not HAS_TERMS:
    print("no term/gene_term tables (ontology layer): skipping term co-clustering and development enrichment")
# smallest informative term per gene, for hover; complex/pathway co-clustering in PCA space
tnames = {t: (nm, src, nt) for t, nm, src, nt in con.execute(
    "SELECT term_id, name, source, n_tested FROM term WHERE taxon=9606 AND source IN ('Reactome','GO:CC') "
    "AND n_tested BETWEEN 5 AND 40")} if HAS_TERMS else {}
gterms = defaultdict(list)
kept_sids = {proteins[i]: k for k, i in enumerate(keep)}
for sid, t in (con.execute("SELECT string_id, term_id FROM gene_term WHERE string_id LIKE '9606.%'") if HAS_TERMS else []):
    if t in tnames and sid in kept_sids:
        gterms[t].append(kept_sids[sid])
nn = NearestNeighbors(n_neighbors=11, metric="cosine").fit(P).kneighbors(P, return_distance=False)[:, 1:]
term_rows = []
for t, ks in gterms.items():
    if len(ks) < 4:
        continue
    mask = np.zeros(len(keep), bool); mask[ks] = True
    obs = mask[nn[mask]].mean(); exp = (mask.sum() - 1) / (len(keep) - 1)
    term_rows.append((obs / exp, t, tnames[t][0], tnames[t][1], int(mask.sum()), float(obs)))
term_rows.sort(reverse=True)
fold = np.array([r[0] for r in term_rows], dtype=float)
# null: random gene sets of the same sizes
rng = np.random.default_rng(5)
null_fold = []
for _, _, _, _, size, _ in term_rows:
    ks = rng.choice(len(keep), size, replace=False); mask = np.zeros(len(keep), bool); mask[ks] = True
    null_fold.append(mask[nn[mask]].mean() / ((size - 1) / (len(keep) - 1)))
stats["genes"] = {
    "kept": int(len(keep)), "modules_present": present,
    "terms_scored": len(term_rows),
    "terms_fold_ge_5": int((fold >= 5).sum()), "random_sets_fold_ge_5": int((np.array(null_fold) >= 5).sum()),
    "top_terms": [dict(term=r[2], source=r[3], members=r[4], fold=round(r[0], 1)) for r in term_rows[:30]],
}
best_term = {}
for f, t, nm, src, size, _ in sorted(term_rows):
    if f >= 5:
        mask_ks = gterms[t]
        for k in mask_ks:
            best_term[k] = nm
gemb = {}
for s in SEEDS:
    gemb[("UMAP", s)] = umap.UMAP(n_neighbors=15, min_dist=0.15, metric="cosine", random_state=s).fit_transform(P)
gemb[("t-SNE", 7)] = TSNE(perplexity=30, init="pca", random_state=7).fit_transform(P)
stats["genes"]["module_knn"] = {}
for key, E in gemb.items():
    lab = np.array(glabel)
    nnE = NearestNeighbors(n_neighbors=6).fit(E).kneighbors(E, return_distance=False)[:, 1:]
    stats["genes"]["module_knn"][f"{key[0]} seed{key[1]}"] = {
        m: round(float((lab[nnE[lab == m]] == m).mean()), 2) for m in MODULES if (lab == m).sum() >= 3}

def gene_fig(E, title, fname):
    fig = go.Figure()
    other = [k for k, l in enumerate(glabel) if l == "other"]
    fig.add_trace(go.Scattergl(x=E[other, 0], y=E[other, 1], mode="markers", name="other recurrent hits",
                               marker=dict(size=4, color="#c8c8c8", opacity=0.6),
                               text=[f"{gsym[k]}<br>{best_term.get(k, '')}" for k in other], hoverinfo="text"))
    for i, mname in enumerate(MODULES):
        idx = [k for k, l in enumerate(glabel) if l == mname]
        if not idx: continue
        fig.add_trace(go.Scatter(x=E[idx, 0], y=E[idx, 1], mode="markers+text", name=f"{mname} ({len(idx)})",
                                 marker=dict(size=9, color=PAL[i % len(PAL)], line=dict(width=0.5, color="white")),
                                 text=[gsym[k] for k in idx], textposition="top center", textfont=dict(size=8),
                                 hoverinfo="text"))
    fig.update_layout(title=title, height=850, width=1200, template="plotly_white",
                      xaxis=dict(showticklabels=False), yaxis=dict(showticklabels=False))
    fig.write_html(OUT / f"{fname}.html", include_plotlyjs="cdn")
    fig.write_image(OUT / f"{fname}.png", scale=2)

gene_fig(gemb[("UMAP", 7)], f"Recurrent non-essential hits ({len(keep)} genes, hit in ≥2 papers): UMAP, "
         "known modules highlighted", "genes_umap_modules")
gene_fig(gemb[("t-SNE", 7)], f"Recurrent non-essential hits ({len(keep)} genes): t-SNE", "genes_tsne_modules")
gene_fig(gemb[("UMAP", 23)], "Same genes, UMAP with another seed (stability check)", "genes_umap_modules_seed23")

# ============ 3. development ============
dev_gse = {gse for gse, a in area.items() if a == "development"} if HAS_TERMS else set()
go_bp = {t: nm for t, nm in con.execute(
    "SELECT term_id, name FROM term WHERE taxon=9606 AND source='GO:BP' AND n_proteins BETWEEN 10 AND 300")} if HAS_TERMS else {}
term_genes = defaultdict(set)
for sid, t in (con.execute("SELECT string_id, term_id FROM gene_term WHERE string_id LIKE '9606.%'") if HAS_TERMS else []):
    if t in go_bp:
        term_genes[t].add(sid)
dev_rows, dev_tbl = [], {}
for c in g.contrast.values():
    if c["gse"] not in dev_gse or not c["primary"] or not g.res.get(c["cid"]):
        continue
    tested, hit = set(), set()
    for s, (est, p, fdr, _) in g.res[c["cid"]].items():
        hs = human.get(g.name[s].upper())
        if hs is None: continue
        tested.add(hs)
        if fdr is not None and fdr < 0.10: hit.add(hs)
    if len(hit) < 5: continue
    N, K = len(tested), len(hit)
    res_t = []
    for t, gs in term_genes.items():
        m = len(gs & tested)
        if m < 5: continue
        k = len(gs & hit)
        if k < 2: continue
        res_t.append((hypergeom.sf(k - 1, N, m, K), t, k, m))
    if not res_t: continue
    ps = np.array([r[0] for r in res_t]); o = np.argsort(ps)
    q = np.minimum.accumulate((ps[o] * len(ps) / np.arange(1, len(ps) + 1))[::-1])[::-1]
    top = [(min(1, q[i]), res_t[o[i]]) for i in range(len(o))]
    label = ann.get(c["cid"]) or labels_tsv.get(c["cid"]) or c["cid"]
    dev_tbl[c["cid"]] = {res_t[o[i]][1]: -np.log10(max(min(1, q[i]), 1e-12)) for i in range(len(o))}
    dev_rows.append(dict(contrast=c["cid"], label=label, tested=N, hits=K, eligible=bool(c["eligible"]),
                         top=[dict(term=go_bp[r[1]], q=float(qq), hits_in_term=r[2], term_tested=r[3])
                              for qq, r in top[:5]]))
stats["development"] = dev_rows
sel_terms = []
for d in dev_rows:
    for x in d["top"][:3]:
        if x["q"] < 0.05:
            t = [k for k, v in go_bp.items() if v == x["term"]][0]
            if t not in sel_terms: sel_terms.append(t)
if sel_terms:
    rows_c = [d["contrast"] for d in dev_rows]
    H = np.array([[dev_tbl[c].get(t, 0) for t in sel_terms] for c in rows_c])
    fig = go.Figure(go.Heatmap(z=H, x=[go_bp[t][:45] for t in sel_terms],
                               y=[f"{d['label'][:40]} ({d['hits']}/{d['tested']})" for d in dev_rows],
                               colorscale="Blues", colorbar=dict(title="−log10 q")))
    fig.update_layout(title="Development screens: GO:BP terms enriched among hits (background = each screen's tested genes)",
                      height=300 + 24 * len(rows_c), width=1300, template="plotly_white",
                      xaxis=dict(tickangle=45, tickfont=dict(size=9)), yaxis=dict(tickfont=dict(size=9)),
                      margin=dict(l=320, b=260))
    fig.write_html(OUT / "development_term_heatmap.html", include_plotlyjs="cdn")
    fig.write_image(OUT / "development_term_heatmap.png", scale=2)

json.dump(stats, open(OUT / "maps_stats.json", "w"), indent=1, default=float)
print(json.dumps({k: v for k, v in stats.items() if k != "development"}, indent=1, default=float)[:6000])
for d in dev_rows:
    print(f"{d['label'][:45]:45s} {d['hits']:5d}/{d['tested']:5d} elig={d['eligible']!s:5s} "
          + " | ".join(f"{x['term'][:40]} q={x['q']:.1g}" for x in d["top"][:3]))
