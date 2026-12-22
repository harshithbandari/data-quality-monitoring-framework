import argparse
from datetime import date
from pathlib import Path
from dq.demo_data import generate
from dq.monitor import connect, load_rules, run
from dq.report import export


def main():
    p = argparse.ArgumentParser(description="Run reproducible daily warehouse quality checks")
    p.add_argument("--workdir", type=Path, default=Path("artifacts"))
    p.add_argument("--rules", type=Path, default=Path("rules.json"))
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="Generate 8 days of synthetic data and monitor each")
    one = sub.add_parser("run", help="Monitor a single existing CSV snapshot")
    one.add_argument("--date", type=date.fromisoformat, required=True)
    one.add_argument("--snapshot", type=Path, required=True)
    one.add_argument("--fail-on-incident", action="store_true", help="Exit 2 if any rule fails")
    sub.add_parser("export", help="Regenerate CSV and dashboard exports from the result database")
    a = p.parse_args()
    with connect(a.workdir / "quality.sqlite") as con:
        if a.command == "demo":
            dates = generate(a.workdir / "snapshots")
            for day in dates:
                checks = run(con, a.workdir / "snapshots" / day.isoformat(), load_rules(a.rules), day)
                print(day, sum(c.status == "PASS" for c in checks), "passed;", sum(c.status == "FAIL" for c in checks), "failed;", sum(c.status == "SKIP" for c in checks), "skipped")
        elif a.command == "run":
            checks = run(con, a.snapshot, load_rules(a.rules), a.date)
            for c in checks:
                print(f"{c.status:4} {c.table_name}.{c.rule} — {c.detail}")
            for c in checks:
                if c.status == "FAIL":
                    print(f"ALERT: {c.table_name}.{c.rule}")
            if a.fail_on_incident and any(c.status == "FAIL" for c in checks):
                export(con, a.workdir / "report")
                return 2
        print(export(con, a.workdir / "report"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
