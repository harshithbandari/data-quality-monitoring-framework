from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest

from dq.demo_data import generate
from dq.monitor import connect, load_rules, run
from dq.report import export

RULES = load_rules(Path(__file__).resolve().parents[1] / "rules.json")


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        self.con = connect(self.path / "checks.sqlite")
        self.days = generate(self.path / "snapshots")

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def execute(self, day):
        return run(self.con, self.path / "snapshots" / day.isoformat(), RULES, day)

    def test_clean_baseline_warmup(self):
        checks = self.execute(self.days[0])
        self.assertEqual(sum(c.status == "SKIP" for c in checks), 2)
        self.assertFalse(any(c.status == "FAIL" for c in checks))

    def test_five_defects_detected(self):
        for day in self.days:
            checks = self.execute(day)
        failures = {c.rule for c in checks if c.status == "FAIL"}
        self.assertEqual(failures, {"null_rate:customer_id", "duplicate_keys", "value_range:total_amount", "freshness", "volume_drop"})
        self.assertTrue(all(c.table_name == "orders" for c in checks if c.status == "FAIL"))

    def test_replay_is_idempotent(self):
        self.execute(self.days[0])
        before = self.con.execute("SELECT COUNT(*) FROM checks").fetchone()[0]
        self.execute(self.days[0])
        self.assertEqual(before, self.con.execute("SELECT COUNT(*) FROM checks").fetchone()[0])

    def test_incident_is_excluded_from_volume_baseline(self):
        for day in self.days:
            self.execute(day)
        after = self.days[-1] + timedelta(days=1)
        # Test same baseline against another deliberately faulty snapshot.
        snapshot = self.path / "snapshots" / self.days[-1].isoformat()
        result = run(self.con, snapshot, RULES, after)
        check = next(c for c in result if c.table_name == "orders" and c.rule == "volume_drop")
        self.assertEqual(check.status, "FAIL")
        self.assertGreater(check.threshold, 70)

    def test_missing_table_fails(self):
        snapshot = self.path / "snapshots" / self.days[0].isoformat()
        (snapshot / "orders.csv").unlink()
        result = self.execute(self.days[0])
        self.assertTrue(any(c.rule == "source_exists" and c.status == "FAIL" for c in result))

    def test_missing_schema_fails(self):
        snapshot = self.path / "snapshots" / self.days[0].isoformat()
        (snapshot / "orders.csv").write_text("order_id,total_amount\n1,2\n")
        self.assertTrue(any(c.rule == "schema" and c.status == "FAIL" for c in self.execute(self.days[0])))

    def test_profile_does_not_include_raw_keys(self):
        import json
        from dq.profile import profile
        result = profile(self.path / "snapshots" / self.days[-1].isoformat(), RULES)
        self.assertEqual(result["orders"]["duplicate_key_rows"], 1)
        self.assertEqual(result["orders"]["columns"]["customer_id"]["null_count"], 2)
        encoded = json.dumps(result)
        self.assertNotIn("O07-000", encoded)
        self.assertNotIn("C000", encoded)

    def test_report_exports(self):
        for day in self.days:
            self.execute(day)
        result = export(self.con, self.path / "report")
        self.assertEqual(result["checks"], 144)
        self.assertEqual(result["latest"]["FAIL"], 5)
        self.assertIn("volume_drop", (self.path / "report/dashboard.html").read_text())
        self.assertTrue((self.path / "report/check_results.csv").is_file())


if __name__ == "__main__":
    unittest.main()
