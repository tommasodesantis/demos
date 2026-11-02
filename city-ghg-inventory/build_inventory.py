"""City GHG inventory (GPC BASIC: stationary energy and on-road transport) from activity data and factors.

Every output row carries its activity source, factor source, method and data quality. The pipeline fails loudly
when a factor is missing or a unit does not match. SQLite stands in for PostgreSQL; the SQL is plain.
CO2 only: CH4 and N2O are not covered (see README). Synthetic data. Run: python build_inventory.py
"""
import csv
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent
UNIT_TO_BASE = {("TJ", "kg CO2/TJ"): 1e0, ("GWh", "kg CO2/MWh"): 1e3}  # activity unit x factor unit -> kg per unit amount

SCHEMA = """
CREATE TABLE activity(id TEXT PRIMARY KEY, sector_ref TEXT, sector TEXT, fuel TEXT, amount REAL, unit TEXT, source TEXT, data_quality TEXT);
CREATE TABLE factor(fuel TEXT PRIMARY KEY, value REAL, unit TEXT, source TEXT);
CREATE VIEW inventory AS
SELECT a.id, a.sector_ref, a.sector, a.fuel, a.amount, a.unit, f.value AS factor, f.unit AS factor_unit,
       a.amount * f.value AS kg_co2_raw, a.source AS activity_source, f.source AS factor_source, a.data_quality
FROM activity a LEFT JOIN factor f USING(fuel);
"""


def load(db, name, table):
    rows = list(csv.DictReader(open(HERE / name, encoding="utf-8")))
    cols = list(rows[0])
    db.executemany(f"INSERT INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", [tuple(r[c] for c in cols) for r in rows])


def build():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    load(db, "activity.csv", "activity")
    load(db, "factors.csv", "factor")
    rows = db.execute("SELECT * FROM inventory ORDER BY sector_ref, id").fetchall()
    cols = [c[0] for c in db.execute("SELECT * FROM inventory").description]
    out = []
    for r in rows:
        d = dict(zip(cols, r))
        if d["factor"] is None:
            raise SystemExit(f"no emission factor for {d['fuel']} (activity {d['id']})")
        k = UNIT_TO_BASE.get((d["unit"], d["factor_unit"]))
        if k is None:
            raise SystemExit(f"unit mismatch for {d['id']}: {d['unit']} vs {d['factor_unit']}")
        d["t_co2"] = round(d["amount"] * float(d["factor"]) * k / 1000, 1)  # kg to tonnes
        d["method"] = "activity x factor, GPC BASIC, CO2 only"
        out.append(d)
    return out


def check(rows):
    by_sector = {}
    for r in rows:
        by_sector[r["sector"]] = by_sector.get(r["sector"], 0) + r["t_co2"]
    assert abs(sum(by_sector.values()) - sum(r["t_co2"] for r in rows)) < 0.5  # sector totals tie to the city total
    # one hand-checked line: 2,100 TJ x 56,100 kg/TJ = 117,810 t CO2
    assert [r["t_co2"] for r in rows if r["id"] == "A1"] == [117810.0]
    return by_sector


def main():
    rows = build()
    by_sector = check(rows)
    keep = ["id", "sector_ref", "sector", "fuel", "amount", "unit", "factor", "factor_unit", "t_co2", "method",
            "activity_source", "factor_source", "data_quality"]
    with open(HERE / "inventory.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keep, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    total = sum(by_sector.values())
    lines = ["# Exampleton GHG inventory, CO2 only (synthetic)", "", "| GPC ref | Sector | Fuel | t CO2 | Activity source | Factor source | Quality |",
             "| --- | --- | --- | ---: | --- | --- | --- |"]
    lines += [f"| {r['sector_ref']} | {r['sector']} | {r['fuel']} | {r['t_co2']:,.0f} | {r['activity_source']} | {r['factor_source']} | {r['data_quality']} |" for r in rows]
    lines += ["", "| Sector | t CO2 | Share |", "| --- | ---: | ---: |"]
    lines += [f"| {k} | {v:,.0f} | {v / total:.0%} |" for k, v in sorted(by_sector.items(), key=lambda kv: -kv[1])]
    lines += [f"| **City total** | **{total:,.0f}** | 100% |"]
    (HERE / "inventory.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
