import os
import re
import time
import json
from typing import List

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from openai import OpenAI

from .assistants import ensure_assistant
from .tools import tool_fetch_url, tool_duckdb_sql
from .scrape.main_scraper import scrape_url_to_files
from .datarouter import route_dataset

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
ASSISTANT_ID = ensure_assistant()

SLA_SECONDS = int(os.getenv("SLA_SECONDS", "170"))
POLL_EVERY = 0.7
URL_RE = re.compile(r"https?://\S+")

RUN_POLICY = """
USE-TOOLS POLICY (server-injected):
- For remote tabular data (S3/GCS/HTTP parquet/csv), use duckdb_sql and push WHERE/GROUP BY/Aggregates into SQL.
- Keep tool results small (counts, per-year summaries). Don’t materialize big frames in Python.
- Parse dates robustly (e.g., dd-mm-YYYY). Compute requested deltas in SQL when possible.
- Plots must be base64 URIs <100kB; downsample points or lower DPI if needed.
- Final message MUST be a single JSON value and JSON-safe (no datetimes/NaN objects).
""".strip()

app = FastAPI(title="Data Analyst Agent (router + policy)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def _safe_dump(obj) -> str:
    return json.dumps(obj, default=str)

@app.get("/health")
def health(): return {"ok": True}

@app.post("/echo")
async def echo(questions: str | UploadFile = Body(...)):
    if isinstance(questions, UploadFile):
        txt = (await questions.read()).decode("utf-8", "ignore")
    else:
        txt = questions
    return {"len": len(txt), "first200": txt[:200]}

@app.post("/scrape")
async def scrape_endpoint(payload: dict = Body(...)):
    url = payload.get("url")
    if not url: raise HTTPException(400, "url required")
    paths = scrape_url_to_files(url)
    return {"url": url, "paths": paths}

@app.post("/")
async def analyze(questions: UploadFile = File(..., description="questions.txt"),
                  files: List[UploadFile] = File(default=[])):
    t0 = time.time()
    try:
        task = (await questions.read()).decode("utf-8", "ignore").strip()
        if not task: raise HTTPException(400, "questions.txt is empty")

        # (A) scrape any page links in the question (fast, tables-first)
        scraped_paths: List[str] = []
        for url in URL_RE.findall(task):
            try: scraped_paths.extend(scrape_url_to_files(url))
            except Exception as e: print("[scrape]", url, "->", e)

        # (B) dataset router → inject a neutral hint (NOT prompt stuffing)
        ds_hint = ""
        ds = route_dataset(task)
        if ds and ds.get("connector") == "duckdb" and ds.get("sql_hint"):
            ds_hint = (
                "\nDATA ACCESS HINT (server): Use duckdb_sql on this relation instead of scraping websites:\n"
                f"  {ds['sql_hint']}\n"
                "Do WHERE/GROUP BY/Aggregate in SQL and only fetch small results.\n"
            )
            dc = ds.get("date_columns", {})
            fmt = dc.get("registration_format")
            reg = dc.get("registration")
            dec = dc.get("decision")
            if reg and dec and fmt:
                ds_hint += (
                    f"Registration column: '{reg}' (format {fmt}); decision column: '{dec}'. "
                    "Compute delay_days = decision_date - registration in SQL using strptime+date_diff if needed.\n"
                )

        # (C) create thread & upload files
        thread = client.beta.threads.create()
        user_file_ids: List[str] = []
        for f in files or []:
            if f.filename == questions.filename: continue
            data = await f.read()
            up = client.files.create(file=(f.filename, data), purpose="assistants")
            user_file_ids.append(up.id)

        scraped_file_ids: List[str] = []
        for p in scraped_paths:
            try:
                with open(p, "rb") as fh:
                    up = client.files.create(file=(os.path.basename(p), fh.read()), purpose="assistants")
                scraped_file_ids.append(up.id)
            except Exception as e:
                print("[upload scraped]", p, "->", e)

        all_file_ids = user_file_ids + scraped_file_ids

        # (D) compose the user message (policy + optional dataset hint + task)
        user_msg = (
            RUN_POLICY
            + (("\n" + ds_hint) if ds_hint else "")
            + "\n\nTASK:\n" + task + "\n\n"
            "Use uploaded files (CSV/JSON/TXT) if present. Prefer best_table.csv when available. "
            "Return ONLY a single raw JSON value (array or object). If plotting, embed a base64 data URI under 100kB."
        )

        client.beta.threads.messages.create(
            thread_id=thread.id,
            role="user",
            content=user_msg,
            attachments=[{"file_id": fid, "tools": [{"type": "code_interpreter"}]} for fid in all_file_ids],
        )

        run = client.beta.threads.runs.create(thread_id=thread.id, assistant_id=ASSISTANT_ID, tool_choice="auto")

        while True:
            if time.time() - t0 > SLA_SECONDS:
                raise HTTPException(504, "SLA exceeded (3 minutes)")

            run = client.beta.threads.runs.retrieve(thread_id=thread.id, run_id=run.id)
            s = run.status
            if s == "completed": break
            if s in ("failed", "cancelled", "expired"):
                err = getattr(run, "last_error", None)
                msg = err.get("message") if isinstance(err, dict) else (str(err) if err else "Run failed")
                raise HTTPException(500, f"Assistants run {s}: {msg}")

            if s == "requires_action" and run.required_action:
                outs = []
                for call in run.required_action.submit_tool_outputs.tool_calls:
                    fn = call.function.name
                    args = json.loads(call.function.arguments or "{}")
                    try:
                        if fn == "fetch_url": out = tool_fetch_url(**args)
                        elif fn == "duckdb_sql": out = tool_duckdb_sql(**args)
                        else: out = {"error": f"unknown tool {fn}"}
                    except Exception as e:
                        out = {"error": str(e)}
                    try:
                        payload = out if isinstance(out, str) else _safe_dump(out)
                    except Exception as e:
                        payload = _safe_dump({"error": f"serialize failed: {e}"})
                    outs.append({"tool_call_id": call.id, "output": payload})

                client.beta.threads.runs.submit_tool_outputs(thread_id=thread.id, run_id=run.id, tool_outputs=outs)

            time.sleep(POLL_EVERY)

        msgs = client.beta.threads.messages.list(thread_id=thread.id, order="desc", limit=10)
        for m in msgs.data:
            if m.role == "assistant":
                text = "\n".join([c.text.value for c in m.content if c.type == "text"]).strip()
                try: parsed = json.loads(text)
                except Exception: raise HTTPException(500, "Assistant did not return valid JSON as instructed")
                return JSONResponse(content=parsed, status_code=200)

        raise HTTPException(500, "No assistant message found")

    except HTTPException:
        raise
    except Exception as e:
        return JSONResponse(status_code=500, content={"detail": f"Pipeline error: {e}"})
