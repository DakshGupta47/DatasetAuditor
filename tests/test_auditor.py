import io
import unittest
import numpy as np
import pandas as pd
from auditor.demo import demo
from auditor.workflow import audit
from auditor.engine import Auditor
from auditor.io import read_dataset,json_report,markdown_report
from benchmark import fixture,TRACKED

class AuditTests(unittest.TestCase):
    def test_demo(self):
        r=audit(demo(),"churn")
        kinds={f["metrics"].get("kind") for f in r["findings"]}
        self.assertTrue({"missing","duplicate","constant","target_copy","correlation","outlier"}<=kinds)
        self.assertIn("skipped",r["checks"]["split_overlap"])
        self.assertFalse(any(v.startswith("failed") for v in r["checks"].values()),r["checks"])
        self.assertIn("Dataset audit",markdown_report(r))
        self.assertIn("findings",json_report(r))
    def test_injected_benchmark(self):
        for scenario in ("clean","quality","leakage"):
            d,h,e=fixture(42,scenario)
            r=audit(d,"target","classification",h)
            self.assertEqual({f["metrics"].get("kind") for f in r["findings"]}&TRACKED,e)
    def test_no_target(self):
        r=audit(pd.DataFrame({"x":[1,2,None],"z":["a","b","a"]}))
        self.assertIn("skipped",r["checks"]["target"])
        self.assertIn("skipped",r["checks"]["leakage"])
    def test_mock_models(self):
        calls=[]
        def client(model,system,payload,json_mode=True):
            calls.append(model)
            if "available_checks" in payload:
                return {"checks":["leakage","malicious_shell"],"reason":"Check leakage"},0.1
            return {"summary":"Review candidates","interpretations":[{"id":"F001","comment":"Review"},{"id":"BAD","comment":"hallucination"}]},0.1
        r=audit(demo(),"churn",mode="ai",client=client)
        self.assertTrue(r["model_analysis"])
        self.assertEqual(r["checks"]["leakage"],"completed")
        self.assertIn("skipped",r["checks"]["outliers"])
        self.assertNotIn("malicious_shell",r["checks"])
        self.assertEqual([i["id"] for i in r["model_analysis"]["interpretations"]],["F001"])
        self.assertEqual(calls,["qwen3.5:4b","qwen3.5:9b","qwen3.5:9b"])
    def test_failed_model(self):
        def client(*args,**kwargs): raise RuntimeError("offline")
        r=audit(demo(),"churn",mode="ai",client=client)
        self.assertTrue(r["warnings"])
        self.assertEqual(r["checks"]["leakage"],"completed")
        self.assertIsNone(r["model_analysis"])
    def test_label_candidates(self):
        rng=np.random.default_rng(0)
        x=np.r_[rng.normal(-5,.2,100),rng.normal(5,.2,100)]
        y=np.r_[np.zeros(100),np.ones(100)]; y[0]=1; y[-1]=0
        a=Auditor(pd.DataFrame({"x":x,"y":y}),"y","classification")
        a.run("label_quality")
        r=a.report()
        self.assertEqual(r["checks"]["label_quality"],"completed")
        self.assertTrue(any(f["metrics"].get("kind")=="label_candidate" for f in r["findings"]))
    def test_csv_and_xlsx(self):
        d=read_dataset(io.BytesIO(b"x,y\n1,2\n"),"data.csv")
        self.assertEqual(d.shape,(1,2))
        b=io.BytesIO(); d.to_excel(b,index=False); b.seek(0)
        self.assertTrue(read_dataset(b,"sample.xlsx").equals(d))
    def test_no_mutation(self):
        d=demo(); original=d.copy(deep=True); audit(d,"churn"); pd.testing.assert_frame_equal(d,original)
    def test_regression(self):
        d=pd.DataFrame({"x":range(100),"y":np.arange(100)*1.5})
        r=audit(d,"y","regression")
        self.assertIn("skipped",r["checks"]["label_quality"])
        self.assertTrue(any(f["metrics"].get("kind")=="target_association" for f in r["findings"]))
if __name__=="__main__": unittest.main()
