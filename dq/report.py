from __future__ import annotations
from pathlib import Path
from html import escape
from collections import Counter
import csv
import sqlite3


def export(con: sqlite3.Connection, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rows = con.execute("SELECT * FROM checks ORDER BY run_date, table_name, rule").fetchall()
    profiles = con.execute("SELECT * FROM profiles ORDER BY run_date, table_name").fetchall()
    for fn, data, cols in (
        ("check_results.csv", rows, ["run_date","table_name","rule","status","observed","threshold","detail"]),
        ("table_profiles.csv", profiles, ["run_date","table_name","row_count"]),
    ):
        with (out / fn).open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(cols)
            writer.writerows([tuple(r) for r in data])
    days = sorted({r["run_date"] for r in rows})
    latest = [r for r in rows if days and r["run_date"] == days[-1]]
    totals = Counter(r["status"] for r in latest)
    failures = [r for r in latest if r["status"] == "FAIL"]
    history = ""
    for day in days:
        by_status = Counter(r["status"] for r in rows if r["run_date"] == day)
        total = sum(by_status.values())
        segments = "".join(f'<span class="{s.lower()}" style="width:{by_status[s]/total*100:.2f}%"></span>' for s in ["PASS","FAIL","SKIP"])
        history += f'<div class="trend"><span>{day}</span><div class="track" aria-label="{by_status["PASS"]} pass, {by_status["FAIL"]} fail, {by_status["SKIP"]} skipped">{segments}</div><span>{by_status["FAIL"]} failed</span></div>'
    display = lambda x: "—" if x is None else (f"{x:g}" if isinstance(x, float) else str(x))
    cells = "".join("<tr>"+"".join(f"<td>{escape(display(r[k]))}</td>" for k in ["table_name","rule","observed","threshold","detail"])+"</tr>" for r in failures)
    if not cells:
        cells = '<tr><td colspan="5">No failed checks for the latest monitored run.</td></tr>'
    total = sum(totals.values())
    rate = f'{totals["PASS"]/(totals["PASS"]+totals["FAIL"]):.0%}' if totals["PASS"]+totals["FAIL"] else "—"
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Warehouse data quality</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f3f6fa;font:15px system-ui;color:#17283b}}main{{max-width:1120px;margin:auto;padding:32px 22px}}h1{{font-size:32px;margin:0}}h2{{font-size:19px;margin:0 0 18px}}p{{color:#58697c}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:16px;margin:25px 0}}.card,section{{background:white;border:1px solid #dde4ec;border-radius:12px;padding:20px}}.card strong{{display:block;font-size:32px;margin:8px 0}}.label{{font-size:13px;color:#526477}}section{{margin:20px 0;overflow:auto}}.trend{{display:grid;grid-template-columns:112px 1fr 70px;align-items:center;gap:10px;margin:11px 0;font-size:13px}}.track{{display:flex;background:#e7edf4;border-radius:7px;overflow:hidden;height:15px}}.pass{{background:#278063}}.fail{{background:#c34b49}}.skip{{background:#b3c2cf}}.legend{{display:flex;gap:18px;font-size:13px}}.legend i{{display:inline-block;width:10px;height:10px;margin-right:6px;border-radius:2px}}table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.6}}td,th{{padding:10px;border-bottom:1px solid #e2e9f0;vertical-align:top;text-align:left}}th{{color:#53677c}}.alert{{color:#a53437}}.note{{font-size:12px;color:#58697c}}@media(max-width:550px){{.trend{{grid-template-columns:88px 1fr 60px}}main{{padding:18px 12px}}}}
    </style></head><body><main><h1>Warehouse data quality</h1><p>Latest snapshot: {days[-1] if days else "No runs"} · Synthetic demonstration</p>
    <div class="grid"><div class="card"><span class="label">Checks executed or skipped</span><strong>{total}</strong></div><div class="card"><span class="label">Pass rate · evaluated</span><strong>{rate}</strong></div><div class="card"><span class="label">Failed checks</span><strong class="alert">{totals["FAIL"]}</strong></div><div class="card"><span class="label">Skipped</span><strong>{totals["SKIP"]}</strong></div></div>
    <section><h2>Daily quality checks</h2><div class="legend"><span><i class="pass"></i>Pass</span><span><i class="fail"></i>Fail</span><span><i class="skip"></i>Skip</span></div>{history}</section>
    <section><h2>Incidents · latest snapshot</h2><table><thead><tr><th>Table</th><th>Rule</th><th>Observed</th><th>Threshold</th><th>Detail</th></tr></thead><tbody>{cells}</tbody></table><p class="note">Null-rate observations use fractions. Freshness is measured in days. Volume is measured in rows. Skipped warm-up checks are excluded from pass rate.</p></section></main></body></html>"""
    (out / "dashboard.html").write_text(html, encoding="utf-8")
    return {"days": len(days), "checks": len(rows), "latest": dict(totals)}
