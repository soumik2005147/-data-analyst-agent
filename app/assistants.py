import os
from openai import OpenAI

ASSISTANT_NAME = os.getenv("ASSISTANT_NAME", "DataAnalystAgent-v2")
ASSISTANT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1")

ASSISTANT_SYSTEM = (
    "You are an elite Python data analyst. You may use Code Interpreter for pandas/numpy/plots, "
    "and two function tools: fetch_url(url) and duckdb_sql(sql). DuckDB has HTTPFS+Parquet enabled.\n"
    "CONTRACT:\n"
    "• Final reply MUST be ONE raw JSON value (array or object). No prose, no fences.\n"
    "• JSON-safe: convert datetimes/Decimals/NaN/NumPy/pandas to strings or scalars before returning.\n"
    "• Plots: return base64 (PNG/WEBP) under 100,000 bytes. If too large, reduce figure/DPI or sample points.\n"
    "• Efficiency: for remote tabular data (S3/GCS/HTTP parquet/csv), push WHERE/GROUP BY/Aggregates into SQL and only fetch small results.\n"
    "• Dates: parse robustly (e.g., dd-mm-YYYY), drop nulls before math. If a step fails, adjust and retry.\n"
)

TOOL_DEFS = [
    {"type": "code_interpreter"},
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": "HTTP GET a URL and return text content (HTML/CSV/JSON)",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "timeout": {"type": "integer", "minimum": 1, "maximum": 30, "default": 20}
                },
                "required": ["url"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "duckdb_sql",
            "description": "Execute DuckDB SQL (HTTPFS/parquet enabled) and return rows as JSON",
            "parameters": {
                "type": "object",
                "properties": { "sql": {"type": "string"} },
                "required": ["sql"]
            }
        }
    }
]

def ensure_assistant() -> str:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    assistants = client.beta.assistants.list(order="desc", limit=50)
    for a in assistants.data:
        if getattr(a, "name", "") == ASSISTANT_NAME:
            return a.id
    created = client.beta.assistants.create(
        name=ASSISTANT_NAME,
        model=ASSISTANT_MODEL,
        instructions=ASSISTANT_SYSTEM,
        tools=TOOL_DEFS,
    )
    return created.id
