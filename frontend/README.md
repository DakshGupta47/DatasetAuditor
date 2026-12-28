# Dataset Auditor — Fluent 2 React frontend

This standalone folder is for the DatasetAuditor project (not the Local File Manager). It uses Fluent UI React v9, Fluent icons, React, and Vite. The frontend is a replacement presentation layer for the original Streamlit app; the existing `auditor/` engine remains the source of computation.

## Integrate with your existing project

Extract the ZIP so the structure is:

```
DatasetAuditor/
  auditor/
    engine.py
    workflow.py
    io.py
    demo.py
    ollama_client.py
  app.py                 # existing Streamlit entry point, still usable
  requirements.txt       # original Python requirements
  frontend/
    package.json
    package-lock.json
    vite.config.js
    src/
    integration/
      api.py
      requirements.txt
```

Use your existing Python environment. In PowerShell, from the DatasetAuditor root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r frontend\integration\requirements.txt
.\.venv\Scripts\python.exe frontend\integration\api.py
```

Keep this terminal running. The FastAPI adapter listens on 127.0.0.1:8001. If using a differently named virtual environment, substitute its Python executable. The adapter imports the original auditor modules; you don't need to rewrite app.py.

In a second PowerShell terminal, with Node.js 22+ installed:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173 (use exactly this port so the local origin protections match). The Vite proxy passes /api requests to the Python bridge. If running AI mode, start Ollama first and check its model names using `ollama list`. The sidebar defaults to the existing project names qwen3.5:4b, qwen3.5:9b, and optional qwen3-coder:30b.

## API mapping

| UI | Method and path | Backend |
|---|---|---|
| Connection / installed models | GET /api/health | auditor.ollama_client.models |
| Upload / preview | POST /api/inspect | auditor.io.read_dataset / auditor.demo.demo |
| Run audit | POST /api/audit | auditor.workflow.audit |
| Downloads | browser Blob from audit response | auditor.io.json_report, markdown_report, pandas CSV |

The POSTs use multipart/form-data and header `X-Auditor-Client: react`. Inspect accepts file or sample=true. Audit accepts file or sample=true, optional holdout, target, task, mode (rules/single/multi), planner, analyst, coder and context. The response contains report, markdown, and csv. React displays existing structured findings, profile statistics, model interpretations, unverified hypotheses, trace and check coverage. The multipart request resends original files on each audit; no permanent upload store is needed.

The initial UI shows an actual saved rule-based report from the synthetic demo (labelled Saved sample report); all uploaded datasets and new runs require the bridge. No AI output is fabricated. The API processes synchronously and React shows a waiting state; per-stage trace is available after completion. Model timeouts and fallbacks are reported by the existing auditor.

The bridge is for a trusted local desktop process, accessible only on loopback. Do not bind it publicly without adding authentication, request-size and resource limits, and other deployment protections.

## Production build

```powershell
npm run build
npm run preview
```

The preview server uses 127.0.0.1:4173 and the same API proxy. Keep the Python bridge running. The source package excludes node_modules and dist; npm ci restores the dependencies.

Official design reference: https://fluent2.microsoft.design/
