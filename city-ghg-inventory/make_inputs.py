"""Writes activity.csv and factors.csv for a made-up city, 'Exampleton'. All numbers are invented or placeholders."""
import csv
from pathlib import Path

here = Path(__file__).parent
# sector_ref follows GPC BASIC numbering: I.1.1 residential buildings, I.2.1 commercial buildings, II.1.1 on-road transport
activity = [  # id, sector_ref, sector, fuel, amount, unit, source, data_quality
    ("A1", "I.1.1", "Residential buildings", "natural_gas", 2100.0, "TJ", "synthetic utility sales table", "M"),
    ("A2", "I.1.2", "Residential buildings", "electricity", 610.0, "GWh", "synthetic utility sales table", "M"),
    ("A3", "I.2.1", "Commercial buildings", "natural_gas", 900.0, "TJ", "synthetic utility sales table", "M"),
    ("A4", "I.2.2", "Commercial buildings", "electricity", 780.0, "GWh", "synthetic utility sales table", "M"),
    ("A5", "II.1.1", "On-road transport", "motor_gasoline", 1450.0, "TJ", "synthetic fuel sales, adjusted by share inside city", "L"),
    ("A6", "II.1.1", "On-road transport", "diesel", 1900.0, "TJ", "synthetic fuel sales, adjusted by share inside city", "L"),
]
factors = [  # fuel, value, unit, source
    ("natural_gas", 56100, "kg CO2/TJ", "IPCC 2006 Guidelines Vol. 2 Ch. 2 Table 2.2 default"),
    ("motor_gasoline", 69300, "kg CO2/TJ", "IPCC 2006 Guidelines Vol. 2 Ch. 2 Table 2.2 default"),
    ("diesel", 74100, "kg CO2/TJ", "IPCC 2006 Guidelines Vol. 2 Ch. 2 Table 2.2 default (gas/diesel oil)"),
    ("electricity", 250, "kg CO2/MWh", "PLACEHOLDER: replace with the national grid factor for the inventory year"),
]
for name, header, rows in (("activity.csv", "id,sector_ref,sector,fuel,amount,unit,source,data_quality", activity),
                           ("factors.csv", "fuel,value,unit,source", factors)):
    with open(here / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header.split(","))
        w.writerows(rows)
print("wrote activity.csv and factors.csv")
