# Saudi AI Research Observatory | مرصد أبحاث الذكاء الاصطناعي في السعودية

A bilingual (Arabic/English) dashboard that tracks AI research in Saudi Arabia against the other GCC countries
(UAE, Qatar, Kuwait, Bahrain, Oman) and international benchmarks (US, China, UK, South Korea, Singapore, Egypt).

**Live site:** https://iwan-rg.github.io/saudi-ai-observatory/

## What it measures
- Growth: full and fractional counts, per million people, share of national research output
- Impact: citation distribution, share above the world median, top 10% / 1%, top AI conferences
- Topics: specialisation, alignment with global trends, top-20 Jaccard overlap (global competition vs local needs)
- Ecosystem: institutions, funders, partner countries, industry co-authorship
- Paper-mill screen (country level only): high-retraction venues, retractions, tortured phrases, affiliation dependence

## Sources
OpenAlex (CC0), Semantic Scholar, Crossref and arXiv. "Core AI" = OpenAlex primary topic in subfields 1702
(Artificial Intelligence) or 1707 (Computer Vision & Pattern Recognition); journal articles, conference papers and
book chapters. See the Method section of the site for every definition and caveat.

## Rebuilding the data
```bash
pip install -r requirements.txt
# optional but recommended: an OpenAlex API key in .env as OPENALEX_API_KEY=... (never commit it)
cd pipeline
python fetch_openalex.py && python fetch_arxiv.py && python fetch_topics.py
python fetch_impact.py && python fetch_integrity.py && python fetch_authorships.py
python enrich.py && python build_data.py      # writes site/data.json
```
Raw API caches go to `raw/` (not committed).

iWAN Research Group, King Saud University.
