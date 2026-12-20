"""Per-paper authorship download for core-AI works → fractional counts and attribution signals per country-year.

Only aggregates are stored (raw/auth/{CC}_{YEAR}.json), never author names; resumable per country-year.
Per country C and year:
  full        papers with ≥1 author at an institution in C
  frac        fractional count: each paper = 1, split equally among authors with a known country,
              each author's share split equally among that author's countries
  first       papers whose first author lists an institution in C
  dependent   papers where every author linked to C also lists another country (C present only through
              multi-country authors, e.g. secondary affiliations)
  prolific    (GCC only) number of authors linked to C with ≥25 / ≥50 core-AI papers that year
Uses cursor paging, which needs the API key.
"""
import sys, collections, concurrent.futures as cf
from common import *

AUTH = RAW / "auth"
AUTH.mkdir(exist_ok=True)


def country_year(code, y):
    p = AUTH / f"{code}_{y}.json"
    if p.exists():
        return json.loads(p.read_text())
    full = first = dependent = 0
    frac = 0.0
    per_author = collections.Counter()
    cursor = "*"
    while cursor:
        d = oa("works", filter=f"authorships.institutions.country_code:{code},publication_year:{y},{TYPES},{CORE}",
               per_page=200, cursor=cursor, select="id,authorships")
        for w in d["results"]:
            au = w.get("authorships") or []
            cs = [sorted({i.get("country_code") for i in a.get("institutions") or [] if i.get("country_code")} | set(a.get("countries") or [])) for a in au]
            known = [c for c in cs if c]
            if not any(code in c for c in cs):
                continue
            full += 1
            if known:
                frac += sum(1 / len(c) for c in known if code in c) / len(known)
            if cs and code in cs[0]:
                first += 1
            if all(len(c) > 1 for c in cs if code in c):
                dependent += 1
            if code in GCC:
                for a, c in zip(au, cs):
                    if code in c and (a.get("author") or {}).get("id"):
                        per_author[a["author"]["id"]] += 1
        cursor = d["meta"].get("next_cursor")
    out = {"full": full, "frac": round(frac, 2), "first": first, "dependent": dependent}
    if code in GCC:
        out["prolific25"] = sum(1 for v in per_author.values() if v >= 25)
        out["prolific50"] = sum(1 for v in per_author.values() if v >= 50)
    p.write_text(json.dumps(out))
    print(code, y, out, flush=True)
    return out


if __name__ == "__main__":
    if not OA_KEY:
        raise SystemExit("cursor paging needs OPENALEX_API_KEY")
    codes = sys.argv[1:] or GCC + ["EG", "SG", "KR", "GB", "US", "CN"]   # small first; big ones last
    jobs = [(c, y) for c in codes for y in range(YEARS[0], YEARS[1] + 1)]
    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda j: country_year(*j), jobs))
    print("done")
