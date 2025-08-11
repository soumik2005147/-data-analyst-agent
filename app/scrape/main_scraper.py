# app/scrape/main_scraper.py
import os, io, re, json, tempfile
from typing import List, Dict
import requests
import pandas as pd
from bs4 import BeautifulSoup
import chardet

# Use temp directory to avoid triggering uvicorn reload
TEMP_DIR = os.path.join(tempfile.gettempdir(), "data_analyst_cache")
DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data"))

# Create both directories
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# Use TEMP_DIR for dynamic files, DATA_DIR for permanent files
CACHE_DIR = TEMP_DIR

HEADERS = {"User-Agent": "Mozilla/5.0 (DataAnalystAgent)"}


# ------------------------- utils -------------------------
def _clean_col(c: str) -> str:
    c = re.sub(r"\[.*?\]", "", str(c))
    c = c.strip().lower().replace(" ", "_")
    return re.sub(r"[^a-z0-9_]+", "", c)

def _to_number(v):
    if v is None: return None
    if isinstance(v, (int, float)): return v
    s = str(v).strip().lower().replace(",", "").replace("$", "")
    if s in {"", "—", "-", "na", "n/a"}: return None
    mult = 1.0
    if any(k in s for k in ["billion", "bn"]) or s.endswith("b"):
        s = re.sub(r"(billion|bn|b)", "", s); mult = 1e9
    elif "million" in s or s.endswith("m"):
        s = re.sub(r"(million|m)", "", s); mult = 1e6
    s = re.sub(r"[^0-9.\-]", "", s)
    if not s or s in {"-", "."}: return None
    try: return float(s) * mult
    except: return None

def _standardize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [_clean_col(c) for c in df.columns]
    for name in ("title", "film", "distributor", "studio"):
        if name in df.columns:
            df[name] = df[name].astype(str).str.replace(r"\[.*?\]", "", regex=True).str.strip()
    for c in ("rank","peak","worldwide_gross","gross","lifetime_gross","year","release_year","opening","budget"):
        if c in df.columns:
            df[c] = df[c].map(_to_number)
    df = df.loc[:, df.notna().any(axis=0)]
    return df.reset_index(drop=True)

def _best_table(dfs: List[pd.DataFrame]) -> pd.DataFrame | None:
    prefs = [{"rank","title","worldwide_gross"},
             {"rank","title","gross"},
             {"rank","title","peak"},
             {"title","worldwide_gross"}]
    best, best_score = None, -1
    for d in dfs:
        cols = {_clean_col(c) for c in d.columns}
        score = sum(5 for want in prefs if want.issubset(cols)) + len(d)/1000.0
        if score > best_score:
            best, best_score = d, score
    if best is None and dfs:
        best = max(dfs, key=lambda x: len(x))
    return best

def _clean_page_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script","style","noscript","header","footer","nav","aside"]): t.decompose()
    main = soup.find("main") or soup
    text = "\n".join(x.get_text(" ", strip=True) for x in main.find_all(["h1","h2","h3","p","li"]))
    return re.sub(r"\s+", " ", text).strip()

def _chunk(text: str, max_chars: int = 3500, overlap: int = 150) -> List[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return [text] if text else []
    out, i, n = [], 0, len(text)
    while i < n:
        j = min(n, i + max_chars)
        out.append(text[i:j])
        if j == n: break
        i = max(0, j - overlap)
    return out


# ---------------------- main APIs ----------------------
def scrape_url_to_files(url: str) -> List[str]:
    """
    Single-page, tables-first scraper.
    Writes under /temp cache:
      - best_table.csv (if any)
      - best_table.manifest.json
      - page_text.txt (small cleaned text)
    Returns list of written file paths.
    """
    out: List[str] = []
    r = requests.get(url, headers=HEADERS, timeout=25); r.raise_for_status()
    html = r.text

    # small context text (not used for math)
    text = _clean_page_text(html)
    if text:
        p = os.path.join(CACHE_DIR, "page_text.txt")
        with open(p, "w", encoding="utf-8") as f: f.write(text)
        out.append(p)

    # tables → CSV
    dfs: List[pd.DataFrame] = []
    try:
        dfs = pd.read_html(io.StringIO(html))
    except Exception:
        pass

    if dfs:
        best = _standardize(_best_table(dfs))
        best_csv = os.path.join(CACHE_DIR, "best_table.csv")
        best.to_csv(best_csv, index=False)
        out.append(best_csv)
        manifest = {"url": url, "columns": list(best.columns), "n_rows": int(best.shape[0]), "n_cols": int(best.shape[1])}
        mpath = os.path.join(CACHE_DIR, "best_table.manifest.json")
        with open(mpath, "w", encoding="utf-8") as f: json.dump(manifest, f, ensure_ascii=False, indent=2)
        out.append(mpath)

    return out


def scrape_to_chunks(
    url: str,
    out_dir: str = CACHE_DIR,
    max_chars: int = 3500,
    overlap: int = 150,
) -> List[Dict]:
    """
    Universal, single-page text extractor (no assets/crawling).
    Returns a list of chunk dicts:
      { "source_url", "content_type", "text", "char_count" }
    If the page has HTML tables, also writes best_table.csv (like scrape_url_to_files).
    """
    results: List[Dict] = []

    # fetch
    r = requests.get(url, headers=HEADERS, timeout=25); r.raise_for_status()
    raw = r.content
    ctype = r.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() or "application/octet-stream"

    # try decode
    enc = chardet.detect(raw).get("encoding") or "utf-8"
    try:
        html = raw.decode(enc, errors="ignore")
    except Exception:
        html = raw.decode("utf-8", errors="ignore")

    # cleaned text
    text = _clean_page_text(html)
    chunks = _chunk(text, max_chars=max_chars, overlap=overlap)

    for c in chunks:
        results.append({
            "source_url": url,
            "content_type": ctype,
            "text": c,
            "char_count": len(c),
        })

    # also attempt tables and persist best CSV (so the assistant can do math easily)
    try:
        dfs = pd.read_html(io.StringIO(html))
        if dfs:
            best = _standardize(_best_table(dfs))
            best_csv = os.path.join(out_dir, "best_table.csv")
            best.to_csv(best_csv, index=False)
            # include a hint chunk so the LLM knows a table exists
            results.append({
                "source_url": url,
                "content_type": "text/csv",
                "text": f"[TABLE_SAVED]{best_csv} columns={list(best.columns)} rows={len(best)}",
                "char_count": 0,
            })
    except Exception:
        pass

    # Persist the chunks JSON (handy for Assistant uploads)
    jpath = os.path.join(out_dir, "scraped_chunks.json")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False)
    # Returning results is enough for your main; writing JSON is a convenience
    return results
