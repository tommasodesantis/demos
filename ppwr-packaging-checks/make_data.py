"""Writes packaging.csv: 48 synthetic packaging items with a few planted data problems."""
import csv
import random
from pathlib import Path

rng = random.Random(11)
TYPES = {  # packaging_type: (materials, typical weight g)
    "contact_sensitive_pet": (["PET"], 22), "contact_sensitive_other": (["PP", "HDPE"], 14),
    "beverage_bottle_single_use": (["PET"], 28), "other_plastic": (["LDPE film", "HDPE", "PP"], 9),
    "non_plastic": (["paper", "glass", "aluminium"], 60)}
rows = []
for i in range(48):
    t = rng.choice(list(TYPES))
    mats, w = TYPES[t]
    plastic = t != "non_plastic"
    rows.append(dict(sku=f"SKU{1000 + i}", packaging_type=t, material=rng.choice(mats),
                     weight_g=round(rng.gauss(w, w * 0.12), 1),
                     recycled_content_pct=round(rng.uniform(5, 55), 0) if plastic else 0,
                     plastic_share_pct=100 if plastic else 0,
                     recyclability_grade=rng.choice(list("AABBBCCD") if plastic else list("AAB")),
                     units_per_year=rng.randrange(20_000, 900_000, 5000)))
rows[3]["recycled_content_pct"] = ""            # missing value
rows[9]["recycled_content_pct"] = 140           # impossible value
rows[14]["weight_g"] = 410.0                    # weight outlier for its material
rows[20]["sku"] = rows[19]["sku"]               # duplicate SKU
rows[27]["recyclability_grade"] = ""            # grade not evidenced
rows[33].update(packaging_type="other_plastic", material="paper", plastic_share_pct=3)  # under the 5% plastic carve-out
out = Path(__file__).parent / "packaging.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("wrote", out.name, len(rows), "rows")
