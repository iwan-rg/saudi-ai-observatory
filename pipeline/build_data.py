"""Turn raw/ caches into site/data.json (everything the page draws)."""
import re, datetime, collections
from common import *

SITE = ROOT / "site"
SITE.mkdir(exist_ok=True)
YRS = list(range(YEARS[0], YEARS[1] + 1))
LAST_FULL = YEARS[1] - 1   # 2025: last complete year

TOP_VENUES = {  # label: regex on S2 venue name / alternate names
    "NeurIPS": r"neural information processing systems|neurips|nips",
    "ICML": r"international conference on machine learning|^icml",
    "ICLR": r"international conference on learning representations|iclr",
    "AAAI": r"aaai conference on artificial intelligence|^aaai",
    "IJCAI": r"international joint conference on artificial intelligence|ijcai",
    "ACL": r"annual meeting of the association for computational linguistics|^acl$",
    "EMNLP": r"empirical methods in natural language processing|emnlp",
    "NAACL": r"north american chapter of the association for computational linguistics|naacl",
    "CVPR": r"computer vision and pattern recognition|cvpr",
    "ICCV": r"ieee international conference on computer vision|iccv",
    "ECCV": r"european conference on computer vision|eccv",
    "KDD": r"knowledge discovery and data mining|^kdd",
}


def load(name):
    p = RAW / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def series(rows):
    d = {int(r["key"]): r["n"] for r in rows or []}
    return [d.get(y, 0) for y in YRS]


def short(key):
    return key.rsplit("/", 1)[-1]


def venue_of(rec):
    names = [rec["vname"], rec["venue"], *rec["valt"]]
    for lab, rx in TOP_VENUES.items():
        if any(re.search(rx, n or "", re.I) for n in names):
            return lab
    return None


P0, P1 = (2019, 2021), (LAST_FULL - 2, LAST_FULL)   # baseline vs recent window for topic momentum
RISING_G, RISING_MIN = 1.4, 3000                       # rising topic: world share grew ≥40% and ≥3,000 recent papers


def topic_alignment(ents):
    """Topic-alignment measures from raw/top_{CC}_{YEAR}.json (core-AI topic counts)."""
    def year(c, y):
        return {k: v[1] for k, v in (load(f"top_{c}_{y}.json") or {}).items()}

    def agg(c, span):
        t = collections.Counter()
        for y in range(span[0], span[1] + 1):
            t.update(year(c, y))
        return t

    names = {}
    for y in YRS:
        names.update({k: v[0] for k, v in (load(f"top_WORLD_{y}.json") or {}).items()})
    w0, w1 = agg("WORLD", P0), agg("WORLD", P1)
    T0, T1 = sum(w0.values()), sum(w1.values())
    growth = {k: (w1[k] / T1) / (w0[k] / T0) for k in w1 if w0.get(k, 0) >= 200}
    rising = sorted([k for k, g in growth.items() if g >= RISING_G and w1[k] >= RISING_MIN], key=lambda k: -growth[k])
    w_mom = sum(w1[k] / T1 * g for k, g in growth.items())

    def cos(a, b):
        keys = set(a) | set(b)
        na, nb = sum(v * v for v in a.values()) ** .5, sum(v * v for v in b.values()) ** .5
        return sum(a.get(k, 0) * b.get(k, 0) for k in keys) / (na * nb) if na and nb else None

    out = {"p0": P0, "p1": P1, "rising_g": RISING_G, "world_rising_share": round(100 * sum(w1[k] for k in rising) / T1, 1),
           "rising": [{"id": k, "name": names[k], "g": round(growth[k], 2), "world_share": round(100 * w1[k] / T1, 2)} for k in rising],
           "countries": {}}
    for c in COUNTRIES:
        c1 = agg(c, P1)
        C1 = sum(c1.values()) or 1
        sim = [cos(year(c, y), year("WORLD", y)) for y in YRS]
        mom = sum(c1[k] / C1 * g for k, g in growth.items())
        quad = [{"id": k, "name": names[k], "g": round(growth[k], 2), "rca": round((c1[k] / C1) / (w1[k] / T1), 2), "n": c1[k]}
                for k in growth if w1[k] >= 1000 and c1.get(k, 0) >= 5]
        out["countries"][c] = {
            "sim": [round(v, 3) if v is not None else None for v in sim],
            "momentum": round(100 * mom / w_mom, 1),
            "rising_share": round(100 * sum(c1[k] for k in rising) / C1, 1),
            "rising_topics": {k: round(100 * c1[k] / C1, 2) for k in rising},
            "quad": quad,
        }
    return out


K = 20   # top-K topics for the set Jaccard index


def topic_overlap():
    """Jaccard overlap of each country's top-K topics with (a) the world ranking and (b) the average of the other
    countries (each country weighted equally), for core-AI and applied-AI topics; plus weighted Jaccard by year."""
    def shares(d):
        t = sum(d.values()) or 1
        return {k: v / t for k, v in d.items()}

    def topk(sh):
        return [k for k, _ in sorted(sh.items(), key=lambda x: -x[1])[:K]]

    def jac(a, b):
        a, b = set(a), set(b)
        return round(len(a & b) / len(a | b), 3) if a | b else None

    def wjac(a, b):
        keys = set(a) | set(b)
        mx = sum(max(a.get(k, 0), b.get(k, 0)) for k in keys)
        return round(sum(min(a.get(k, 0), b.get(k, 0)) for k in keys) / mx, 3) if mx else None

    def avg_of(others, vecs):
        out = collections.Counter()
        for o in others:
            for k, v in vecs[o].items():
                out[k] += v / len(others)
        return dict(out)

    def core(c, span):
        t = collections.Counter()
        for y in range(span[0], span[1] + 1):
            t.update({k: v[1] for k, v in (load(f"top_{c}_{y}.json") or {}).items()})
        return t

    names = {}
    for f in RAW.glob("top_WORLD_*.json"):
        names.update({k: v[0] for k, v in json.loads(f.read_text(encoding="utf-8")).items()})
    for f in RAW.glob("apptop_*.json"):
        names.update({k: v[0] for k, v in json.loads(f.read_text(encoding="utf-8")).items()})

    cs = list(COUNTRIES)
    levels = {
        "core": {c: shares(core(c, P1)) for c in cs + ["WORLD"]},
        "applied": {c: shares({k: v[1] for k, v in (load(f"apptop_{c}.json") or {}).items()}) for c in cs + ["WORLD"]},
    }
    out = {"k": K, "p1": P1, "countries": {c: {} for c in cs}}
    for lvl, vecs in levels.items():
        for c in cs:
            ref = {"world": vecs["WORLD"], "avg": avg_of([o for o in cs if o != c], vecs)}
            mine = topk(vecs[c])
            r = {}
            for rn, rv in ref.items():
                theirs = topk(rv)
                r[rn] = {"j": jac(mine, theirs), "wj": wjac(vecs[c], rv),
                         "shared": [names.get(k, k) for k in mine if k in theirs],
                         "local": [names.get(k, k) for k in mine if k not in theirs],
                         "missing": [names.get(k, k) for k in theirs if k not in mine]}
            out["countries"][c][lvl] = r
    # weighted Jaccard by year (core AI) against the world and the other-country average
    yearly = {y: {c: shares({k: v[1] for k, v in (load(f"top_{c}_{y}.json") or {}).items()}) for c in cs + ["WORLD"]} for y in YRS}
    for c in cs:
        out["countries"][c]["wj_world_year"] = [wjac(yearly[y][c], yearly[y]["WORLD"]) for y in YRS]
        out["countries"][c]["wj_avg_year"] = [wjac(yearly[y][c], avg_of([o for o in cs if o != c], yearly[y])) for y in YRS]
    return out


def build():
    world = {k: load(f"oa_WORLD_{k}.json") for k in
             ["total", "core", "applied", "core_top10", "core_intl", "core_company", "core_retracted", "core_arxiv", "core_topics", "applied_fields"]}
    world_core_recent = sum(r["n"] for r in world["core_topics"])  # top-200 topics only; used as RCA base
    world_topic = {short(r["key"]): r["n"] for r in world["core_topics"]}
    inst_meta = load("oa_institution_meta.json") or {}

    def ent(code):
        g = lambda k: load(f"oa_{code}_{k}.json")
        e = {k: series(g(k)) for k in ["total", "core", "applied", "core_top10", "core_intl", "core_company", "core_retracted", "core_arxiv"]}
        topics = g("core_topics") or []
        base = sum(r["n"] for r in topics) or 1
        e["topics"] = [{"id": short(r["key"]), "name": r["name"], "n": r["n"],
                        "rca": round((r["n"] / base) / (world_topic[short(r["key"])] / world_core_recent), 2) if short(r["key"]) in world_topic else None}
                       for r in topics[:40]]
        e["fields"] = [{"name": r["name"], "n": r["n"]} for r in (g("applied_fields") or [])]
        if code != "WORLD":
            core_recent = sum(e["core"][YRS.index(RECENT[0]):])
            e["partners"] = [{"cc": short(r["key"]), "name": r["name"], "n": r["n"], "pct": round(100 * r["n"] / core_recent, 1)}
                             for r in g("partners") if short(r["key"]) != code][:15]
            e["funders"] = [{"name": r["name"], "n": r["n"]} for r in g("funders")][:15]
            insts = []
            for r in g("institutions"):
                m = inst_meta.get(r["key"])
                if m and m["cc"] == code:
                    insts.append({"name": r["name"], "type": m["type"], "n": r["n"]})
            if code in GCC:
                e["institutions"] = insts[:15]
            e["core_recent"] = core_recent
        return e

    ents = {c: ent(c) for c in COUNTRIES}
    ents["WORLD"] = ent("WORLD")

    # Fractional counting + attribution (fetch_authorships.py); null where a country-year is not downloaded yet
    for c in COUNTRIES:
        rows = [load(f"auth/{c}_{y}.json") for y in YRS]
        for k in ["full", "frac", "first", "dependent", "prolific25", "prolific50"]:
            if c not in GCC and k.startswith("prolific"):
                continue
            ents[c]["a_" + k] = [r.get(k) if r else None for r in rows]

    # Paper-mill screen (fetch_integrity.py)
    fv = load("int_flagged_venues.json") or {"venues": [], "world_rate": None}
    vinfo = {v["id"]: v for v in fv["venues"]}
    for c in list(COUNTRIES) + ["WORLD"]:
        e = ents[c]
        e["flagged"] = series(load(f"int_{c}_flagged_by_year.json"))
        e["tortured"] = series(load(f"int_{c}_tortured_by_year.json"))
        e["flagged_venues"] = [{"name": g["name"], "n": g["n"], "rate": vinfo.get(short(g["key"]), {}).get("rate")}
                               for g in (load(f"int_{c}_flagged_by_venue.json") or [])][:12]
    # Impact + venues (fetch_impact.py)
    TV = {"S4363606243": "NeurIPS", "S4306419644": "ICML", "S4306419637": "ICLR", "S4210191458": "AAAI",
          "S4306419999": "IJCAI", "S4210176548": "CVPR", "S4363607764": "ICCV", "S4393915740": "ACL",
          "S4363608991": "EMNLP", "S4363608774": "NAACL", "S4363608767": "KDD", "S7407088480": "WWW"}
    for c in list(COUNTRIES) + ["WORLD"]:
        e, g = ents[c], (lambda k: load(f"imp_{c}_{k}.json"))
        e["buckets"] = g("buckets")
        e["above_median"], e["top1"], e["uncited"] = series(g("above_median")), series(g("top1")), series(g("uncited"))
        e["topvenue"] = series(g("topvenue_by_year"))
        e["topvenues"] = [{"name": TV.get(short(r["key"]), r["name"]), "n": r["n"]} for r in g("topvenue_by_venue") or []]
        e["types"] = {short(r["key"]): r["n"] for r in g("types") or []}
        e["oa"] = {short(r["key"]): r["n"] for r in g("oa") or []}
        if c != "WORLD":
            e["publishers"] = [{"name": r["name"], "n": r["n"]} for r in g("publishers") or [] if r["key"] and r["key"] != "unknown"][:10]
            e["sources"] = [{"name": r["name"], "n": r["n"]} for r in g("sources") or [] if r["key"] and r["key"] != "unknown"][:12]

    alignment = topic_alignment(ents)
    alignment["overlap"] = topic_overlap()
    integrity = {"world_rate": fv["world_rate"], "n_venues": len(fv["venues"]),
                 "venues": fv["venues"][:25]}

    # Enrichment (GCC only): Semantic Scholar venues/citations, Crossref funders
    enrich = {}
    for c in GCC:
        papers = load(f"oa_papers_{c}.json") or []
        s2 = load(f"s2_{c}.json") or {}
        cr = load(f"crossref_{c}.json") or {}
        venues = collections.Counter()
        vyear = collections.Counter()
        cites, infl, fw = [], [], []
        cr_funders = collections.Counter()
        with_doi = with_funder = 0
        for p in papers:
            if p.get("fwci") is not None:
                fw.append(p["fwci"])
            rec = s2.get(p["id"])
            if rec:
                v = venue_of(rec)
                if v:
                    venues[v] += 1
                    vyear[p["year"]] += 1
                if rec["cites"] is not None:
                    cites.append(rec["cites"]); infl.append(rec["infl"] or 0)
            if p["doi"] and not p["doi"].startswith("10.48550/"):
                with_doi += 1
                x = cr.get(p["doi"])
                if x and x["funders"]:
                    with_funder += 1
                    for f in x["funders"]:
                        cr_funders[f] += 1
        n = len(papers)
        enrich[c] = {
            "papers": n, "s2_matched": len(s2), "crossref_matched": len(cr), "with_doi": with_doi,
            "top_venue_total": sum(venues.values()), "top_venues": venues.most_common(),
            "top_venue_by_year": [vyear.get(y, 0) for y in range(ENRICH[0], ENRICH[1] + 1)],
            "mean_fwci": round(sum(fw) / len(fw), 2) if fw else None,
            "median_s2_cites": sorted(cites)[len(cites) // 2] if cites else None,
            "infl_share": round(100 * sum(1 for i in infl if i > 0) / len(infl), 1) if infl else None,
            "crossref_funder_share": round(100 * with_funder / with_doi, 1) if with_doi else None,
            "crossref_funders": cr_funders.most_common(12),
        }

    arxiv = load("arxiv_counts.json") or {}
    data = {
        "generated": datetime.date.today().isoformat(), "years": YRS, "last_full": LAST_FULL,
        "recent": RECENT, "enrich_years": ENRICH,
        "countries": {c: {"en": v[0], "ar": v[1], "group": v[2], "pop": v[3]} for c, v in COUNTRIES.items()},
        "entities": ents, "enrich": enrich, "integrity": integrity, "alignment": alignment,
        "arxiv": {cat: [arxiv[cat].get(str(y), arxiv[cat].get(y, 0)) for y in YRS] for cat in arxiv},
    }
    (SITE / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("wrote", SITE / "data.json", round((SITE / "data.json").stat().st_size / 1024), "KB")


if __name__ == "__main__":
    build()
