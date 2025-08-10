import datetime as _dt
import duckdb
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (DataAnalystAgent)"}

def tool_fetch_url(url: str, timeout: int = 20) -> str:
    """Return response text from a URL (HTML/CSV/JSON); assistant will parse."""
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.text

def _norm(v):
    """Normalize values so they're JSON-safe (dates -> ISO strings)."""
    if isinstance(v, (_dt.date, _dt.datetime, _dt.time)):
        return v.isoformat()
    return v

def tool_duckdb_sql(sql: str):
    """
    Execute DuckDB SQL with HTTPFS/Parquet enabled.
    Returns list[dict] with JSON-safe values.
    """
    con = duckdb.connect(database=":memory:")
    con.execute("INSTALL httpfs; LOAD httpfs; INSTALL parquet; LOAD parquet;")
    res = con.execute(sql)
    rows = res.fetchall()
    cols = [d[0] for d in res.description]
    return [{cols[i]: _norm(val) for i, val in enumerate(row)} for row in rows]
