"""arXiv: global yearly submission volume in the main AI categories (arXiv API, totalResults only).

arXiv metadata has no affiliations, so per-country arXiv activity comes from OpenAlex (core_arxiv in fetch_openalex.py).
A paper cross-listed in several categories counts once in each category.
"""
import re, time
from common import *

CATS = ["cs.AI", "cs.LG", "cs.CL", "cs.CV"]


def count(cat, y):
    q = f"cat:{cat} AND submittedDate:[{y}01010000 TO {y}12312359]"
    r = http("GET", "http://export.arxiv.org/api/query", params={"search_query": q, "max_results": 1})
    time.sleep(3.5)  # arXiv asks for ≥3 s between calls
    return int(re.search(r"totalResults[^>]*>(\d+)", r.text).group(1))


if __name__ == "__main__":
    data = cached("arxiv_counts.json",
                  lambda: {c: {y: count(c, y) for y in range(YEARS[0], YEARS[1] + 1)} for c in CATS})
    print(data)
