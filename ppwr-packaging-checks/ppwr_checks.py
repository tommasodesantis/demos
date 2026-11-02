"""Packaging data checks against PPWR-style targets, with an audit trail. Synthetic data.

The thresholds in TARGETS are ILLUSTRATIVE. They follow secondary summaries of Regulation (EU) 2025/40 Art. 7
(minimum recycled content in plastic packaging, 2030 and 2040) and Art. 6 (recyclability grades A to C; below C
is not allowed from 2030). The start dates may move with delegated acts. Check the Official Journal text
before any client use. Run: python ppwr_checks.py   (needs pandas)
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
TARGETS = {  # packaging_type: (minimum recycled content % in 2030, in 2040)
    "contact_sensitive_pet": (30, 50), "contact_sensitive_other": (10, 25),
    "beverage_bottle_single_use": (30, 65), "other_plastic": (35, 65)}
GRADES_OK = {"A", "B", "C"}
PLASTIC_CARVE_OUT = 5  # % plastic by weight of the unit; below it Art. 7 does not apply (assumption A4)
ASSUMPTIONS = [
    "A1  Art. 7 is assessed as an average per packaging type, per plant, per year. The data has no plant field, so one plant is assumed.",
    "A2  Missing recycled content is unknown, not zero: those items are left out of the average and their tonnage is reported.",
    "A3  The data does not say post-consumer or post-industrial recyclate. All of it is treated as post-consumer, which is generous; ask the supplier.",
    "A4  Packaging with under 5% plastic by weight is outside Art. 7 and is not tested.",
    "A5  A missing recyclability grade is treated as not evidenced, so the item is flagged."]


def clean(df):
    d = df.copy()
    d["issues"] = ""
    add = lambda mask, msg: d.__setitem__("issues", d["issues"].where(~mask, d["issues"] + msg + "; "))
    add(d.sku.duplicated(keep=False), "duplicate SKU")
    add(d.recycled_content_pct.isna(), "recycled content missing (A2)")
    add((d.recycled_content_pct < 0) | (d.recycled_content_pct > 100), "recycled content outside 0-100")
    add(d.weight_g <= 0, "weight not positive")
    med = d.groupby("material").weight_g.transform("median")
    mad = (d.weight_g - med).abs().groupby(d.material).transform("median")
    add(((d.weight_g - med).abs() > 3.5 * 1.4826 * mad.clip(lower=0.5)), "weight outlier for material")
    add(~d.recyclability_grade.isin(list("ABCDE")), "grade not evidenced (A5)")
    return d


def average_by_type(d):
    """Tonnage-weighted recycled content per type, using only rows with valid data (A1, A2)."""
    d = d.assign(tonnes=d.weight_g * d.units_per_year / 1e6)
    plastic = d[d.packaging_type.isin(TARGETS) & (d.plastic_share_pct >= PLASTIC_CARVE_OUT)]
    ok = plastic[plastic.recycled_content_pct.between(0, 100)]
    rows = []
    for t, (t30, t40) in TARGETS.items():
        g, a = ok[ok.packaging_type == t], plastic[plastic.packaging_type == t]
        tonnes = g.tonnes.sum()
        avg = (g.recycled_content_pct * g.tonnes).sum() / tonnes if tonnes else float("nan")
        rows.append(dict(packaging_type=t, items=len(a), tonnes=round(a.tonnes.sum(), 2),
                         tonnes_without_valid_data=round(a.tonnes.sum() - tonnes, 2), avg_recycled_pct=round(avg, 1),
                         target_2030=t30, gap_2030_pp=round(avg - t30, 1), target_2040=t40, gap_2040_pp=round(avg - t40, 1),
                         recycled_tonnes_to_add_for_2030=round(max(t30 - avg, 0) * tonnes / 100, 2)))
    return pd.DataFrame(rows)


def grade_flags(d):
    plastic = d[d.packaging_type.isin(TARGETS)]
    return plastic[~plastic.recyclability_grade.isin(GRADES_OK)][["sku", "packaging_type", "recyclability_grade"]]


def selfcheck():
    t = pd.DataFrame(dict(sku=["a", "b"], packaging_type="other_plastic", material="HDPE", weight_g=100.0,
                          recycled_content_pct=[20.0, 50.0], plastic_share_pct=100, recyclability_grade="B",
                          units_per_year=1_000_000))
    r = average_by_type(clean(t)).set_index("packaging_type").loc["other_plastic"]
    assert r.avg_recycled_pct == 35.0 and r.gap_2030_pp == 0.0       # 100 t at 20% and 100 t at 50% average 35%


def main():
    selfcheck()
    d = clean(pd.read_csv(HERE / "packaging.csv"))
    d.to_csv(HERE / "items_checked.csv", index=False)
    avg, grades = average_by_type(d), grade_flags(d)
    issues = d[d.issues != ""][["sku", "packaging_type", "issues"]]
    exempt = d[d.packaging_type.isin(TARGETS) & (d.plastic_share_pct < PLASTIC_CARVE_OUT)][["sku", "material", "plastic_share_pct"]]
    md = ["# PPWR-style packaging check (synthetic data)", "",
          "Thresholds are illustrative; see the header of `ppwr_checks.py`.", "",
          "## Recycled content by packaging type (tonnage-weighted)", "", avg.to_markdown(index=False), "",
          f"## Items without an acceptable recyclability grade ({len(grades)})", "", grades.to_markdown(index=False), "",
          f"## Data issues ({len(issues)} items)", "", issues.to_markdown(index=False), "",
          f"## Left out of the recycled-content test by the 5% plastic rule, A4 ({len(exempt)})", "", exempt.to_markdown(index=False), "",
          "## Assumptions", ""] + [f"- {a}" for a in ASSUMPTIONS]
    (HERE / "summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
