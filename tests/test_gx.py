import json
import tempfile
import unittest
from pathlib import Path
from importlib.util import find_spec
from dq.demo_data import generate


@unittest.skipUnless(find_spec("great_expectations"), "optional GX dependencies not installed")
class GXTests(unittest.TestCase):
    def test_gx_baseline_and_incident(self):
        from dq.gx_validate import validate
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dates = generate(root)
            rules = json.loads((Path(__file__).resolve().parents[1] / "rules.json").read_text())
            clean = validate(root / dates[0].isoformat(), rules)
            failed = validate(root / dates[-1].isoformat(), rules)
            self.assertTrue(all(r["passed"] for r in clean))
            self.assertEqual(sum(not r["passed"] for r in failed), 3)
            self.assertTrue(all(r["table_name"] == "orders" for r in failed if not r["passed"]))
