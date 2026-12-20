"""Core-AI topic counts per country (and world) per year, for topic-alignment measures. Core AI spans ~96 OpenAlex
topics, so one group_by call per country-year captures all of them (≈156 calls)."""
from common import *


def topics(code, y):
    cf = f"authorships.institutions.country_code:{code}," if code != "WORLD" else ""
    def fetch():
        d = oa("works", filter=f"{cf}publication_year:{y},{TYPES},{CORE}", group_by="primary_topic.id", per_page=200)
        return {g["key"].rsplit("/", 1)[-1]: [g["key_display_name"], g["count"]] for g in d["group_by"]}
    return cached(f"top_{code}_{y}.json", fetch)


if __name__ == "__main__":
    for c in ["WORLD"] + list(COUNTRIES):
        for y in range(YEARS[0], YEARS[1] + 1):
            topics(c, y)
    print("done")


def applied_topics(code):
    """Applied-AI papers (AI methods outside the core subfields) by primary topic, 2022–2025, top 200 topics."""
    cf = f"authorships.institutions.country_code:{code}," if code != "WORLD" else ""
    def fetch():
        d = oa("works", filter=f"{cf}publication_year:{RECENT[0]}-{YEARS[1] - 1},{TYPES},{APPLIED}",
               group_by="primary_topic.id", per_page=200)
        return {g["key"].rsplit("/", 1)[-1]: [g["key_display_name"], g["count"]] for g in d["group_by"]}
    return cached(f"apptop_{code}.json", fetch)


if __name__ == "__main__":
    for c in ["WORLD"] + list(COUNTRIES):
        applied_topics(c)
    print("applied done")
