"""Paper-mill screen: country-level risk signals from OpenAlex aggregates. No individuals are named.

1. High-retraction venues: outlets whose core-AI output 2015–2026 has ≥10 retractions and a retraction rate ≥1%
   (the world core-AI rate is about 0.2%). Note: OpenAlex types retracted works "retraction" in unfiltered
   queries, so type-filtered totals exclude them; totals here add the retracted count back. Per country: core-AI papers published in those venues, by year.
2. Tortured phrases: titles/abstracts containing known garbled paraphrases of standard terms
   (Cabanac, Labbé & Magazinov 2021), any field, per country and year. Abstract-level only → a lower bound.
Retractions themselves come from fetch_openalex.py (core_retracted).
"""
from common import *

Y = f"publication_year:{YEARS[0]}-{YEARS[1]}"
TORTURED = ['"counterfeit consciousness"', '"profound learning"', '"profound neural organization"', '"irregular woodland"',
            '"arbitrary woodland"', '"colossal information"', '"bosom disease"', '"bosom malignant growth"',
            '"flag to commotion"', '"gullible Bayes"', '"repetitive neural organization"', '"convolutional neural organization"',
            '"fake neural organization"', '"man-made consciousness"', '"irregular backwoods"', '"choice tree calculation"']
MIN_RETRACTED, MIN_RATE = 10, 0.01


def grp(filt, by):
    d = oa("works", filter=filt, group_by=by, per_page=200)
    return [{"key": g["key"], "name": g["key_display_name"], "n": g["count"]} for g in d["group_by"]]


def flagged_venues():
    def fetch():
        ret = grp(f"{Y},{TYPES},{CORE},is_retracted:true", "primary_location.source.id")
        ret = [r for r in ret if r["n"] >= MIN_RETRACTED and r["key"]]
        tot = {}
        ids = [r["key"].rsplit("/", 1)[-1] for r in ret]
        for i in range(0, len(ids), 50):
            for g in grp(f"{Y},{TYPES},{CORE},primary_location.source.id:{'|'.join(ids[i:i + 50])}", "primary_location.source.id"):
                tot[g["key"]] = g["n"]
        out = []
        for r in ret:
            # retracted works carry type "retraction" in unfiltered queries, so TYPES drops them from totals: add back
            t = tot.get(r["key"], 0) + r["n"]
            if r["n"] / t >= MIN_RATE:
                out.append({"id": r["key"].rsplit("/", 1)[-1], "name": r["name"], "retracted": r["n"], "total": t,
                            "rate": round(100 * r["n"] / t, 2)})
        world = oa("works", filter=f"{Y},{TYPES},{CORE}")["meta"]["count"]
        world_ret = oa("works", filter=f"{Y},{TYPES},{CORE},is_retracted:true")["meta"]["count"]
        return {"venues": sorted(out, key=lambda v: -v["rate"]), "world_rate": round(100 * world_ret / (world + world_ret), 3)}
    return cached("int_flagged_venues.json", fetch)


def country(code, venue_ids):
    cf = f"authorships.institutions.country_code:{code}," if code != "WORLD" else ""
    vf = "|".join(venue_ids)
    q = {
        "flagged_by_year": (f"{cf}{Y},{TYPES},{CORE},primary_location.source.id:{vf}", "publication_year"),
        "flagged_by_venue": (f"{cf}{Y},{TYPES},{CORE},primary_location.source.id:{vf}", "primary_location.source.id"),
        "tortured_by_year": (f"{cf}{Y},title_abstract_keywords.search.exact:{' OR '.join(TORTURED)}", "publication_year"),
    }
    return {k: cached(f"int_{code}_{k}.json", lambda f=f, by=by: grp(f, by)) for k, (f, by) in q.items()}


if __name__ == "__main__":
    fv = flagged_venues()
    ids = [v["id"] for v in fv["venues"]][:100]   # OR filter limit
    print(len(fv["venues"]), "flagged venues; world core-AI retraction rate", fv["world_rate"], "%")
    for c in list(COUNTRIES) + ["WORLD"]:
        country(c, ids)
    print("done")
