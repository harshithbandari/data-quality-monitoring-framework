"""Optional native Great Expectations validation of a warehouse CSV snapshot.

This is a complementary engine for static schema/null/uniqueness/range rules;
the custom historical monitor owns freshness and volume baselines.
"""
import argparse
import os
import json
from pathlib import Path


def validate(snapshot: Path, rules: dict) -> list[dict]:
    os.environ.setdefault("GX_ANALYTICS_ENABLED", "false")
    import great_expectations as gx
    import pandas as pd

    context = gx.get_context(mode="ephemeral")
    datasource = context.data_sources.add_pandas(name="warehouse")
    records = []
    for table, config in rules["tables"].items():
        df = pd.read_csv(snapshot / f"{table}.csv", dtype=str, keep_default_na=False)
        # Normalize whitespace-only strings consistently with the core monitor.
        df = df.apply(lambda col: col.str.strip().replace("", pd.NA))
        for col in config["ranges"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        asset = datasource.add_dataframe_asset(name=table)
        definition = asset.add_batch_definition_whole_dataframe("snapshot")
        suite = gx.ExpectationSuite(name=f"{table}_suite")
        suite = context.suites.add(suite)
        for col in config["required_columns"]:
            suite.add_expectation(gx.expectations.ExpectColumnToExist(column=col))
        for col, limit in config["null_limits"].items():
            suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column=col, mostly=1-limit))
        if len(config["primary_key"]) == 1:
            suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column=config["primary_key"][0]))
        else:
            suite.add_expectation(gx.expectations.ExpectCompoundColumnsToBeUnique(column_list=config["primary_key"], ignore_row_if="never"))
        for col, bounds in config["ranges"].items():
            suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column=col, min_value=bounds["min"], max_value=bounds["max"]))
        validation = context.validation_definitions.add(gx.ValidationDefinition(name=f"{table}_validation", data=definition, suite=suite))
        result = validation.run(batch_parameters={"dataframe": df}, result_format="BOOLEAN_ONLY")
        for check in result.results:
            conf = check.expectation_config
            # Only persist metadata and status; no unexpected raw values or PII.
            records.append({
                "table_name": table,
                "expectation": conf.type,
                "column": conf.kwargs.get("column") or conf.kwargs.get("column_list"),
                "passed": bool(check.success)
            })
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--rules", default=Path("rules.json"), type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    records = validate(args.snapshot, json.loads(args.rules.read_text()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, indent=2) + "\n")
    print(f"{len(records)} native Great Expectations rules; {sum(not r['passed'] for r in records)} failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
