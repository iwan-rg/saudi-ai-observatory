"""OpenAlex aggregates (group_by counts, cheap) per country + world, plus the GCC core-AI paper list for enrichment.

Keyless budget is $0.10/day: list/group calls cost $0.0001, search calls $0.001. Everything is cached in raw/.
"""
from common import *

Y = f"publication_year:{YEARS[0]}-{YEARS[1]}"
R = f"publication_year:{RECENT[0]}-{RECENT[1]}"


def grp(filt, by, per_page=200):
    d = oa("works", filter=filt, group_by=by, per_page=per_page)
    return [{"key": g["key"], "name": g["key_display_name"], "n": g["count"]} for g in d["group_by"]]


def entity(code, searches=True):
    cf = f"authorships.institutions.country_code:{code}," if code != "WORLD" else ""
    q = {
        "total": (f"{cf}{Y},{TYPES}", "publication_year"),
        "core": (f"{cf}{Y},{TYPES},{CORE}", "publication_year"),
        "applied": (f"{cf}{Y},{TYPES},{APPLIED}", "publication_year"),
        "core_top10": (f"{cf}{Y},{TYPES},{CORE},citation_normalized_percentile.is_in_top_10_percent:true", "publication_year"),
        "core_intl": (f"{cf}{Y},{TYPES},{CORE},countries_distinct_count:>1", "publication_year"),
        "core_company": (f"{cf}{Y},{TYPES},{CORE},institutions.type:company", "publication_year"),
        "core_retracted": (f"{cf}{Y},{TYPES},{CORE},is_retracted:true", "publication_year"),
        "core_arxiv": (f"{cf}{Y},{TYPES},{CORE},locations.source.id:{ARXIV_SOURCE}", "publication_year"),
        "core_topics": (f"{cf}{R},{TYPES},{CORE}", "primary_topic.id"),
        "applied_fields": (f"{cf}{R},{TYPES},{APPLIED}", "primary_topic.field.id"),
    }
    if code != "WORLD":
        q |= {
            "partners": (f"{cf}{R},{TYPES},{CORE}", "authorships.countries"),
            "institutions": (f"{cf}{R},{TYPES},{CORE}", "authorships.institutions.id"),
            "funders": (f"{cf}{R},{TYPES},{CORE}", "funders.id"),
        }
    out = {}
    for k, (f, by) in q.items():
        if not searches and ".search" in f:
            continue
        out[k] = cached(f"oa_{code}_{k}.json", lambda f=f, by=by: grp(f, by))
    return out


def institution_meta(ids):
    """Country + type for institution ids (50 per call); only ids not yet cached are fetched."""
    p = RAW / "oa_institution_meta.json"
    res = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    def fetch():
        ids_ = sorted(set(ids) - set(res))
        for i in range(0, len(ids_), 50):
            chunk = "|".join(x.rsplit("/", 1)[-1] for x in ids_[i:i + 50])
            d = oa("institutions", filter=f"openalex_id:{chunk}", per_page=50, select="id,display_name,country_code,type")
            for r in d["results"]:
                res[r["id"]] = {"name": r["display_name"], "cc": r["country_code"], "type": r["type"]}
        p.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return res
    return fetch()


def gcc_papers(code):
    """All core-AI works of one GCC country in the enrichment window (page paging; ≤10k per country-year)."""
    def fetch():
        rows = []
        sel = "id,doi,ids,publication_year,fwci,cited_by_count,primary_location,countries_distinct_count"
        for y in range(ENRICH[0], ENRICH[1] + 1):
            page = 1
            while True:
                d = oa("works", filter=f"authorships.institutions.country_code:{code},publication_year:{y},{TYPES},{CORE}",
                       per_page=200, page=page, select=sel)
                for w in d["results"]:
                    src = (w.get("primary_location") or {}).get("source") or {}
                    rows.append({"id": w["id"], "doi": (w.get("doi") or "").replace("https://doi.org/", "").lower(),
                                 "mag": (w.get("ids") or {}).get("mag"), "year": w["publication_year"],
                                 "fwci": w.get("fwci"), "cites": w.get("cited_by_count"),
                                 "source": src.get("display_name"), "intl": (w.get("countries_distinct_count") or 0) > 1})
                if len(d["results"]) < 200 or page * 200 >= 10000:
                    break
                page += 1
        return rows
    return cached(f"oa_papers_{code}.json", fetch)


if __name__ == "__main__":
    ents = list(COUNTRIES) + ["WORLD"]
    agg = {c: entity(c, searches=False) for c in ents}   # cheap calls first
    agg = {c: entity(c) for c in ents}                   # then keyword searches ($0.001 each)
    inst_ids = {g["key"] for c in GCC for g in agg[c]["institutions"][:200]}
    institution_meta(inst_ids)
    for c in GCC:
        print(c, len(gcc_papers(c)), "papers")
    print("done")
