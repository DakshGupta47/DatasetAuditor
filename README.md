# Dataset Auditor
Local evidence-backed dataset auditing with Streamlit, Python statistics and existing Ollama models.

## Windows quick start
1. Extract the ZIP to a folder such as `D:\Projects\DatasetAuditor`. Open the extracted DatasetAuditor folder.
2. Install Python 3.11, 3.12 or 3.13 (64-bit) if not already present. Existing Ollama and models are reused; no new model weights are included.
3. Double-click `setup.bat` (first time only). It creates a local .venv and installs requirements; initial installation needs Internet. Or in Command Prompt:
   ```bat
   py -3 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
4. Ensure Ollama is running. On Windows start Ollama from the Start menu, then in Command Prompt run:
   ```bat
   ollama list
   curl.exe http://127.0.0.1:11434/api/tags
   ```
   If Ollama is not running, open a separate terminal and run `ollama serve`. If it says address already in use, Ollama is likely already running; check /api/tags rather than starting another server.
5. Double-click `run.bat` or run:
   ```bat
   .venv\Scripts\python.exe -m streamlit run app.py
   ```
   Open http://127.0.0.1:8501 (or the address printed by Streamlit).
6. Use the included demo first. Pick Rule-based (no LLM), target churn, and Run dataset audit. Inspect Findings and Execution & exports.
7. Pick Multi-model, click Detect installed models, leave planner qwen3.5:4b and analyst qwen3.5:9b (adjust to exact names in ollama list), and run again. Leave optional code generation off initially. Later enable qwen3-coder:30b if desired.

No PowerShell execution-policy changes or administrator rights are required. In PowerShell use `.\.venv\Scripts\python.exe` in manual commands.

## Actual behavior
- Always runs quality and target checks. Rule mode runs all applicable optional checks. AI mode uses structured JSON planner calls to choose registered checks, then at most one follow-up planning call using gathered evidence. It cannot run arbitrary tools or code. It may skip checks, and all omissions are disclosed.
- The analyst receives an abbreviated column profile, computed evidence and optional prediction context, not the original dataset rows. It interprets existing finding IDs and can suggest unproven contextual hypotheses about real columns, with basic computed profiles attached. Models can hallucinate even when IDs are valid; treat their prose as suggestions.
- API traffic uses loopback only, no hosted API or proxy. Ollama must run locally. Model calls are serial and request immediate model unload to reduce memory pressure. Ollama itself may need Internet only for installation or missing model downloads.
- Optional coder produces a review-only text script; the app does not execute or certify it.
- The original dataset is never changed. JSON, Markdown, findings CSV and optional generated code can be downloaded. Use the included holdout example to demonstrate exact feature overlap.
- The auditor is read-only. Does not perform automatic imputation, label correction or train a final predictive model.

## Checks and caveats
Missingness and duplicate detection cover all rows. Constant columns, identifier-like columns, mixed numeric-looking strings, class imbalance, IQR outliers, skew, identical columns and numeric correlations are heuristic checks. Redundancy correlation is limited to the first 150 numeric features; the label probe uses at most 5,000 deduplicated labeled records and 100 usable features, with capped categorical cardinality. The label probe uses five-fold stratified out-of-fold logistic regression, with preprocessing fit inside each fold; it is not a Cleanlab implementation or a guarantee that labels are incorrect. Temporal/group dependence can invalidate the random-fold assumption. It excludes known target copies and outcome-like names but cannot rule out all leakage. Regression label-noise screening is not implemented.
Target type auto-detection is heuristic; explicitly select classification/regression if it guesses incorrectly.
Target associations, near-equal columns and suspicious column names are signals only. Exact held-out overlaps are normalized-string feature-row hashes; no fuzzy deduplication, entity matching or temporal checks. Excel reads the first sheet. CSV assumes comma delimiter and UTF-8 or Windows-1252. Upload cap is 100 MB; large/wide datasets can still require substantial RAM. The model sees at most 80 column profiles and 45 prioritized findings, fewer in planning and code generation.
AI mode may be slower or less complete than all-checks baseline. If a model fails, remaining applicable checks run as fallback and the report shows warnings. Qwen3-Coder 30B cannot wholly fit in 6 GB VRAM, so inference may be very slow or fail if RAM is insufficient; leave off initially.
No claim of general dataset-auditing accuracy is made.

## Reproduce evaluation
From the project root in CMD:
```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe benchmark.py --modes rules --seeds 3
.venv\Scripts\python.exe benchmark.py --modes rules 4b 9b multi --seeds 1
```
Increase seeds after the first AI trial. The benchmark creates known synthetic issues in clean, quality-defect and leakage-defect fixtures. It measures presence/absence of six injected issue categories, micro precision/recall/F1 and wall-clock time; it does not evaluate row-level label accuracy, semantic leakage, or GPU memory. AI failures/fallback runs are marked invalid and excluded from the AI summary. Results are written to benchmark_results.csv. The included baseline_results.csv records the successful rule-based benchmark from development; rerun on your PC.
Do not present the toy benchmark as real-world accuracy. Add independent real datasets with carefully annotated issues before making stronger claims.

## Project tree
- app.py: Streamlit dashboard
- auditor/engine.py: deterministic checks and evidence
- auditor/workflow.py: controlled tool routing and report generation
- auditor/ollama_client.py: local REST client
- auditor/io.py: dataset ingestion/report export
- auditor/demo.py: deterministic synthetic demo
- data/: demo CSV, overlap example, baseline benchmark
- benchmark.py: controlled injected-defect experiment
- tests/: unit tests and Streamlit app smoke test
- setup.bat / run.bat: Windows launchers

## Troubleshooting
- Python not found: install Python and enable the launcher or PATH; use a new terminal.
- Ollama connection refused: start Ollama and verify /api/tags.
- Model not found: check exact names with ollama list and edit sidebar names.
- Timeout/out of memory: first try rule mode, then single model qwen3.5:4b. Close other GPU-heavy apps; leave 30B off.
- Streamlit port occupied: run `.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502`.
- A check failed or was skipped: see Execution & exports; failure is not evidence that the dataset is clean.
- First pip install may require network and a few minutes.

Ollama API references: https://docs.ollama.com/api/chat and https://docs.ollama.com/capabilities/structured-outputs.
