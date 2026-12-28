# Dataset Auditor

Dataset Auditor helps you decide whether a tabular dataset is ready for modeling. Upload a CSV or Excel workbook, select a prediction target, and optionally add a holdout file. The auditor checks for quality issues and leakage signals, shows the evidence behind each finding, and exports the results as JSON, Markdown, or CSV.

For example, two churn datasets can look different because their target labels differ while still containing the same customer feature rows. The overlap check compares normalized feature rows across the two files, helping you investigate whether a held-out evaluation reuses training examples.

## Try the demo

Open the React dashboard, select the built-in churn dataset, choose `churn` as the target, and run **Statistical checks**. The included demo has 612 rows. To try cross-dataset overlap, use [demo_churn.csv](data/demo_churn.csv) as the main dataset and [demo_holdout_overlap.csv](data/demo_holdout_overlap.csv) as the holdout.

## How the AI audit works

Python computes the statistics. Optional local Ollama models decide which additional checks to run and help interpret the results.

| Mode | How it works | Where it runs |
| --- | --- | --- |
| Statistical checks | Runs every applicable registered check and records the evidence. | Vercel or local |
| Single local model | One model selects optional checks and interprets their findings. | Local with Ollama |
| Multi-model audit | A planner selects checks, an analyst can request a follow-up round and interpret results, and an optional coding model drafts preprocessing code for review. | Local with Ollama |

The planner chooses from a registry of Python checks. The analyst receives a bounded column profile, computed findings, and any prediction context you supply. Interpretations refer back to finding IDs. The report records check coverage, skipped checks, model failures, and timing so you can see how a conclusion was reached. Generated preprocessing code is returned as text for human review.

## What the checks measure

| Question | Evidence |
| --- | --- |
| Is the dataset internally consistent? | Missing values, duplicate records, constant columns, identifier-like features, and mixed numeric-looking strings |
| Are features redundant or unusually distributed? | Identical columns, high numeric correlations, skew, and IQR-based outlier counts |
| Could a feature reveal the target? | Target copies, strong associations, and outcome-like column names to investigate against the prediction timeline |
| Could the evaluation split reuse examples? | Exact overlap between normalized feature rows in the primary and holdout files |
| Which classification labels deserve review? | Five-fold out-of-fold logistic regression flags disagreements on eligible datasets. Preprocessing is fitted inside each fold. |

A high target correlation can be legitimate. Confirm when the feature becomes available before treating it as leakage. Likewise, a label disagreement is a review candidate. Grouped or time-dependent data may need a different validation strategy.

## Architecture

| Component | Responsibility |
| --- | --- |
| [React dashboard](frontend/src/main.jsx) | Fluent UI interface for previews, audit configuration, findings, execution traces, and downloads |
| [FastAPI adapter](frontend/integration/api.py) | Validates requests, parses uploaded files, and serves inspection and audit endpoints |
| [Audit engine](auditor/engine.py) | Implements statistical checks and the scikit-learn classification probe |
| [Audit workflow](auditor/workflow.py) | Coordinates check selection, model calls, fallbacks, and report assembly |
| [Ollama client](auditor/ollama_client.py) | Calls locally installed models through the Ollama REST API |
| [Vercel entry point](app.py) | Exposes the FastAPI application alongside the compiled React assets in `public/` |

The React client calls `GET /api/health`, `POST /api/inspect`, and `POST /api/audit`. POST requests use the `X-Auditor-Client: react` header. The API returns the structured report, Markdown, and findings CSV in the audit response. In the hosted version, uploaded data is processed on the server.

## Run locally on Windows

Use Python 3.12 and Node.js 22. Open two PowerShell terminals at the repository root.

**Terminal 1 — Python API**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe frontend\integration\api.py
```

**Terminal 2 — React dashboard**

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [the local dashboard](http://127.0.0.1:5173). Vite forwards API requests to port 8001. To enable AI modes, start Ollama, run `ollama list`, and enter the exact installed model names in the dashboard.

## Evaluation

The [saved rules baseline](data/baseline_results.csv) covers three seeds and three synthetic scenarios per seed. Across nine runs, the auditor detected all 18 expected category occurrences and raised zero false positives among the six scored categories. Those categories were missingness, duplicate rows, constant columns, class imbalance, holdout overlap, and target copies. This benchmark measures category detection on controlled fixtures. Real-world leakage detection and the quality of model interpretations require separate evaluation.

To run the tests, including the Streamlit smoke test, and reproduce the rules benchmark:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-local.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe benchmark.py --modes rules --seeds 3
```

## Deploy to Vercel

Import the GitHub repository into Vercel, select the **FastAPI** preset, and use the **repository root** as the project directory. The repository includes the compiled hosted UI in `public/`. After deployment, open `/api/health` and run the sample audit from the dashboard to verify the backend and frontend together.

After editing the React source, rebuild the hosted UI from the repository root and commit the updated `public/` assets:

```powershell
cd frontend
npm.cmd ci
npm.cmd run build -- --mode hosted
if ($LASTEXITCODE -eq 0) { Copy-Item .\dist\* ..\public\ -Recurse -Force }
```
