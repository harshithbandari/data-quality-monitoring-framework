"""Export privacy-preserving table profiles for review prompts (no row values)."""
import argparse
import csv
import json
import statistics
from collections import Counter
from datetime import date
from pathlib import Path
from dq.monitor import finite, null


def profile(snapshot: Path, rules: dict) -> dict:
    output = {}
    for table, cfg in rules["tables"].items():
        with (snapshot / f"{table}.csv").open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            columns = reader.fieldnames or []
        n = len(rows)
        info = {"row_count": n, "columns": {}, "duplicate_key_rows": 0}
        keys = [tuple(r[k] for k in cfg["primary_key"]) for r in rows]
        info["duplicate_key_rows"] = sum(x-1 for x in Counter(keys).values() if x > 1)
        for col in columns:
            values = [r[col] for r in rows]
            field = {"null_count": sum(null(v) for v in values),
                     "distinct_non_null_count": len({v for v in values if not null(v)})}
            if col in cfg["ranges"]:
                nums = [x for value in values if (x := finite(value)) is not None]
                field["numeric_profile"] = {"parsed_count": len(nums), "min": min(nums, default=None),
                                            "max": max(nums, default=None),
                                            "median": statistics.median(nums) if nums else None}
            if col == cfg["freshness"]["column"]:
                times = []
                for value in values:
                    try:
                        times.append(date.fromisoformat(value))
                    except (ValueError, TypeError):
                        pass
                field["valid_date_count"] = len(times)
                field["latest_date"] = max(times).isoformat() if times else None
            info["columns"][col] = field
        output[table] = info
    return output


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--rules", type=Path, default=Path("rules.json"))
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    a.output.parent.mkdir(exist_ok=True, parents=True)
    result = profile(a.snapshot, json.loads(a.rules.read_text()))
    a.output.write_text(json.dumps(result, indent=2)+"\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
