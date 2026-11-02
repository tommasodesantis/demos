# City GHG inventory pipeline with provenance on every figure

A demo of the core of a city inventory: activity data and emission factors go in, tonnes of CO2 come out, and each figure carries its activity source, factor source, method, GPC reference and data-quality flag. **The city, the activity data and the electricity factor are invented or placeholders.**

```
python make_inputs.py       # activity.csv and factors.csv for a made-up city, "Exampleton"
python build_inventory.py   # inventory.csv and inventory.md
```

## How it works
- Plain SQL on two tables and a view (SQLite here; the same SQL runs on PostgreSQL). `activity` joined to `factor` gives the inventory.
- It stops with an error if a fuel has no factor or a unit does not match, rather than guessing.
- Self-checks: sector totals tie to the city total, and one line is hand-checked (2,100 TJ of natural gas x 56,100 kg CO2/TJ = 117,810 t).
- Reference numbers follow the GPC BASIC structure: I.1 and I.2 for residential and commercial buildings (the .1 line is fuel burned in the city, the .2 line is grid electricity), II.1.1 for on-road transport.

## Result on the invented data
City total 757,075 t CO2 across three sectors, about a third each. Natural gas, gasoline and diesel use the IPCC 2006 default factors (Vol. 2, Ch. 2, Table 2.2). The electricity factor of 250 kg per MWh is a placeholder and is marked as one in the output. The transport rows carry quality flag L because fuel sales inside the city boundary are an estimate.

## Where it stops
- CO2 only. Methane and nitrous oxide from combustion are not covered, and the default factors here are the CO2 ones.
- No grid-supplied heat, waste or industrial sectors, and no scope 3 lines.
- The data is a small CSV. A real run would add the loading, versioning and orchestration around these tables.
