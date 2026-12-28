import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

class DashboardTest(unittest.TestCase):
    def test_demo_rules(self):
        at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=25).run()
        self.assertFalse(at.exception)
        at.radio[0].set_value("Rule-based (no LLM)").run()
        next(b for b in at.button if b.label=="Run dataset audit").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any(m.label=="Findings" for m in at.metric))
