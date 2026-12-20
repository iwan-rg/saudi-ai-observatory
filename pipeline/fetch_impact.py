"""Impact and publication venues for every country (OpenAlex aggregates).

Impact: citation distribution of core-AI papers published 2020–2022 (≥3 years to collect citations), share above
the world median (field- and year-normalised percentile), top-1% share and never-cited share by year.
Venues: journal vs conference, open-access status, publishers, top outlets, and papers at 12 top AI conferences.
"""
from common import *

CW = "publication_year:2020-2022"
R = f"publication_year:{RECENT[0]}-{LAST_FULL}" if (LAST_FULL := YEARS[1] - 1) else ""
Y = f"publication_year:{YEARS[0]}-{YEARS[1]}"
TOP_VENUES = {"S4363606243": "NeurIPS", "S4306419644": "ICML", "S4306419637": "ICLR", "S4210191458": "AAAI",
              "S4306419999": "IJCAI", "S4210176548": "CVPR", "S4363607764": "ICCV", "S4393915740": "ACL",
              "S4363608991": "EMNLP", "S4363608774": "NAACL", "S4363608767": "KDD", "S7407088480": "WWW"}
BUCKETS = {"c0": "cited_by_count:0", "c1_4": "cited_by_count:1-4", "c5_19": "cited_by_count:5-19",
           "c20_99": "cited_by_count:20-99", "c100": "cited_by_count:>99"}


def grp(filt, by):
    d = oa("works", filter=filt, group_by=by, per_page=200)
    return [{"key": g["key"], "name": g["key_display_name"], "n": g["count"]} for g in d["group_by"]]


def count(filt):
    return oa("works", filter=filt)["meta"]["count"]


def entity(code):
    cf = f"authorships.institutions.country_code:{code}," if code != "WORLD" else ""
    base = f"{cf}{TYPES},{CORE}"
    tv = "|".join(TOP_VENUES)
    out = {}
    out["buckets"] = cached(f"imp_{code}_buckets.json",
                            lambda: {"all": count(f"{base},{CW}"), **{k: count(f"{base},{CW},{f}") for k, f in BUCKETS.items()}})
    q = {
        "above_median": (f"{base},{Y},citation_normalized_percentile.value:>0.5", "publication_year"),
        "top1": (f"{base},{Y},citation_normalized_percentile.is_in_top_1_percent:true", "publication_year"),
        "uncited": (f"{base},{Y},cited_by_count:0", "publication_year"),
        "types": (f"{base},{R}", "type"),
        "oa": (f"{base},{R}", "open_access.oa_status"),
        "topvenue_by_venue": (f"{base},{Y},primary_location.source.id:{tv}", "primary_location.source.id"),
        "topvenue_by_year": (f"{base},{Y},primary_location.source.id:{tv}", "publication_year"),
    }
    if code != "WORLD":
        q |= {"publishers": (f"{base},{R}", "primary_location.source.host_organization"),
              "sources": (f"{base},{R}", "primary_location.source.id")}
    for k, (f, by) in q.items():
        out[k] = cached(f"imp_{code}_{k}.json", lambda f=f, by=by: grp(f, by))
    return out


if __name__ == "__main__":
    for c in list(COUNTRIES) + ["WORLD"]:
        e = entity(c)
        b = e["buckets"]
        print(c, b["all"], "uncited %.1f%%" % (100 * b["c0"] / b["all"]), "top venues", sum(g["n"] for g in e["topvenue_by_venue"]))
    print("done")
