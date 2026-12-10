"""Findings as nodes: the evidence graph in statement form, and two renderings.

    uv run python -m barcs_kg.statements build/barcs_kg.sqlite reports curation build/statements

A screen result is an n-ary statement (this element, perturbed this way, in
this contrast, moved guides this far, at this FDR, and the paper did or did not
name it), so each one is a node of its own rather than a labelled edge. The
perturbation modality is a property of the contrast, not an edge type, so
CRISPRko, CRISPRi and CRISPRa share one schema.

Nodes
  Publication   pmid
  Series        GEO series, model text, agreement with the paper
  Contrast      modality, selection class, orientation, curated readout
  Phenotype     guide_abundance: one per contrast, the relative guide abundance between
                its two conditions (what every screen measures);
                curated_readout: the biological readout, shared by the contrasts that
                have one (80). Labels that measure the same thing share one node, named
                in curation/readout_target.tsv, which also gives its kind (gene_level,
                reporter, pathway_activity, process) and, for a pathway readout, the
                pathway and its sign
  Gene          taxon-qualified symbol ("9606:IFNGR1"); one node per symbol ignoring case,
                no orthology folding. Controls, multi-target guides and
                spreadsheet-mangled symbols annotated as genes are left out (NOT_A_GENE)
  Finding       one element called at BARCS FDR < 0.10 in one primary contrast
  PaperClaim    one gene a paper named, with its status against BARCS

Edges (all directed)
  Series      -published_in->    Publication
  Contrast    -part_of->         Series
  Contrast    -has_phenotype->   Phenotype    (its guide_abundance phenotype)
  Contrast    -has_readout->     Phenotype    (its curated_readout, if any)
  Finding     -measured_in->     Contrast
  Phenotype   -measures->        Gene         (curated readout that is the gene's product or a
                                               reporter of it; a higher readout means more of it)
  Finding     -observes->        Phenotype    (guide_abundance: direction increased/decreased;
                                               curated_readout: the effect the sign means)
  Finding     -perturbs->        Gene         (element is the gene or its promoter)
  PaperClaim  -made_in->         Contrast
  PaperClaim  -about->           Gene         (the named element's gene, as for findings;
                                               none for regions, controls and multi-target)
  Finding     -calls_claimed_gene-> PaperClaim (BARCS calls the gene the paper named; the
                                               sign is not compared, so this is not agreement)

STRING and other gene-gene knowledge are not edges of this graph: they hold in no
screen's context, and a path through them would chain observations across
contexts. They stay in the string_* tables, queried with tools.get_string_neighbors.

What a finding observes is guide abundance under a selection. A gene -> pathway
statement is an inference from findings plus membership; it is not written here.

Renderings (in the output directory unless noted)
  nodes.tsv, edges.tsv   the graph, loadable into networkx, Cytoscape or Neo4j
  sentences.tsv          one sentence per finding and per paper claim; also the
                         `statement` table of the SQLite file
  reports/barcs_findings.gmt
                         Enrichr-style gene sets, one per eligible primary contrast
                         and direction, 5-500 genes, species' own symbols
  reports/statements_summary.json

A sentence uses the curated readout when the contrast has one, and of its note
only a reading of the gene ("read as: X represses IL2RA"); otherwise it says
which way the guides moved. The paper claim's direction is not compared with
the finding's sign, because claims carry no direction yet.
"""

import csv
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

from barcs_kg.analyses import HIT_FDR, Graph

NOT_ELIGIBLE = "; contrast left out of cross-screen counts: few elements tested or over 10% called"
GMT_MIN, GMT_MAX = 5, 500
MODALITY_WORD = {"KO": "Knockout", "CRISPRi": "CRISPRi knockdown", "CRISPRa": "CRISPRa activation",
                 "KO+CRISPRi": "Knockout/knockdown"}
NOTE = re.compile(r"(.*?)\s*\((.*)\)\s*$")
ORIENT = re.compile(r"guides more abundant in (.+?) than in (.+)$")
INTERACTION = re.compile(r"the (.+?) change is larger in (.+?) than in (.+?) \(interaction\)")
# Elements annotated as a gene ("is") that are not one gene. Checked against the
# symbol, so GFPT1, LUC7L or NEO1 are kept.
NOT_A_GENE = [
    ("excel_date", re.compile(r"\d+")),   # MARCH/SEPT symbols turned into dates by a spreadsheet
    ("control", re.compile(r"(?i)ctrl\d*|intergenic|egfp|gfp|lacz|chr\d+(?:promiscuous|rand)")),
    ("multi_target", re.compile(r"multiKO_.*")),
]
CLAIM_STATUS = {"supported": "BARCS calls it (FDR < 0.10)",
                "borderline": "BARCS does not call it, but it is borderline (FDR < 0.25)",
                "not_supported": "BARCS does not call it",
                "not_tested": "the gene is not in the BARCS result for that contrast"}


def _fmt(x, spec):
    return "NA" if x is None else format(x, spec)


def effect_text(c, symbol, est):
    """What this sign means, from the curated readout if there is one, else guide abundance."""
    means = c["positive_estimate_means"] if est > 0 else c["negative_estimate_means"]
    if means:
        effect = means.split("→", 1)[1].strip() if "→" in means else means.strip()
        m = NOTE.match(effect)
        if m:
            # Curator notes mix readings of the gene, "(gene represses IL2RA; MYB)", with
            # the paper's example groups, "(Hippo pathway, e.g. NF2)". Only the first kind
            # says something about this gene: keep it without its example genes.
            note = re.split(r";|(?:^|,?\s)e\.g\.", m[2])[0].strip()
            reading = re.sub(r"\bgene\b", symbol, note)
            # "IL2RA activates IL2RA"; whole symbols only, so IL2 in "IL2 represses IL2RA" is kept
            whole = rf"(?<![A-Za-z0-9]){re.escape(symbol)}(?![A-Za-z0-9])"
            self_ref = len(re.findall(whole, reading, re.I)) > 1
            effect = (f"{m[1]}; read as: {reading}"
                      if re.search(r"\bgene\b", note) and not self_ref else m[1])
        return effect, True
    m = ORIENT.search(c["orientation"] or "")
    if m:
        return f"guides {'more' if est > 0 else 'less'} abundant in {m[1]} than in {m[2]}", False
    return f"estimate {'positive' if est > 0 else 'negative'}", False


def abundance_label(c):
    """Name a contrast's guide-abundance phenotype from its orientation."""
    o = c["orientation"] or ""
    m = ORIENT.search(o)
    if m:
        what = f"guide abundance, {m[1]} vs {m[2]}"
    else:
        m = INTERACTION.search(o)
        what = (f"change in guide abundance over {m[1]}, {m[2]} vs {m[3]}" if m
                else f"guide abundance, {c['name']}")
    return f"{what} ({c['context']}; {c['gse']} {c['name']})"


def clean_symbol(sym):
    """The symbol with stray trailing punctuation removed ("March1." in GSE206832),
    and the reason it is not a gene, or None."""
    sym = sym.strip().rstrip(".,;")
    for reason, pat in NOT_A_GENE:
        if pat.fullmatch(sym):
            return sym, reason
    return sym, None


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def read_readout_targets(path):
    """curation/readout_target.tsv: curated readout label -> canonical name, kind, target genes."""
    with open(path) as fh:
        rows = csv.DictReader((line for line in fh if not line.startswith("#")), delimiter="\t")
        return {r["readout"]: r for r in rows}


def check_readout_targets(targets):
    """Stop the build if labels merged into one readout disagree, or two readouts share an id."""
    shared = ("kind", "measures", "pathway", "pathway_sign")
    first, names = {}, {}
    for label, t in targets.items():
        name = t["canonical_readout"]
        key = tuple((t[f] or "").strip() for f in shared)
        if first.setdefault(name, (label, key))[1] != key:
            raise SystemExit(f"readout_target.tsv: {label!r} and {first[name][0]!r} merge into "
                             f"{name!r} but differ in {', '.join(shared)}")
        sid = slug(name)
        if names.setdefault(sid, name) != name:
            raise SystemExit(f"readout_target.tsv: {name!r} and {names[sid]!r} "
                             f"both get the id phenotype:readout:{sid}")


def check_element_genes(con):
    """Stop the build if an element is, or is the promoter of, more than one gene.

    Findings and paper claims both take an element's single gene; with two, each
    would pick one and they could disagree.
    """
    multi = con.execute("""
        SELECT gse, element_id, GROUP_CONCAT(DISTINCT symbol) FROM element_gene
        WHERE relation IN ('is', 'promoter_of') GROUP BY gse, element_id
        HAVING COUNT(DISTINCT symbol) > 1 LIMIT 5""").fetchall()
    if multi:
        raise SystemExit("elements mapped to several genes (is/promoter_of); decide how findings "
                         "and claims should treat them: "
                         + "; ".join(f"{g} {e} -> {s}" for g, e, s in multi))


def build(db, reports, curation, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    g = Graph(con)
    labels = {r["contrast_id"]: r["label"] for r in
              csv.DictReader(open(Path(curation) / "screen_labels.tsv"), delimiter="\t")}

    contrasts = {}
    for r in con.execute("""
            SELECT c.contrast_id, c.gse, c.name, c.orientation, c.factor, c.treatment_level,
                   c.reference_level, s.pmid, s.model_text, s.agreement, sa.taxon,
                   a.modality, a.selection_class, a.readout, a.positive_estimate_means,
                   a.negative_estimate_means, a.curated_by
            FROM contrast c JOIN series s USING (gse) JOIN series_annotation sa USING (gse)
            JOIN contrast_annotation a USING (contrast_id) WHERE c.has_results = 1"""):
        d = dict(r)
        meta = g.contrast.get(d["contrast_id"], {})
        if not meta.get("primary"):
            continue
        d["eligible"] = meta["eligible"]
        d["context"] = labels.get(d["contrast_id"]) or d["model_text"] or d["gse"]
        contrasts[d["contrast_id"]] = d

    nodes, edges = {}, []

    def node(nid, kind, **props):
        nodes.setdefault(nid, {"id": nid, "kind": kind, **props})

    gene_key = {}   # (taxon, upper symbol) -> Gene node id; series spell one gene in different cases

    def gene(taxon, sym):
        gid = gene_key.setdefault((taxon, sym.upper()), f"gene:{taxon}:{sym}")
        node(gid, "Gene", label=gid.split(":", 2)[2], taxon=taxon)
        return gid

    for p in con.execute("SELECT pmid, title, journal, published_date FROM publication"):
        node(f"pmid:{p['pmid']}", "Publication", label=p["title"] or p["pmid"],
             journal=p["journal"], date=p["published_date"])
    targets = read_readout_targets(Path(curation) / "readout_target.tsv")
    missing = sorted({c["readout"] for c in contrasts.values() if c["readout"]} - set(targets))
    if missing:
        raise SystemExit("readouts missing from curation/readout_target.tsv: " + "; ".join(missing))
    check_readout_targets(targets)
    check_element_genes(con)
    measured = set()
    for cid, c in contrasts.items():
        if f"gse:{c['gse']}" not in nodes:   # a series has several contrasts, one publication
            node(f"gse:{c['gse']}", "Series", label=c["gse"], model=c["model_text"],
                 agreement=c["agreement"])
            edges.append((f"gse:{c['gse']}", "published_in", f"pmid:{c['pmid']}", {}))
        node(f"contrast:{cid}", "Contrast", label=c["context"], modality=c["modality"],
             selection=c["selection_class"], orientation=c["orientation"],
             eligible=int(c["eligible"]), readout_curated=int(bool(c["readout"])))
        edges.append((f"contrast:{cid}", "part_of", f"gse:{c['gse']}", {}))
        c["abundance_pid"] = f"phenotype:abundance:{cid}"
        node(c["abundance_pid"], "Phenotype", label=abundance_label(c),
             phenotype_type="guide_abundance", description=c["orientation"])
        edges.append((f"contrast:{cid}", "has_phenotype", c["abundance_pid"], {}))
        c["readout_pid"] = None
        if c["readout"]:
            t = targets[c["readout"]]
            pid = "phenotype:readout:" + slug(t["canonical_readout"])
            node(pid, "Phenotype", label=t["canonical_readout"], phenotype_type="curated_readout",
                 readout_kind=t["kind"], pathway=t["pathway"] or None,
                 pathway_sign=t["pathway_sign"] or None, curated_labels=[])
            if c["readout"] not in nodes[pid]["curated_labels"]:
                nodes[pid]["curated_labels"].append(c["readout"])
            for sym in filter(None, t["measures"].split(";")):
                gid = gene(c["taxon"], sym.strip())
                if (pid, gid) not in measured:
                    measured.add((pid, gid))
                    edges.append((pid, "measures", gid, {"readout_kind": t["kind"]}))
            c["readout_pid"] = pid
            edges.append((f"contrast:{cid}", "has_readout", pid,
                          {"positive_means": c["positive_estimate_means"],
                           "curated_by": c["curated_by"]}))

    for n in nodes.values():
        if isinstance(n.get("curated_labels"), list):
            n["curated_labels"] = "; ".join(n["curated_labels"])

    # paper claims, scored by analyses.claim_audit
    named = defaultdict(set)   # contrast -> upper symbols the paper named
    compared = set()
    claims = []
    for r in csv.DictReader(open(Path(reports) / "claim_audit.tsv"), delimiter="\t"):
        if r["contrast_id"] not in contrasts:
            continue
        compared.add(r["contrast_id"])
        named[r["contrast_id"]].add(clean_symbol(r["gene"])[0].upper())
        claims.append(r)

    # findings: every element called at FDR < 0.10 in a primary contrast that maps to a gene
    sentences, gmt = [], defaultdict(set)
    unmapped = 0
    not_genes = Counter()   # reason -> called elements dropped because the "symbol" is not a gene
    finding_by_gene = {}   # (contrast, upper symbol) -> finding id
    rows = con.execute("""
        SELECT r.contrast_id, r.gene AS element, r.n_guides, r.estimate, r.p_value, r.fdr,
               r.rank_p, eg.symbol, eg.relation
        FROM result r JOIN contrast c USING (contrast_id)
        LEFT JOIN element_gene eg ON eg.gse = c.gse AND eg.element_id = r.gene
                                  AND eg.relation IN ('is', 'promoter_of')
        WHERE r.fdr < ? AND r.estimate IS NOT NULL ORDER BY r.contrast_id, r.p_value""", (HIT_FDR,))
    for r in rows:
        c = contrasts.get(r["contrast_id"])
        if c is None:
            continue
        if r["symbol"] is None:
            unmapped += 1
            continue
        cid, est = r["contrast_id"], r["estimate"]
        sym, reason = clean_symbol(r["symbol"])
        if reason:
            not_genes[reason] += 1
            continue
        fid = f"finding:{cid}|{r['element']}"
        if fid in nodes:   # not reached: check_element_genes allows one gene per element
            continue
        gid = gene(c["taxon"], sym)
        is_named = sym.upper() in named[cid]
        node(fid, "Finding", label=f"{sym} in {c['context']}", estimate=est, p_value=r["p_value"],
             fdr=r["fdr"], n_guides=r["n_guides"], rank=r["rank_p"],
             direction="enriched" if est > 0 else "depleted",
             named_by_paper=int(is_named) if cid in compared else "")
        edges.append((fid, "measured_in", f"contrast:{cid}", {}))
        edges.append((fid, "perturbs", gid, {"element_relation": r["relation"]}))
        finding_by_gene.setdefault((cid, sym.upper()), fid)
        effect, curated = effect_text(c, sym, est)
        edges.append((fid, "observes", c["abundance_pid"],
                      {"direction": "increased" if est > 0 else "decreased"}))
        if c["readout_pid"] and curated:
            edges.append((fid, "observes", c["readout_pid"], {"effect": effect}))
        paper = ("; named by the paper" if is_named else "; not named by the paper") \
            if cid in compared else ""
        sentences.append({
            "id": fid, "kind": "finding", "gene": sym, "taxon": c["taxon"], "contrast_id": cid,
            "readout_curated": int(curated),
            "sentence": (f"{MODALITY_WORD.get(c['modality'], c['modality'])} of {sym} → {effect}, "
                         f"in {c['context']} ({c['gse']} {c['name']}, PMID {c['pmid']}; BARCS "
                         f"estimate {est:+.2f}, FDR {r['fdr']:.2g}{paper}"
                         f"{'' if c['eligible'] else NOT_ELIGIBLE}).")})
        if c["eligible"]:
            gmt[(cid, "enriched" if est > 0 else "depleted")].add(sym)

    for r in claims:
        cid, sym, c = r["contrast_id"], r["gene"], contrasts[r["contrast_id"]]
        clid = f"claim:{r['compare_id']}|{cid}|{sym}"
        if clid in nodes:   # statement.id is a primary key
            continue
        csym, not_gene = clean_symbol(sym)
        est = float(r["estimate"]) if r["estimate"] else None
        fdr = float(r["fdr"]) if r["fdr"] else None
        node(clid, "PaperClaim", label=f"paper names {sym}", status=r["status"],
             estimate=est, fdr=fdr, compare_id=r["compare_id"])
        edges.append((clid, "made_in", f"contrast:{cid}", {}))
        # A claim names the element as the paper wrote it: a gene symbol, a promoter
        # element such as Xist_p1, or a region. Resolve it to its gene the way findings
        # are; an element that maps to no gene (a region, a peak near a gene) gets no Gene.
        mapped = con.execute(
            "SELECT eg.symbol FROM element_gene eg WHERE eg.gse = ? AND eg.element_id = ? "
            "AND eg.relation IN ('is', 'promoter_of')",
            (c["gse"], sym)).fetchone()
        is_element = con.execute("SELECT 1 FROM element WHERE gse = ? AND element_id = ?",
                                 (c["gse"], sym)).fetchone()
        if is_element and mapped is None:
            not_gene = not_gene or "no_gene"
        elif mapped is not None:
            csym, reason = clean_symbol(mapped[0])
            not_gene = not_gene or reason
        if not not_gene:   # a claim about a control, multi-target or region element has no Gene
            edges.append((clid, "about", gene(c["taxon"], csym), {}))
        # a promoter element's finding is keyed by the element, not by its gene
        fid = finding_by_gene.get((cid, csym.upper()))
        if fid is None and f"finding:{cid}|{sym}" in nodes:
            fid = f"finding:{cid}|{sym}"
        if r["status"] == "supported" and fid:
            edges.append((fid, "calls_claimed_gene", clid, {"direction_checked": 0}))
        stats = (f"estimate {_fmt(est, '+.2f')}, FDR {_fmt(fdr, '.2g')}"
                 if est is not None else "no result")
        sentences.append({
            "id": clid, "kind": "paper_claim", "gene": sym, "taxon": c["taxon"],
            "contrast_id": cid, "readout_curated": int(bool(c["readout"])),
            "sentence": (f"The paper (PMID {c['pmid']}) names {sym} as a hit in {c['context']} "
                         f"({c['gse']} {c['name']}); {CLAIM_STATUS.get(r['status'], r['status'])} "
                         f"({stats}).")})

    _write_graph(out, nodes, edges)
    with open(out / "sentences.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, ["id", "kind", "gene", "taxon", "contrast_id", "readout_curated",
                                "sentence"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(sentences)
    n_sets = _write_gmt(Path(reports) / "barcs_findings.gmt", gmt, contrasts)

    con.execute("DROP TABLE IF EXISTS statement")
    con.execute("""CREATE TABLE statement (id TEXT PRIMARY KEY, kind TEXT, gene TEXT, taxon INTEGER,
                   contrast_id TEXT, readout_curated INTEGER, sentence TEXT)""")
    con.executemany("INSERT INTO statement VALUES (?,?,?,?,?,?,?)",
                    [tuple(s[k] for k in ("id", "kind", "gene", "taxon", "contrast_id",
                                          "readout_curated", "sentence")) for s in sentences])
    con.execute("CREATE INDEX statement_gene ON statement (upper(gene))")
    con.commit()

    kinds = Counter(n["kind"] for n in nodes.values())
    rels = Counter(e[1] for e in edges)
    summary = {
        "nodes": dict(sorted(kinds.items())), "edges": dict(sorted(rels.items())),
        "sentences": dict(Counter(s["kind"] for s in sentences)),
        "finding_sentences_with_curated_readout": sum(
            1 for s in sentences if s["kind"] == "finding" and s["readout_curated"]),
        "called_elements_without_gene": unmapped,
        "called_elements_not_a_gene": dict(sorted(not_genes.items())),
        "gene_sets": n_sets, "gene_set_size": [GMT_MIN, GMT_MAX],
        "primary_contrasts": len(contrasts),
        "hit_fdr": HIT_FDR}
    json.dump(summary, open(Path(reports) / "statements_summary.json", "w"), indent=2)
    return summary


def _cell(v):
    return "" if v is None else re.sub(r"[\t\r\n]+", " ", str(v))


def _write_graph(out, nodes, edges):
    """Plain TSV, no quoting: values have tabs and newlines replaced by spaces."""
    keys = ["id", "kind", "label"]
    extra = sorted({k for n in nodes.values() for k in n} - set(keys))
    with open(out / "nodes.tsv", "w") as fh:
        fh.write("\t".join(keys + extra) + "\n")
        for n in nodes.values():
            fh.write("\t".join(_cell(n.get(k)) for k in keys + extra) + "\n")
    with open(out / "edges.tsv", "w") as fh:
        fh.write("source\trelation\ttarget\tproperties\n")
        for s, rel, t, props in edges:
            js = json.dumps(props, separators=(",", ":"), ensure_ascii=False) if props else ""
            fh.write("\t".join([s, rel, t, _cell(js)]) + "\n")


def _write_gmt(path, gmt, contrasts):
    n = 0
    with open(path, "w") as fh:
        for (cid, direction), genes in sorted(gmt.items()):
            if not GMT_MIN <= len(genes) <= GMT_MAX:
                continue
            c = contrasts[cid]
            m = ORIENT.search(c["orientation"] or "")
            where = (f"more abundant in {m[1]}" if direction == "enriched" else
                     f"less abundant in {m[1]}") if m else direction
            name = f"{c['context']} | {c['modality']} | guides {where} | {cid}"
            fh.write("\t".join([name, f"PMID {c['pmid']}"] + sorted(genes)) + "\n")
            n += 1
    return n


if __name__ == "__main__":
    print(json.dumps(build(*sys.argv[1:5]), indent=2))
