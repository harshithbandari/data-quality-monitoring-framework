# Data Quality Monitoring Framework with AI Assist

A reproducible warehouse-quality engineering project using Python, SQLite and native Great Expectations validation on synthetic retail snapshots. It detects missing columns, empty or missing snapshots, nulls, duplicate keys, invalid amounts, stale records, and volume drops. Results are persisted in a run table, exported to CSV, and visualized in an offline report. Power BI source data and measures are included.

**Demo scope:** synthetic data, local execution, and native GX Core 1.25.0 tested. Power BI Desktop report and actual Claude review remain follow-up steps; no real company or production data was used.

## Architecture

```mermaid
flowchart LR
  A[Daily CSV snapshots] --> B[Profile and validate]
  C[JSON rules] --> B
  B --> D[(SQLite run results)]
  D --> E[Historical quality baseline]
  E --> B
  D --> F[CSV exports]
  F --> G[Power BI build recipe]
  D --> H[Offline HTML dashboard]
  A --> I[Native Great Expectations]
  C --> I
  I --> J[Static validation JSON]
  K[AI review prompt] --> L[Human-reviewed rule proposals]
  L -. approved changes only .-> C
```

## Quick start

Requires Python 3.12; core demo uses only the standard library.

```bash
python -m dq demo
python -m unittest discover -s tests -v
```

Open `artifacts/report/dashboard.html` in a browser. The demo uses a fixed eight-day input to make results reproducible. See [example dashboard](examples/dashboard.html), [check results](examples/check_results.csv), and [quality results](examples/gx_incidents.json).

### Native Great Expectations validation

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-gx.txt
python -m dq.gx_validate --snapshot artifacts/snapshots/2026-12-21 --output artifacts/report/gx_incidents.json
python -m unittest discover -s tests -v
```

The core monitor handles date-aware freshness and a rolling quality-passing historical volume baseline. GX runs a complementary suite of real data-frame expectations for required columns, null limits, key uniqueness and numeric ranges. Both engines are tested on the same snapshots; the GX output is a separate JSON report, not falsely merged into the core result table. GX validates numeric ranges on parsed numeric data; the core covers all nonnumeric values. Reference: [GX Core dataframes](https://docs.greatexpectations.io/docs/core/connect_to_data/dataframes/).

### Monitor a daily file

Place `orders.csv` and `customers.csv` in a dated snapshot directory. The input schema is specified in `rules.json`. 

```bash
python -m dq run --date 2026-12-21 --snapshot artifacts/snapshots/2026-12-21 --fail-on-incident
```

The exit status is 2 when any check fails, suitable for an orchestrator or CI alert; stdout prints rule-level alerts. No email or external webhook is sent. Use the [runbook](docs/incident-runbook.md) to connect the result to triage. Schedule the command with your scheduler daily using a snapshot directory and date supplied by the upstream job. Rerunning the same day/table replaces prior results with a transaction; failing historical snapshots are excluded from the median baseline, and insufficient history yields SKIP rather than a misleading pass.

### Verified example

| Evidence | Measured result |
|---|---:|
| Dates monitored | 8 |
| Core check results | 144 |
| Final snapshot core passes | 13 |
| Final snapshot core failures | 5 |
| Final snapshot core pass rate (evaluated) | 72.22% |
| Native GX rules / failures on incident day | 17 / 3 |
| Unit and integration tests | 9 passed (including GX) |

The final orders snapshot deliberately contains missing customer IDs, one duplicate key, a negative amount, outdated timestamps, and a volume drop. All five classes were detected; customers remained healthy. The incident day's 40 orders are compared with the median of quality-passing prior snapshots. These figures are synthetic demonstration results, not metrics from a real company.

| Dataset | Grain | Key |
|---|---|---|
| orders | Order per daily snapshot | order_id |
| customers | Customer per daily snapshot | customer_id |
| checks | Daily table/rule | run_date + table_name + rule |
| profiles | Daily table | run_date + table_name |

### Power BI and AI workflow

- [Power BI build guide](powerbi/README.md) and [DAX measures](powerbi/measures.dax) recreate the dashboard using the CSV exports. A native PBIX still needs to be built and verified in Power BI Desktop.
- [Incident runbook](docs/incident-runbook.md) explains investigation and remediation.
- [Claude Code review prompt](docs/claude-review-prompt.md) and [review log template](docs/ai-review-log.md) support genuine AI-assisted rule development and human approval. No Claude responses or manual review decisions have been invented.

### Limitations

Single-file daily batch demo; SQLite is not a high-throughput warehouse monitoring store. A dedicated scheduler, immutable history, authenticated notifications, production-specific freshness time zones and data contracts would be next steps. Rules are explicit and conservative, not self-modifying.

To prepare aggregate-only input for independent AI review (without exposing row values), run:
```bash
python -m dq.profile --snapshot artifacts/snapshots/2026-12-21 --output examples/table_profile.json
```
