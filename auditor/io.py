import io
import json
from pathlib import Path
import pandas as pd

def read_dataset(source, filename=None):
    name=filename or getattr(source,"name",str(source))
    if str(name).lower().endswith(".xlsx"):
        return pd.read_excel(source,engine="openpyxl")
    if not str(name).lower().endswith(".csv"):
        raise ValueError("Choose a CSV or XLSX file.")
    if isinstance(source,(str,Path)): source=io.BytesIO(Path(source).read_bytes())
    try:
        return pd.read_csv(source,encoding="utf-8-sig",low_memory=False)
    except UnicodeDecodeError:
        source.seek(0)
        return pd.read_csv(source,encoding="cp1252",low_memory=False)

def json_report(report):
    return json.dumps(report,indent=2,ensure_ascii=False,default=str,allow_nan=False)

def markdown_report(r):
    p=r["profile"]
    lines=["# Dataset audit",f"Rows: {p['rows']} | Columns: {p['columns']} | Target: {p['target']} | Task: {p['task']}",
           f"Mode: {r['mode']} | Time: {r['elapsed_seconds']} s","", "## Computed findings"]
    for f in r["findings"]:
        lines.extend([f"### {f['id']} — {f['title']} ({f['severity']})",
                      f"Columns: {', '.join(f['columns']) or 'Dataset'}",f"Evidence: {f['evidence']}",
                      f"Recommendation: {f['recommendation']}",""])
    if not r["findings"]: lines.append("No signals detected by completed checks; this is not a clean-data guarantee.")
    lines.extend(["","## Check coverage"]+[f"- {k}: {v}" for k,v in r["checks"].items()])
    if r.get("model_analysis"):
        m=r["model_analysis"]; lines.extend(["","## AI interpretation (review required)",m["summary"]])
        lines.extend(f"- {i['id']}: {i['comment']}" for i in m["interpretations"])
    if r.get("contextual_hypotheses"):
        lines.extend(["","## Unverified contextual hypotheses"])
        for h in r["contextual_hypotheses"]:
            lines.append(f"- {h['column']}: {h['reason']} Question: {h['question']} Computed profile: {h['computed_evidence']}")
    lines.extend(["","## Limitations","Statistical signals are not proof of leakage or incorrect labels. Review domain context; absence of a finding does not certify a dataset."])
    lines.extend(f"- {w}" for w in r["warnings"])
    return "\n".join(lines)
