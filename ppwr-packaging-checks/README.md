# Packaging data checks with an audit trail (PPWR-style)

A demo of the analytical core of a packaging-compliance project: take a client's packaging list, find the data problems, test recycled content and recyclability against regulatory targets, and keep every assumption visible. **The data is synthetic. The thresholds are illustrative**: they follow secondary summaries of Regulation (EU) 2025/40 (Art. 7 recycled content for 2030 and 2040, Art. 6 recyclability grades A to C) and must be checked against the Official Journal text before any client use. Dates may also move with the delegated acts.

```
python make_data.py      # 48 synthetic items with six planted problems
python ppwr_checks.py    # self-check, then items_checked.csv and summary.md
```

## What the run shows
- Recycled content is tested as a tonnage-weighted average per packaging type, because Art. 7 works on averages per type, per plant, per year, not item by item. Contact-sensitive PET averages 30.6% against 30% for 2030 (passes by 0.6 points, but 19.6 t have no valid data). Other plastic averages 25.3% against 35% and would need about 1.3 t more recycled material on the tonnage with valid data.
- Three plastic items have no acceptable recyclability grade (two at D, one not evidenced).
- Seven items have data problems: a missing value, a 140% recycled content, two weight outliers, a duplicate SKU and a missing grade. One item is left out by the 5% plastic rule.
- `summary.md` lists five numbered assumptions (one plant, missing is unknown not zero, all recyclate treated as post-consumer, the 5% rule, missing grade means not evidenced). Each result can be traced to a rule, a row and an assumption.

## Where it stops
- No plant field, so one plant is assumed. No post-consumer split in the input.
- No fees: EPR fee schedules differ by country and are not modelled.
