"""Read-only auditing. Statistical signals are not proof of causal leakage or wrong labels."""
import math
import re
from dataclasses import asdict, dataclass
from typing import Any
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

@dataclass
class Finding:
    id: str
    check: str
    severity: str
    title: str
    columns: list[str]
    evidence: str
    recommendation: str
    metrics: dict

CORE = ("quality", "target")
EXTRA = ("outliers", "redundancy", "leakage", "label_quality", "split_overlap")
TOOLS = {
    "quality": "Missingness, duplicates, constants, mixed numeric-looking strings, ID-like columns.",
    "target": "Target completeness and class distribution.",
    "outliers": "Univariate IQR outliers and skew on numeric columns.",
    "redundancy": "Near-perfect numeric correlations and identical columns.",
    "leakage": "Exact target copies, suspicious column names, strong target associations; not proof of leakage.",
    "label_quality": "Out-of-fold classifier flags surprising labels for manual review.",
    "split_overlap": "Exact feature-row overlap with a supplied held-out dataset."
}

def normalize(df):
    df = df.copy()
    df.columns = [str(c) for c in df.columns]
    if not df.columns.is_unique:
        raise ValueError("Dataset must have unique column names.")
    return df.replace([np.inf, -np.inf], np.nan).reset_index(drop=True)

def task_type(df, target, task="auto"):
    if not target: return "none"
    if task != "auto": return task
    y = df[target].dropna()
    if not len(y): return "classification"
    return "regression" if pd.api.types.is_numeric_dtype(y) and y.nunique() > min(20, max(5, len(y)//5)) else "classification"

def profile(df, target, task):
    return {"rows": len(df), "columns": len(df.columns), "target": target, "task": task,
            "column_profiles": [{"name": c, "dtype": str(df[c].dtype),
                "missing_pct": round(float(df[c].isna().mean())*100, 2) if len(df) else 0,
                "unique": int(df[c].nunique())} for c in df.columns]}

class Auditor:
    def __init__(self, df, target=None, task="auto", holdout=None, seed=42):
        self.df = normalize(df)
        if self.df.empty: raise ValueError("Dataset must contain at least one row and column.")
        if target is not None and target not in self.df: raise ValueError("Target column not found.")
        self.target = target
        self.task = task_type(self.df, target, task)
        self.holdout = normalize(holdout) if holdout is not None else None
        self.seed = seed
        self.findings = []
        self.executed = {}
        self.details = {}
        self.profile = profile(self.df, target, self.task)

    def add(self, check, severity, title, columns, evidence, recommendation, **metrics):
        self.findings.append(Finding(f"F{len(self.findings)+1:03}", check, severity, title, list(columns), evidence, recommendation, metrics))

    def run(self, name):
        if name not in TOOLS: raise ValueError("Unknown audit tool")
        if name in self.executed: return
        try:
            getattr(self, "_"+name)()
            self.executed.setdefault(name, "completed")
        except Exception as e:
            self.executed[name] = f"failed: {type(e).__name__}: {e}"

    def skip(self, name, reason):
        self.executed[name] = "skipped: " + reason

    def _quality(self):
        d = self.df; n = len(d)
        duplicates = int(d.duplicated().sum())
        if duplicates:
            self.add("quality","medium","Duplicate records",[],f"{duplicates} rows duplicate earlier rows ({duplicates/n:.1%}).","Review duplicates before removing; repeated observations may be legitimate.",count=duplicates,kind="duplicate")
        for c in d:
            s=d[c]; missing=int(s.isna().sum()); unique=s.nunique()
            if missing:
                frac=missing/n
                self.add("quality","high" if frac>=.2 else "medium","Missing values",[c],f"{missing}/{n} values missing ({frac:.1%}).","Investigate missingness; fit any imputer on training data only.",count=missing,fraction=frac,kind="missing")
            if unique<=1:
                self.add("quality","medium","Constant or empty column",[c],f"{unique} distinct non-null values.","Usually remove from model features after confirming meaning.",unique=int(unique),kind="constant")
            if c!=self.target and unique/n>=.98 and re.search(r"(^id$|(^|[_ -])id($|[_ -])|uuid|identifier)",c,re.I):
                self.add("quality","low","Identifier-like column",[c],f"{unique} distinct non-null values in {n} rows.","Exclude from features unless justified; consider grouped splits.",kind="identifier")
            if not pd.api.types.is_numeric_dtype(s) and len(s.dropna())>=10:
                frac=float(pd.to_numeric(s.dropna(),errors="coerce").notna().mean())
                if .7<=frac<1:
                    self.add("quality","medium","Mixed numeric-looking values",[c],f"{frac:.1%} of non-null values parse as numbers.","Check units and invalid strings; do not coerce blindly.",fraction=frac,kind="mixed_type")

    def _target(self):
        if not self.target: return self.skip("target","no target selected")
        y=self.df[self.target]; valid=y.dropna()
        if y.isna().any(): self.add("target","high","Missing target labels",[self.target],f"{int(y.isna().sum())} rows without labels.","Review labels; exclude unlabeled rows from supervised fitting.",kind="missing_target")
        if valid.nunique()<2:
            self.add("target","high","Insufficient target variation",[self.target],f"{valid.nunique()} distinct observed target values.","Check target choice and data collection.",kind="constant_target")
        if self.task=="classification" and len(valid):
            counts=valid.astype(str).value_counts()
            self.details["class_distribution"]={str(k):int(v) for k,v in counts.items()}
            if len(counts)>1 and (counts.iloc[-1]/counts.sum()<.10 or counts.iloc[0]/counts.iloc[-1]>=5):
                self.add("target","high","Class imbalance",[self.target],f"Smallest class: {int(counts.iloc[-1])}/{len(valid)} ({counts.iloc[-1]/len(valid):.1%}); largest/smallest ratio {counts.iloc[0]/counts.iloc[-1]:.1f}.","Use stratified/group-aware evaluation as appropriate and per-class metrics; consider training-only reweighting.",kind="imbalance")

    def _outliers(self):
        for c in self.df.select_dtypes(include="number"):
            s=self.df[c].dropna()
            if c==self.target and self.task=="classification" or len(s)<20 or s.nunique()<8: continue
            q1,q3=s.quantile([.25,.75]); iqr=q3-q1
            if iqr<=0: continue
            low,high=q1-1.5*iqr,q3+1.5*iqr
            count=int(((s<low)|(s>high)).sum())
            if count:
                self.add("outliers","low","IQR outlier candidates",[c],f"{count}/{len(s)} non-null observations outside [{low:.4g}, {high:.4g}].","Review domain context; do not automatically drop unusual values.",count=count,kind="outlier")
            skew=float(s.skew())
            if math.isfinite(skew) and abs(skew)>2:
                self.add("outliers","low","Strongly skewed feature",[c],f"Sample skewness {skew:.2f}.","Consider a suitable transform only if useful for the chosen model.",kind="skew")

    def _redundancy(self):
        d=self.df.drop(columns=[self.target],errors="ignore")
        hashes={}
        for c in d:
            h=int(pd.util.hash_pandas_object(d[c],index=False).sum())
            for prev in hashes.get(h,[]):
                if d[c].equals(d[prev]):
                    self.add("redundancy","medium","Identical feature columns",[prev,c],"All values and missing positions match.","Keep only one if they represent the same concept.",kind="identical")
            hashes.setdefault(h,[]).append(c)
        numeric=d.select_dtypes(include="number").iloc[:,:150]
        corr=numeric.corr(min_periods=20)
        for i,c in enumerate(corr.columns):
            for p in corr.columns[:i]:
                r=corr.loc[p,c]
                if pd.notna(r) and abs(r)>=.95:
                    self.add("redundancy","medium","Strong feature correlation",[p,c],f"Pearson r = {r:.3f} on pairwise non-null observations.","Investigate redundancy; model-dependent feature removal may help.",correlation=float(r),kind="correlation")
        self.details["correlation_columns_checked"]=len(numeric.columns)

    def _leakage(self):
        if not self.target: return self.skip("leakage","no target selected")
        y=self.df[self.target]
        for c in self.df:
            if c==self.target: continue
            x=self.df[c]; mask=x.notna() & y.notna()
            if mask.sum()<10: continue
            a,b=x[mask],y[mask]
            exact=float((a.astype(str)==b.astype(str)).mean())
            if exact>=.99 and b.nunique()>1:
                self.add("leakage","high","Near-exact target copy",[c,self.target],f"{exact:.1%} equality on {int(mask.sum())} jointly observed rows.","Verify prediction-time availability; remove if derived from target.",agreement=exact,kind="target_copy")
                continue
            if re.search(r"outcome|result|post[_ -]|after[_ -]|label|ground[_ -]?truth|target",c,re.I):
                self.add("leakage","medium","Potential post-outcome feature",[c], "Column name suggests possible outcome-related information; not proof.","Confirm that the feature exists at prediction time.",kind="semantic_leakage")
            if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b) and a.nunique()>1 and b.nunique()>1:
                r=a.corr(b,method="spearman")
                if pd.notna(r) and abs(r)>=.95:
                    self.add("leakage","medium","Strong target association",[c,self.target],f"Spearman rho = {r:.3f}; association alone is not leakage.","Check provenance and validate with an appropriate temporal/group split.",correlation=float(r),kind="target_association")
            elif self.task=="classification" and 2<=a.nunique()<=min(30,len(a)//5) and b.nunique()>1:
                tab=pd.crosstab(a.astype(str),b.astype(str))
                purity=float(tab.max(axis=1).sum()/tab.values.sum())
                baseline=float(b.value_counts(normalize=True).max())
                if purity>=.95 and purity-baseline>=.15:
                    self.add("leakage","medium","Feature nearly determines class",[c,self.target],f"Within-category majority agreement {purity:.1%} (in-sample; baseline {baseline:.1%}).","Check whether this is a legitimate predictor or target-derived category.",kind="target_association")

    def _label_quality(self):
        if self.task!="classification" or not self.target: return self.skip("label_quality","requires classification target")
        d=self.df[self.df[self.target].notna()].drop_duplicates()
        if len(d)>5000: d=d.sample(5000,random_state=self.seed)
        y=d[self.target].astype(str)
        counts=y.value_counts()
        if len(d)<50 or not 2<=len(counts)<=30 or counts.min()<5: return self.skip("label_quality","needs >=50 unique labeled rows, 2–30 classes and >=5 per class")
        X=d.drop(columns=self.target)
        # Exclude constants, high-cardinality text, identifiers, and known target-copy/semantic suspects.
        suspect={c for f in self.findings if f.check=="leakage" and f.metrics.get("kind") in {"target_copy","semantic_leakage"} for c in f.columns}
        suspect.update(c for c in X if re.search(r"(^id$|(^|[_ -])id($|[_ -])|uuid|identifier|outcome|result|post[_ -]|after[_ -]|label|ground[_ -]?truth|target)",c,re.I))
        # Also exclude near-exact copies even if the planner did not run leakage first.
        suspect.update(c for c in X if (X[c].astype(str)==y).mean()>=.99)
        keep=[c for c in X if c not in suspect and X[c].nunique()>1 and (pd.api.types.is_numeric_dtype(X[c]) or X[c].nunique()<=50)][:100]
        X=X[keep].copy()
        if not keep: return self.skip("label_quality","no usable features")
        num=list(X.select_dtypes(include="number").columns)
        cat=[c for c in X if c not in num]
        for c in cat: X[c]=X[c].fillna("__missing__").astype(str)
        pre=ColumnTransformer([("num",make_pipeline(SimpleImputer(strategy="median"),StandardScaler()),num),("cat",OneHotEncoder(handle_unknown="ignore"),cat)])
        model=make_pipeline(pre,LogisticRegression(max_iter=500,random_state=self.seed))
        cv=StratifiedKFold(n_splits=5,shuffle=True,random_state=self.seed)
        probs=cross_val_predict(model,X,y,cv=cv,method="predict_proba")
        classes=np.sort(y.unique()); actual=np.searchsorted(classes,y.to_numpy())
        given=probs[np.arange(len(y)),actual]; predicted=probs.argmax(axis=1)
        flags=(predicted!=actual)&(probs.max(axis=1)>=.8)&(given<=.15)
        ids=[int(i)+1 for i in d.index[flags][:100]]
        self.details["label_candidates"]=[{"row_number":int(i)+1,"given_probability":round(float(given[j]),4),"alternative_probability":round(float(probs[j].max()),4)} for j,i in enumerate(d.index) if flags[j]][:100]
        if flags.any():
            self.add("label_quality","medium","Possible label inconsistencies",[self.target],f"{int(flags.sum())} of {len(d)} evaluated rows have low probability for the supplied class and high confidence in another class (5-fold OOF).","Manually review candidates; noisy models, rare subgroups and dependence between rows can also trigger flags.",count=int(flags.sum()),evaluated=len(d),rows=ids,kind="label_candidate")
        self.details["label_evaluated"]=len(d)

    def _split_overlap(self):
        if self.holdout is None: return self.skip("split_overlap","no held-out file supplied")
        features=[c for c in self.df if c!=self.target]
        if not features or any(c not in self.holdout for c in features): return self.skip("split_overlap","held-out file must contain all training feature columns")
        # String-normalized hashes (not approximate matches).
        train=self.df[features].astype("string").fillna("<MISSING>")
        test=self.holdout[features].astype("string").fillna("<MISSING>")
        hashes=set(pd.util.hash_pandas_object(train,index=False))
        overlaps=int(pd.util.hash_pandas_object(test,index=False).isin(hashes).sum())
        if overlaps:
            self.add("split_overlap","high","Train/holdout feature overlap",[],f"{overlaps}/{len(test)} held-out feature rows exactly match a training row after string normalization.","Review data provenance and split strategy; identical features can be legitimate.",count=overlaps,kind="overlap")

    def report(self):
        return {"profile":self.profile,"checks":self.executed,"findings":[asdict(f) for f in self.findings],"details":self.details}
