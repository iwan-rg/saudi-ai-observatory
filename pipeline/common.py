"""Shared helpers: HTTP with retry, JSON cache, country list, AI definitions."""
import json, os, time, pathlib, requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
RAW.mkdir(exist_ok=True)
UA = {"User-Agent": "saudi-ai-observatory/0.1 (research script)"}
OA = "https://api.openalex.org"
# API key from the OPENALEX_API_KEY env var or the untracked .env file; keyless if neither is set.
_env = ROOT / ".env"
OA_KEY = os.environ.get("OPENALEX_API_KEY") or next(
    (l.split("=", 1)[1].strip() for l in (_env.read_text().splitlines() if _env.exists() else []) if l.startswith("OPENALEX_API_KEY=")), None)

YEARS = (2015, 2026)          # 2026 is provisional (indexing lag)
RECENT = (2022, 2026)         # window for topic / partner / institution profiles
ENRICH = (2020, 2026)         # window for Semantic Scholar + Crossref enrichment (GCC only)

COUNTRIES = {  # code: (English, Arabic, group, population millions ~2024, World Bank, approximate)
    "SA": ("Saudi Arabia", "السعودية", "gcc", 35.3),
    "AE": ("UAE", "الإمارات", "gcc", 10.9),
    "QA": ("Qatar", "قطر", "gcc", 2.9),
    "KW": ("Kuwait", "الكويت", "gcc", 4.9),
    "BH": ("Bahrain", "البحرين", "gcc", 1.6),
    "OM": ("Oman", "عُمان", "gcc", 5.3),
    "US": ("United States", "الولايات المتحدة", "intl", 340.1),
    "CN": ("China", "الصين", "intl", 1409.0),
    "GB": ("United Kingdom", "المملكة المتحدة", "intl", 69.2),
    "KR": ("South Korea", "كوريا الجنوبية", "intl", 51.7),
    "SG": ("Singapore", "سنغافورة", "intl", 6.0),
    "EG": ("Egypt", "مصر", "intl", 116.5),
}
GCC = [c for c, v in COUNTRIES.items() if v[2] == "gcc"]

# Core AI: primary topic in OpenAlex subfields Artificial Intelligence (1702) or Computer Vision & Pattern Recognition (1707)
CORE = "primary_topic.subfield.id:1702|1707"
NOT_CORE = "primary_topic.subfield.id:!1702,primary_topic.subfield.id:!1707"
# Peer-reviewed-type outputs; preprints are tracked separately (arXiv). Zenodo uploads excluded (2026 surge of self-deposits).
TYPES = "type:article|conference-paper|book-chapter,primary_location.source.id:!S4306400562"
AI_TERMS = ('"machine learning" OR "deep learning" OR "artificial intelligence" OR "neural network" OR '
            '"neural networks" OR "large language model" OR "large language models" OR "reinforcement learning" OR '
            '"computer vision" OR "natural language processing" OR "transformer model" OR "generative AI"')
APPLIED = f"title_abstract_keywords.search:{AI_TERMS},{NOT_CORE}"
ARXIV_SOURCE = "S4306400194"


def http(method, url, tries=8, wait=4, **kw):
    kw.setdefault("headers", UA)
    kw.setdefault("timeout", 120)
    last = None
    for i in range(tries):
        try:
            r = requests.request(method, url, **kw)
        except requests.RequestException as e:
            last = e
            time.sleep(wait * (i + 1))
            continue
        if r.status_code == 200:
            return r
        last = r
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(wait * (i + 1))
            continue
        break
    raise RuntimeError(f"{url} failed: {getattr(last, 'status_code', last)} {getattr(last, 'text', '')[:300]}")


BUDGET_FLOOR = 0.002
_keyless = [False]


def oa(path, **params):
    if OA_KEY and not _keyless[0]:
        try:
            r = http("GET", f"{OA}/{path}", params={**params, "api_key": OA_KEY})
        except RuntimeError as e:   # key not yet activated → fall back to the shared keyless budget
            if "401" not in str(e) and "403" not in str(e):
                raise
            print("OpenAlex key not active yet; using keyless budget", flush=True)
            _keyless[0] = True
            r = http("GET", f"{OA}/{path}", params=params)
    else:
        r = http("GET", f"{OA}/{path}", params=params)
    left = r.headers.get("X-RateLimit-Remaining-USD")
    if left is not None and float(left) < BUDGET_FLOOR:
        raise SystemExit(f"OpenAlex daily budget nearly spent ({left} USD left); rerun after reset — cached results are kept.")
    return r.json()


def cached(name, fn):
    p = RAW / name
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    data = fn()
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data
