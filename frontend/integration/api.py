"""Run from DatasetAuditor: python frontend/integration/api.py."""
import os
import io
import json
import sys
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import pandas as pd
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from auditor.demo import demo
from auditor.io import read_dataset, json_report, markdown_report
from auditor.ollama_client import models
from auditor.workflow import audit

app = FastAPI(title="Dataset Auditor local API")
ALLOWED_ORIGINS = {"http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:4173", "http://localhost:4173"}
LIMIT = 100 * 1024 * 1024

ALLOWED_HOSTS = {"127.0.0.1:8001", "localhost:8001", "testserver"}
hosted = os.getenv("VERCEL") == "1"
for key in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
    hostname = os.getenv(key)
    if hostname:
        ALLOWED_HOSTS.add(hostname)
        ALLOWED_ORIGINS.add(f"https://{hostname}")

@app.get("/healthz")
def readiness():
    return {"online": True}

@app.middleware("http")
async def local_requests(request: Request, call_next):
    if request.url.path != "/healthz" and request.headers.get("host") not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "Invalid local host."}, status_code=403)
    if request.headers.get("origin") and request.headers["origin"] not in ALLOWED_ORIGINS:
        return JSONResponse({"detail": "Invalid origin."}, status_code=403)
    if request.method == "POST" and request.headers.get("x-auditor-client") != "react":
        return JSONResponse({"detail": "Missing application header."}, status_code=403)
    return await call_next(request)

def load(upload, sample=False):
    if sample:
        df = demo()
    else:
        if upload is None:
            raise ValueError("Choose a CSV or XLSX dataset.")
        data = upload.file.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("File exceeds 100 MB.")
        df = read_dataset(io.BytesIO(data), upload.filename)
    df.columns = df.columns.map(str)
    if df.empty or not df.columns.is_unique:
        raise ValueError("Dataset must be nonempty and have unique column names.")
    return df

def inspect(df, name):
    return {"name": name, "rows": len(df), "columns": list(df.columns),
            "missing_cells": int(df.isna().sum().sum()),
            "preview": json.loads(df.head(30).to_json(orient="records", date_format="iso"))}

@app.get("/api/health")
def health():
    if hosted:
        return {"online": True, "ollama": False, "models": []}
    try:
        return {"online": True, "ollama": True, "models": models()}
    except Exception as exc:
        return {"online": True, "ollama": False, "models": [], "detail": str(exc)}

@app.post("/api/inspect")
def inspect_data(file: UploadFile | None = File(None), sample: bool = Form(False)):
    try:
        df = load(file, sample)
        return inspect(df, "demo_churn.csv" if sample else file.filename)
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc

@app.post("/api/audit")
def run_audit(file: UploadFile | None = File(None), holdout: UploadFile | None = File(None),
              sample: bool = Form(False), target: str = Form(""), task: str = Form("auto"),
              mode: str = Form("rules"), planner: str = Form("qwen3.5:4b"),
              analyst: str = Form("qwen3.5:9b"), coder: str = Form(""), context: str = Form("")):
    try:
        if hosted and mode != "rules":
            raise ValueError("Hosted audits support statistical checks. Run locally for Ollama modes.")
        if mode not in ("rules", "single", "multi") or task not in ("auto", "classification", "regression"):
            raise ValueError("Invalid audit mode or target type.")
        df = load(file, sample)
        held = load(holdout) if holdout is not None else None
        if target and target not in df:
            raise ValueError("Target column not found.")
        result = audit(df, target or None, task, held,
                       mode="rules" if mode == "rules" else "ai",
                       planner=planner if mode != "single" else analyst,
                       analyst=analyst, coder=coder or None,
                       context=context[:1500])
        return {"report": json.loads(json_report(result)),
                "markdown": markdown_report(result),
                "csv": pd.DataFrame(result["findings"]).to_csv(index=False)}
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc

assets = Path(__file__).resolve().parents[1] / "dist"
if assets.is_dir():
    app.mount("/", StaticFiles(directory=assets, html=True), name="ui")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)
