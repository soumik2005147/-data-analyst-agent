import os, yaml

_CFG = None

def _load_cfg():
    global _CFG
    if _CFG is not None: return _CFG
    path = os.path.join(os.path.dirname(__file__), "datasets.yml")
    with open(path, "r", encoding="utf-8") as f:
        _CFG = yaml.safe_load(f) or {}
    return _CFG

def route_dataset(task_text: str):
    cfg = _load_cfg()
    t = (task_text or "").lower()
    for src in cfg.get("sources", []):
        any_terms = [s.lower() for s in src.get("match", {}).get("any", [])]
        all_terms = [s.lower() for s in src.get("match", {}).get("all", [])]
        if any(any_term in t for any_term in any_terms) and all(all_term in t for all_term in all_terms):
            return {
                "id": src.get("id"),
                "connector": src.get("connector"),
                "sql_hint": src.get("sql_hint"),
                "date_columns": src.get("date_columns", {})
            }
    return None
