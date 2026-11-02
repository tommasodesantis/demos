# PPWR-style packaging check (synthetic data)

Thresholds are illustrative; see the header of `ppwr_checks.py`.

## Recycled content by packaging type (tonnage-weighted)

| packaging_type             |   items |   tonnes |   tonnes_without_valid_data |   avg_recycled_pct |   target_2030 |   gap_2030_pp |   target_2040 |   gap_2040_pp |   recycled_tonnes_to_add_for_2030 |
|:---------------------------|--------:|---------:|----------------------------:|-------------------:|--------------:|--------------:|--------------:|--------------:|----------------------------------:|
| contact_sensitive_pet      |      12 |   129.03 |                        19.6 |               30.6 |            30 |           0.6 |            50 |         -19.4 |                              0    |
| contact_sensitive_other    |      13 |   293.75 |                         0   |               38.9 |            10 |          28.9 |            25 |          13.9 |                              0    |
| beverage_bottle_single_use |       8 |   111.24 |                         0   |               32.2 |            30 |           2.2 |            65 |         -32.8 |                              0    |
| other_plastic              |       7 |    20.57 |                         7.5 |               25.3 |            35 |          -9.7 |            65 |         -39.7 |                              1.27 |

## Items without an acceptable recyclability grade (3)

| sku     | packaging_type          | recyclability_grade   |
|:--------|:------------------------|:----------------------|
| SKU1013 | contact_sensitive_other | D                     |
| SKU1027 | contact_sensitive_pet   | nan                   |
| SKU1042 | other_plastic           | D                     |

## Data issues (7 items)

| sku     | packaging_type          | issues                          |
|:--------|:------------------------|:--------------------------------|
| SKU1003 | other_plastic           | recycled content missing (A2);  |
| SKU1009 | contact_sensitive_pet   | recycled content outside 0-100; |
| SKU1014 | contact_sensitive_other | weight outlier for material;    |
| SKU1019 | non_plastic             | duplicate SKU;                  |
| SKU1019 | other_plastic           | duplicate SKU;                  |
| SKU1027 | contact_sensitive_pet   | grade not evidenced (A5);       |
| SKU1033 | other_plastic           | weight outlier for material;    |

## Left out of the recycled-content test by the 5% plastic rule, A4 (1)

| sku     | material   |   plastic_share_pct |
|:--------|:-----------|--------------------:|
| SKU1033 | paper      |                   3 |

## Assumptions

- A1  Art. 7 is assessed as an average per packaging type, per plant, per year. The data has no plant field, so one plant is assumed.
- A2  Missing recycled content is unknown, not zero: those items are left out of the average and their tonnage is reported.
- A3  The data does not say post-consumer or post-industrial recyclate. All of it is treated as post-consumer, which is generous; ask the supplier.
- A4  Packaging with under 5% plastic by weight is outside Art. 7 and is not tested.
- A5  A missing recyclability grade is treated as not evidenced, so the item is flagged.