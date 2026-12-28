import io
from pathlib import Path
import pandas as pd
import streamlit as st
from auditor.demo import demo
from auditor.io import read_dataset, json_report, markdown_report
from auditor.ollama_client import models
from auditor.workflow import audit

st.set_page_config(page_title="Dataset Auditor",page_icon="🔍",layout="wide")
st.markdown("""<style>
.block-container{max-width:1250px;padding-top:2rem;padding-bottom:3rem}
[data-testid="stMetric"]{border:1px solid rgba(128,128,128,.23);padding:16px;border-radius:12px}
</style>""",unsafe_allow_html=True)
st.title("Dataset Auditor")
st.caption("Local statistical investigation · Ollama reasoning · Evidence-backed findings")
with st.sidebar:
    st.header("Audit configuration")
    mode=st.radio("Mode",["Rule-based (no LLM)","Single model","Multi-model"],index=2)
    st.caption("Models receive bounded metadata and computed findings, not raw rows. All requests go to local Ollama.")
    if st.button("Detect installed models"):
        try: st.session_state["installed"]=models()
        except Exception as e: st.warning(str(e))
    installed=st.session_state.get("installed",[])
    if installed: st.success("Installed: "+", ".join(installed))
    if mode=="Single model":
        planner=st.text_input("Model","qwen3.5:9b")
        analyst=planner
    elif mode=="Multi-model":
        planner=st.text_input("Planner","qwen3.5:4b")
        analyst=st.text_input("Analyst","qwen3.5:9b")
    else: planner=analyst=""
    use_coder=st.checkbox("Generate optional preprocessing code",value=False,disabled=mode=="Rule-based (no LLM)")
    coder=st.text_input("Coding model","qwen3-coder:30b",disabled=not use_coder)
    st.caption("30B can be slow on 6 GB VRAM. Code is never executed automatically.")

upload=st.file_uploader("Upload a training dataset (CSV or XLSX)",type=["csv","xlsx"])
sample=st.checkbox("Use included synthetic demo dataset",value=upload is None)
hold=st.file_uploader("Optional held-out dataset for overlap detection",type=["csv","xlsx"])
try:
    if sample: df=demo()
    elif upload: df=read_dataset(io.BytesIO(upload.getvalue()),upload.name)
    else: st.info("Upload a dataset or enable the sample to begin."); st.stop()
    held=read_dataset(io.BytesIO(hold.getvalue()),hold.name) if hold else None
    df.columns=df.columns.map(str)
    if df.empty: raise ValueError("Dataset is empty.")
except Exception as exc: st.error(str(exc)); st.stop()
choices=[None]+list(df.columns)
target=st.selectbox("Target column (optional)",choices,index=choices.index("churn") if sample else 0,format_func=lambda x:"No target — unsupervised audit" if x is None else x)
task=st.selectbox("Target type",["auto","classification","regression"],disabled=target is None)
context=st.text_area("Prediction context (optional)",placeholder="Example: Predict churn before a subscription ends, using only information available at signup.",max_chars=1500)
a,b,c=st.columns(3); a.metric("Rows",f"{len(df):,}"); b.metric("Columns",len(df.columns)); c.metric("Missing cells",f"{int(df.isna().sum().sum()):,}")
with st.expander("Dataset preview"):
    st.dataframe(df.head(30),use_container_width=True)
    st.caption("First 30 rows; original dataset is never modified.")
import hashlib
fingerprint=hashlib.sha256((b"demo" if sample else upload.getvalue())+(hold.getvalue() if hold else b"")+repr((target,task,mode,planner,analyst,use_coder,coder,context)).encode()).hexdigest()
if st.button("Run dataset audit",type="primary",use_container_width=True):
    status=st.empty()
    try:
        result=audit(df,target,task,held,mode="rules" if mode.startswith("Rule") else "ai",planner=planner,analyst=analyst,
                     coder=coder if use_coder and not mode.startswith("Rule") else None,progress=status.info,context=context)
        st.session_state["results"]=(fingerprint,result)
        status.success("Audit finished.")
    except Exception as e: status.error(f"Audit failed: {e}")
saved=st.session_state.get("results")
if not saved or saved[0]!=fingerprint: st.stop()
r=saved[1]
for w in r["warnings"]: st.warning(w)
st.divider()
findings=r["findings"]
a,b,c,d=st.columns(4); a.metric("Findings",len(findings)); b.metric("High severity",sum(f["severity"]=="high" for f in findings)); c.metric("Completed checks",sum(v=="completed" for v in r["checks"].values())); d.metric("Elapsed",f"{r['elapsed_seconds']} s")
overview,issues,ai,coverage=st.tabs(["Overview","Findings","AI interpretation","Execution & exports"])
with overview:
    st.subheader("Missingness by column")
    missing=pd.DataFrame(r["profile"]["column_profiles"]).set_index("name")[["missing_pct"]].sort_values("missing_pct",ascending=False)
    st.bar_chart(missing.head(25))
    if r["details"].get("class_distribution"):
        st.subheader("Target distribution")
        st.bar_chart(pd.DataFrame.from_dict(r["details"]["class_distribution"],orient="index",columns=["count"]))
    st.subheader("Column profile")
    st.dataframe(pd.DataFrame(r["profile"]["column_profiles"]),use_container_width=True,hide_index=True)
with issues:
    st.caption("Signals are candidates for review, not proof of invalid data or leakage.")
    levels=st.multiselect("Severity",["high","medium","low"],default=["high","medium","low"])
    categories=st.multiselect("Check",sorted({f["check"] for f in findings}))
    shown=[f for f in findings if f["severity"] in levels and (not categories or f["check"] in categories)]
    if not shown: st.info("No findings match the current filters.")
    for f in sorted(shown,key=lambda x:{"high":0,"medium":1,"low":2}[x["severity"]]):
        with st.expander(f"{f['id']} · {f['severity'].upper()} · {f['title']} — {', '.join(f['columns']) or 'dataset'}"):
            st.text(f["evidence"]); st.text(f["recommendation"])
            st.json(f["metrics"])
    if r["details"].get("label_candidates"):
        st.subheader("Possible label anomalies")
        st.caption("1-based data-row numbers; review, do not auto-relabel.")
        st.dataframe(pd.DataFrame(r["details"]["label_candidates"]),hide_index=True)
with ai:
    m=r.get("model_analysis")
    if m:
        st.caption(f"Generated by {m['model']}; check against evidence.")
        st.text(m["summary"])
        for item in m["interpretations"]:
            st.markdown(f"**{item['id']}**")
            st.text(item["comment"])
    else: st.info("No AI interpretation available. Computed findings remain valid.")
    if r.get("contextual_hypotheses"):
        st.subheader("Contextual hypotheses")
        st.caption("AI-suggested questions, not verified defects. Only the accompanying statistics are computed.")
        for h in r["contextual_hypotheses"]:
            with st.expander(h["column"]):
                st.text(h["reason"])
                st.text(h["question"])
                st.json(h["computed_evidence"])
    if r.get("preprocessing_template"):
        code=r["preprocessing_template"]["code"]
        st.warning("Review-only generated code. Not validated or executed; inspect it before use.")
        st.code(code,language="python")
        st.download_button("Download review-only code",code,"preprocessing_review.txt")
with coverage:
    st.subheader("Checks and coverage")
    st.dataframe(pd.DataFrame(list(r["checks"].items()),columns=["Check","Status"]),hide_index=True,use_container_width=True)
    st.subheader("Execution trace")
    st.json(r["trace"])
    st.caption(f"Successful model calls: {r['model_seconds']} s total. Statistical checks may have limits; inspect skipped/failed checks.")
    e1,e2,e3=st.columns(3)
    e1.download_button("JSON report",json_report(r),"audit_report.json","application/json")
    e2.download_button("Markdown report",markdown_report(r),"audit_report.md","text/markdown")
    e3.download_button("Findings CSV",pd.DataFrame(findings).to_csv(index=False),"findings.csv","text/csv")
