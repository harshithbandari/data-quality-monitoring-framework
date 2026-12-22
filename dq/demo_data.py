from datetime import date, timedelta
from pathlib import Path
import csv


def generate(root: Path, start: date = date(2026, 12, 14), days: int = 8) -> list[date]:
    """Build baseline data and a deliberately defective final snapshot."""
    dates = [start + timedelta(days=i) for i in range(days)]
    for i, day in enumerate(dates):
        folder = root / day.isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        incident = i == days - 1
        orders = [
            {"order_id": f"O{i:02d}-{j:03d}", "customer_id": f"C{j % 30:03d}",
             "total_amount": f"{12.50 + j * 2.75:.2f}", "updated_at": day.isoformat()}
            for j in range(40 if incident else 100 + (i % 3) * 3)
        ]
        if incident:
            orders[1]["customer_id"] = ""
            orders[2]["customer_id"] = ""
            orders[3]["order_id"] = orders[0]["order_id"]
            orders[4]["total_amount"] = "-20"
            for row in orders:
                row["updated_at"] = (day - timedelta(days=3)).isoformat()
        customers = [{"customer_id": f"C{j:03d}", "segment": ["Business", "Individual"][j % 2],
                      "updated_at": day.isoformat()} for j in range(30)]
        for name, rows in [("orders", orders), ("customers", customers)]:
            with (folder / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    return dates
