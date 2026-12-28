"""Controlled injection benchmark; scores only explicitly tracked defect categories."""
import argparse
import json
import numpy as np
import pandas as pd
from auditor.workflow import audit

TRACKED={"missing","duplicate","constant","target_copy","imbalance","overlap"}
def fixture(seed, scenario):
    rng=np.random.default_rng(seed)
    n=300
    y=np.tile([0,1],n//2); rng.shuffle(y)
    d=pd.DataFrame({"feature":rng.normal(size=n),"amount":rng.normal(20,3,n),"group":rng.choice(["A","B","C"],n),"target":y})
    expected=set()
    held=pd.DataFrame({"feature":rng.normal(size=80),"amount":rng.normal(20,3,80),"group":rng.choice(["A","B","C"],80),"target":rng.integers(0,2,80)})
    if scenario=="quality":
        d.loc[:59,"amount"]=np.nan
        d["constant"]=1; held["constant"]=1
        d=pd.concat([d,d.iloc[70:80]],ignore_index=True)
        expected={"missing","constant","duplicate"}
    elif scenario=="leakage":
        d["target"]=0; d.loc[:19,"target"]=1
        d["copy"]=d.target; held["copy"]=held.target
        held=pd.concat([held,d.iloc[100:110]],ignore_index=True)
        expected={"target_copy","imbalance","overlap"}
    return d,held,expected

def main():
    p=argparse.ArgumentParser(); p.add_argument("--modes",nargs="+",choices=["rules","4b","9b","multi"],default=["rules"])
    p.add_argument("--seeds",type=int,default=3); p.add_argument("--output",default="benchmark_results.csv")
    args=p.parse_args()
    rows=[]
    for mode in args.modes:
        for seed in range(args.seeds):
            for scenario in ("clean","quality","leakage"):
                df,held,expected=fixture(seed,scenario)
                planner="qwen3.5:9b" if mode=="9b" else "qwen3.5:4b"
                analyst="qwen3.5:4b" if mode=="4b" else "qwen3.5:9b"
                r=audit(df,"target","classification",held,mode="rules" if mode=="rules" else "ai",planner=planner,analyst=analyst)
                predicted={f["metrics"].get("kind") for f in r["findings"]}&TRACKED
                tp=len(expected&predicted); fp=len(predicted-expected); fn=len(expected-predicted)
                rows.append(dict(mode=mode,seed=seed,scenario=scenario,tp=tp,fp=fp,fn=fn,
                                 expected=";".join(sorted(expected)),predicted=";".join(sorted(predicted)),
                                 elapsed_seconds=r["elapsed_seconds"],model_seconds=r["model_seconds"],
                                 warnings=" | ".join(r["warnings"]),valid_ai_run=mode=="rules" or not r["warnings"]))
                print(mode,seed,scenario,expected,predicted,r["elapsed_seconds"])
    out=pd.DataFrame(rows); out.to_csv(args.output,index=False)
    for mode,g in out[out.valid_ai_run].groupby("mode"):
        tp,fp,fn=g[["tp","fp","fn"]].sum()
        precision=tp/(tp+fp) if tp+fp else 0
        recall=tp/(tp+fn) if tp+fn else 0
        f1=2*precision*recall/(precision+recall) if precision+recall else 0
        print(f"{mode}: valid runs={len(g)} precision={precision:.3f} recall={recall:.3f} F1={f1:.3f} avg seconds={g.elapsed_seconds.mean():.2f}")
    print("Synthetic category-level results only; not general accuracy. Failed/fallback AI runs excluded from summary.")
if __name__=="__main__": main()
