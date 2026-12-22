# Power BI Desktop report build recipe

This repository contains a tested offline HTML dashboard and Power BI-ready CSV exports and DAX. A Power BI PBIX has **not** been authored or validated here; Power BI Desktop on Windows is required to finish the native report.

1. Run `python -m dq demo`; use **Get data → Text/CSV** to import `artifacts/report/check_results.csv` as **CheckResults** and `table_profiles.csv` as **TableProfiles**.
2. Set run_date to Date, observed and threshold to Decimal, row_count to Whole Number. Keep status/rule/table_name/detail as Text.
3. Add a Date dimension `Calendar = CALENDAR(MIN(CheckResults[run_date]),MAX(CheckResults[run_date]))`. Create one-to-many single-direction links Calendar[Date] → both tables' run_date. Optional Table dimension uses distinct table names and the same relationship shape.
4. Add the measures in [measures.dax](measures.dax). Make the slicers single-date or use the latest snapshot date by default.
5. Build the report: cards for checks/pass rate/failures/skipped, stacked columns of daily PASS/FAIL/SKIP (axis Calendar[Date]), incident table filtered to FAIL, and row-count line chart split by table.
6. Validate latest day 2026-12-21: 18 total checks, 13 pass, 5 fail, 0 skip; 72.22% pass rate; Orders 40, Customers 30.
7. Save as PBIX on Windows, refresh, and capture a genuine screenshot. Do not claim the native dashboard has been built before this step.
