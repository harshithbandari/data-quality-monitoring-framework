from __future__ import annotations

import csv
import json
import math
import sqlite3
import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from collections import Counter


@dataclass(frozen=True)
class Check:
    table_name: str
    rule: str
    status: str
    observed: float | None
    threshold: float | None
    detail: str

    @classmethod
    def flag(cls, table, rule, ok, observed, threshold, detail):
        return cls(table, rule, "PASS" if ok else "FAIL", observed, threshold, detail)


SCHEMA = """
CREATE TABLE IF NOT EXISTS checks (
  run_date TEXT NOT NULL, table_name TEXT NOT NULL, rule TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('PASS','FAIL','SKIP')),
  observed REAL, threshold REAL, detail TEXT NOT NULL,
  PRIMARY KEY (run_date, table_name, rule)
);
CREATE TABLE IF NOT EXISTS profiles (
  run_date TEXT NOT NULL, table_name TEXT NOT NULL,
  row_count INTEGER NOT NULL, PRIMARY KEY (run_date, table_name)
);
"""


def connect(database: Path) -> sqlite3.Connection:
    database.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(database)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def null(value) -> bool:
    return value is None or not str(value).strip()


def finite(value) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError):
        return None


def evaluate(con, table, path, cfg, as_of: date) -> tuple[int | None, list[Check]]:
    if not path.is_file():
        return None, [Check.flag(table, "source_exists", False, 0, 1, "Snapshot is missing")]
    try:
        with path.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream, strict=True)
            columns = reader.fieldnames or []
            rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as exc:
        return None, [Check.flag(table, "source_readable", False, 0, 1, str(exc))]
    missing = set(cfg["required_columns"]) - set(columns)
    malformed = sum(None in row or any(v is None for v in row.values()) for row in rows)
    if missing or malformed or len(columns) != len(set(columns)):
        return None, [Check.flag(table, "schema", False, len(missing) + malformed, 0,
                                 f"Missing columns: {sorted(missing)}; malformed rows: {malformed}; duplicate headers: {len(columns) != len(set(columns))}")]
    n = len(rows)
    checks = [Check.flag(table, "schema", True, 0, 0, "Required columns present"),
              Check.flag(table, "not_empty", n > 0, n, 1, "Snapshot rows")]
    for col, limit in cfg["null_limits"].items():
        rate = sum(null(row[col]) for row in rows) / n if n else 0
        checks.append(Check.flag(table, f"null_rate:{col}", rate <= limit, rate, limit, "Fraction of null or blank values"))
    keys = [tuple(row[k].strip() for k in cfg["primary_key"]) for row in rows]
    duplicates = sum(count - 1 for count in Counter(keys).values() if count > 1)
    checks.append(Check.flag(table, "duplicate_keys", duplicates == 0, duplicates, 0,
                             "Duplicate primary-key rows beyond first occurrence"))
    for col, bounds in cfg["ranges"].items():
        invalid = sum((v := finite(row[col])) is None or not bounds["min"] <= v <= bounds["max"] for row in rows)
        checks.append(Check.flag(table, f"value_range:{col}", invalid == 0, invalid, 0,
                                 f"Values must be numeric in [{bounds['min']}, {bounds['max']}]"))
    f = cfg["freshness"]
    timestamps, invalid = [], 0
    for row in rows:
        try:
            timestamps.append(date.fromisoformat(row[f["column"]]))
        except (ValueError, TypeError):
            invalid += 1
    age = (as_of - max(timestamps)).days if timestamps else None
    future = any(t > as_of for t in timestamps)
    checks.append(Check.flag(table, "freshness", age is not None and 0 <= age <= f["max_age_days"] and not invalid and not future,
                             age, f["max_age_days"], f"Age in days of latest record; invalid timestamps: {invalid}; future timestamps: {future}"))
    v = cfg["volume"]
    history = con.execute("""
        SELECT p.row_count FROM profiles p
        WHERE p.table_name=? AND p.run_date>=? AND p.run_date<?
          AND NOT EXISTS (SELECT 1 FROM checks c WHERE c.table_name=p.table_name
            AND c.run_date=p.run_date AND c.status='FAIL')
        ORDER BY p.run_date DESC
        """, (table, (as_of - timedelta(days=v["lookback_days"])).isoformat(), as_of.isoformat())).fetchall()
    if len(history) < v["min_history"]:
        checks.append(Check(table, "volume_drop", "SKIP", n, None, f"Warm-up: {len(history)} valid prior snapshots; need {v['min_history']}"))
    else:
        baseline = statistics.median(r[0] for r in history)
        minimum = baseline * v["min_ratio"]
        checks.append(Check.flag(table, "volume_drop", n >= minimum, n, minimum,
                                 f"Median of {len(history)} quality-passing prior daily snapshots: {baseline:g}"))
    return n, checks


def run(con: sqlite3.Connection, snapshot: Path, rules: dict, as_of: date) -> list[Check]:
    result = []
    day = as_of.isoformat()
    with con:
        for table, config in rules["tables"].items():
            count, checks = evaluate(con, table, snapshot / f"{table}.csv", config, as_of)
            con.execute("DELETE FROM checks WHERE run_date=? AND table_name=?", (day, table))
            con.execute("DELETE FROM profiles WHERE run_date=? AND table_name=?", (day, table))
            if count is not None:
                con.execute("INSERT INTO profiles VALUES (?, ?, ?)", (day, table, count))
            con.executemany("INSERT INTO checks VALUES (?, ?, ?, ?, ?, ?, ?)",
                            [(day, c.table_name, c.rule, c.status, c.observed, c.threshold, c.detail) for c in checks])
            result.extend(checks)
    return result


def load_rules(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
