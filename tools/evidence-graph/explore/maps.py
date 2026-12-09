"""Screen map: do screens of similar biology give similar gene-level profiles?

    cd tools/evidence-graph
    for s in z estimate shrunk; do
      uv run python -m barcs_kg.similarity build/barcs_kg.sqlite reports build/similarity_$s.json $s
      uv run --with umap-learn --with scikit-learn --with plotly --with kaleido \\
          python explore/maps.py build/similarity_$s.json build/maps_$s
    done

explore/maps/ holds the shrunk run (pictures and maps_stats.json) and the
stats of the other two (maps_stats_z.json, maps_stats_estimate.json).

Exploratory; not part of build.sh. One point per eligible primary contrast,
coloured by the biology area of its series (curation/screen_areas.tsv).

Distance is 1 - r, where r is similarity.py's correlation of two screens'
fitness-removed profiles (one score per gene: the p-value's signed z, BARCS's
estimate, or the estimate shrunk by its standard error; inverse-normal per
contrast, frequent hitters dropped, fitness axis regressed out). It runs from 0 to 2, so a negative
correlation counts as further apart than no correlation. Pairs that
similarity.py does not score (fewer than its minimum of shared genes) get r = 0.

Agreement is measured in that distance, not in a 2-D layout: for each screen,
the share of its k nearest screens *from other papers* that have its area.
The null shuffles areas between papers, so a paper's screens keep one label
together. Same-paper pairs are the positive control: if they are not closer
than other pairs, the distance is not working.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import umap
from sklearn.manifold import TSNE

BASE = Path(__file__).resolve().parents[1]
SIM = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "build" / "similarity.json"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else BASE / "explore" / "maps"
SEEDS = (7, 11, 23)
K = 5
N_SHUFFLE = 1000
PAL = ["#2a6fdb", "#e3622f", "#1f9e77", "#c03a8e", "#8a6d00", "#6a51a3", "#0f8fa8"]


def read_tsv(path):
    with open(path) as fh:
        return list(csv.DictReader((line for line in fh if not line.startswith("#")), delimiter="\t"))


def distance_matrix(sim):
    n = len(sim["contrasts"])
    r = np.zeros((n, n))
    scored = np.zeros((n, n), bool)
    for p in sim["pairs"]:
        r[p["a"], p["b"]] = r[p["b"], p["a"]] = p["r"]
        scored[p["a"], p["b"]] = scored[p["b"], p["a"]] = True
    np.fill_diagonal(scored, True)
    d = 1.0 - r
    np.fill_diagonal(d, 0.0)
    return d, scored


def agreement(d, labels, paper, k=K):
    """Share of each screen's k nearest other-paper screens with the same label, averaged."""
    labels, paper = np.asarray(labels), np.asarray(paper)
    hits = []
    for i in range(len(labels)):
        other = np.flatnonzero(paper != paper[i])
        nn = other[np.argsort(d[i, other], kind="stable")[:k]]
        hits.append(nn)
    nn = np.array(hits)

    def score(lab):
        return float((lab[nn] == lab[:, None]).mean())

    obs = score(labels)
    papers = sorted(set(paper))
    per_paper = {p: labels[paper == p][0] for p in papers}
    rng = np.random.default_rng(1)
    null = []
    for _ in range(N_SHUFFLE):
        perm = dict(zip(papers, rng.permutation([per_paper[p] for p in papers])))
        null.append(score(np.array([perm[p] for p in paper])))
    null = np.array(null)
    return {"observed": round(obs, 3), "shuffled_mean": round(float(null.mean()), 3),
            "shuffled_95": round(float(np.quantile(null, 0.95)), 3),
            "p": round(float((np.sum(null >= obs) + 1) / (N_SHUFFLE + 1)), 4)}


def auc(closer, further):
    """P(a value from `closer` is below one from `further`), ties counted half."""
    from scipy.stats import mannwhitneyu
    return float(1 - mannwhitneyu(closer, further).statistic / (len(closer) * len(further)))


def pcoa(d):
    n = len(d)
    j = np.eye(n) - 1.0 / n
    b = -0.5 * j @ (d ** 2) @ j
    w, v = np.linalg.eigh(b)
    order = np.argsort(w)[::-1]
    w, v = w[order], v[:, order]
    share = w[:2] / w[w > 0].sum()
    return v[:, :2] * np.sqrt(np.maximum(w[:2], 0)), share


def figure(coords, meta, same_paper, title, name):
    fig = go.Figure()
    for a, b in same_paper:
        fig.add_trace(go.Scatter(x=coords[[a, b], 0], y=coords[[a, b], 1], mode="lines", showlegend=False,
                                 line=dict(color="rgba(120,120,120,0.35)", width=1), hoverinfo="skip"))
    for i, (area, _) in enumerate(Counter(m["area"] for m in meta).most_common()):
        idx = [k for k, m in enumerate(meta) if m["area"] == area]
        fig.add_trace(go.Scatter(
            x=coords[idx, 0], y=coords[idx, 1], mode="markers+text", name=f"{area} ({len(idx)})",
            marker=dict(size=10, color=PAL[i % len(PAL)], line=dict(width=0.5, color="white")),
            text=[meta[k]["label"][:28] for k in idx], textposition="top center",
            textfont=dict(size=7, color="#555"),
            hovertext=[f"{meta[k]['id']}<br>{meta[k]['label']}<br>{meta[k]['area']} · {meta[k]['selection']} · "
                       f"{meta[k]['modality']} · {meta[k]['species']} · PMID {meta[k]['pmid']}" for k in idx],
            hoverinfo="text"))
    fig.update_layout(title=title, height=900, width=1200, template="plotly_white",
                      xaxis=dict(showticklabels=False), yaxis=dict(showticklabels=False))
    fig.write_html(OUT / f"{name}.html", include_plotlyjs="cdn")
    fig.write_image(OUT / f"{name}.png", scale=1.3)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sim = json.load(open(SIM))
    area = {r["gse"]: r["area"] for r in read_tsv(BASE / "curation" / "screen_areas.tsv")}
    label = {r["contrast_id"]: r["label"] for r in read_tsv(BASE / "curation" / "screen_labels.tsv")}
    label |= {r["contrast_id"]: r["readout"] for r in read_tsv(BASE / "curation" / "contrast_readout.tsv")
              if r["contrast_id"] not in label}
    species = {9606: "human", 10090: "mouse", 10116: "rat", 9913: "cattle"}
    meta = [{"id": c["id"], "pmid": c["pmid"], "area": area.get(c["id"].split(":")[0], "unassigned"),
             "selection": c["selection"], "modality": c["modality"],
             "species": species.get(c["taxon"], str(c["taxon"])), "label": label.get(c["id"], c["id"])}
            for c in sim["contrasts"]]
    paper = [m["pmid"] for m in meta]
    d, scored = distance_matrix(sim)
    n = len(meta)
    iu = np.triu_indices(n, 1)
    same = np.array([[paper[a] == paper[b] for b in range(n)] for a in range(n)])
    same_paper = [(a, b) for a, b in zip(*iu) if same[a, b]]

    stats = {
        "screens": n, "papers": len(set(paper)), "pairs": len(iu[0]),
        "pairs_unscored_set_to_r0": int((~scored[iu]).sum()),
        "pairs_negative_r": int(((d[iu] > 1) & scored[iu]).sum()),
        "median_r": {"same_paper": round(float(1 - np.median(d[iu][same[iu]])), 3),
                     "other_papers": round(float(1 - np.median(d[iu][~same[iu]])), 3)},
        # r is small for nearly every pair, so compare ranks: how often a same-paper pair is
        # closer than an other-paper pair (0.5 = no better than chance)
        "same_paper_closer_auc": round(auc(d[iu][same[iu]], d[iu][~same[iu]]), 3),
        "areas": dict(Counter(m["area"] for m in meta)),
        "agreement_in_distance": {f: agreement(d, [m[f] for m in meta], paper)
                                  for f in ("area", "selection", "species")},
        "agreement_in_layout": {},
    }

    layouts = {}
    for s in SEEDS:
        layouts[f"UMAP seed {s}"] = umap.UMAP(metric="precomputed", n_neighbors=10, min_dist=0.4,
                                              random_state=s).fit_transform(d)
        layouts[f"t-SNE seed {s}"] = TSNE(metric="precomputed", init="random", perplexity=12,
                                          random_state=s).fit_transform(d)
    for name, xy in layouts.items():
        dxy = np.linalg.norm(xy[:, None] - xy[None], axis=-1)
        stats["agreement_in_layout"][name] = agreement(dxy, [m["area"] for m in meta], paper)
    pc, share = pcoa(d)
    stats["pcoa_variance_share"] = [round(float(x), 4) for x in share]

    a = stats["agreement_in_distance"]["area"]
    sub = (f"{n} screens from {stats['papers']} papers; distance 1 − r. Nearest {K} other-paper screens share "
           f"the area {a['observed']:.0%} (papers shuffled: {a['shuffled_mean']:.0%}). Grey lines: same paper.")
    figure(layouts["UMAP seed 7"], meta, same_paper, f"Screens by biology area, UMAP<br><sup>{sub}</sup>",
           "screens_umap_by_area")
    figure(layouts["t-SNE seed 7"], meta, same_paper, f"Screens by biology area, t-SNE<br><sup>{sub}</sup>",
           "screens_tsne_by_area")
    figure(pc, meta, same_paper,
           f"Screens by biology area, PCoA (axis 1 {share[0]:.1%}, axis 2 {share[1]:.1%})<br><sup>{sub}</sup>",
           "screens_pcoa_by_area")
    json.dump(stats, open(OUT / "maps_stats.json", "w"), indent=1)
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
