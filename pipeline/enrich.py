"""Enrich the GCC core-AI paper lists (from OpenAlex) with Semantic Scholar and Crossref.

Semantic Scholar: venue (to count top AI venues), citation and influential-citation counts.
Crossref: publisher-deposited funder records and Crossref citation counts (DOIs only).
"""
import time, sys
from common import *

S2_FIELDS = "venue,publicationVenue,citationCount,influentialCitationCount"


def s2_id(p):
    d = p["doi"]
    if d.startswith("10.48550/arxiv."):
        return "ARXIV:" + d.split("arxiv.", 1)[1]
    if d:
        return "DOI:" + d
    if p.get("mag"):
        return "MAG:" + str(p["mag"])
    return None


def s2(code, papers):
    """Batches of 100, progress saved after every batch (raw/s2_{code}.partial.json), so restarts resume."""
    done_p, part_p = RAW / f"s2_{code}.json", RAW / f"s2_{code}.partial.json"
    if done_p.exists():
        return json.loads(done_p.read_text(encoding="utf-8"))
    state = json.loads(part_p.read_text(encoding="utf-8")) if part_p.exists() else {"next": 0, "out": {}}
    out = state["out"]
    todo = [(p["id"], s2_id(p)) for p in papers if s2_id(p)]
    for i in range(state["next"], len(todo), 100):
        chunk = todo[i:i + 100]
        r = http("POST", "https://api.semanticscholar.org/graph/v1/paper/batch", tries=40, wait=3,
                 params={"fields": S2_FIELDS}, json={"ids": [x[1] for x in chunk]})
        for (oid, _), rec in zip(chunk, r.json()):
            if rec:
                pv = rec.get("publicationVenue") or {}
                out[oid] = {"venue": rec.get("venue") or "", "vname": pv.get("name") or "",
                            "valt": pv.get("alternate_names") or [], "vtype": pv.get("type"),
                            "cites": rec.get("citationCount"), "infl": rec.get("influentialCitationCount")}
        part_p.write_text(json.dumps({"next": i + 100, "out": out}, ensure_ascii=False), encoding="utf-8")
        if (i // 100) % 10 == 0:
            print(code, "s2", i + len(chunk), "/", len(todo), flush=True)
        time.sleep(1.2)
    done_p.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    part_p.unlink(missing_ok=True)
    return out


def crossref(code, papers):
    def fetch():
        out = {}
        dois = sorted({p["doi"] for p in papers if p["doi"] and not p["doi"].startswith("10.48550/")})
        for i in range(0, len(dois), 40):
            chunk = dois[i:i + 40]
            r = http("GET", "https://api.crossref.org/works", params={
                "filter": ",".join("doi:" + d for d in chunk), "rows": 100,
                "select": "DOI,funder,is-referenced-by-count,publisher"})
            for it in r.json()["message"]["items"]:
                out[it["DOI"].lower()] = {"funders": sorted({f.get("name", "") for f in it.get("funder", []) if f.get("name")}),
                                          "cites": it.get("is-referenced-by-count"), "publisher": it.get("publisher")}
            if i % 2000 == 0:
                print(code, "crossref", i, "/", len(dois), flush=True)
            time.sleep(0.3)
        return out
    return cached(f"crossref_{code}.json", fetch)


if __name__ == "__main__":
    which = sys.argv[1:] or ["s2", "crossref"]
    for c in GCC:
        papers = json.loads((RAW / f"oa_papers_{c}.json").read_text(encoding="utf-8"))
        if "s2" in which:
            print(c, "s2 matched", len(s2(c, papers)))
        if "crossref" in which:
            print(c, "crossref matched", len(crossref(c, papers)))
