import numpy as np
import pandas as pd

def demo(seed=42,n=600):
    rng=np.random.default_rng(seed)
    score=rng.normal(size=n)
    y=(score>1).astype(int)
    d=pd.DataFrame({"customer_id":[f"C{i:05}" for i in range(n)],"usage_score":score,
        "monthly_charge":rng.normal(70,12,n),"age":rng.integers(18,80,n),
        "region":rng.choice(["North","South","East","West"],n),"churn":y})
    d["outcome_copy"]=y
    d["constant_flag"]=1
    d.loc[rng.choice(n,n//4,replace=False),"age"]=np.nan
    d.loc[0,"monthly_charge"]=10000
    d["annual_charge"]=d.monthly_charge*12
    d=pd.concat([d,d.iloc[10:22]],ignore_index=True)
    return d
