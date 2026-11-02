# Mine economics under uncertainty: a small Monte Carlo model

A demo of one task from an analyst posting: "build financial and operational models and recommend". Python and numpy only. **All inputs are made-up assumptions for a hypothetical copper project, not data about any real mine.**

Run `python mine_model.py`. It checks itself first (an IRR with a known root, and more capex giving lower NPV), then simulates 20,000 paths and writes `results.json` and `result.png`.

## Setup
- 3 build years (capex split 30/40/30), 15 operating years, 5 Mt ore a year with a 60% and 90% ramp-up, discount rate 8%, no inflation.
- Uncertain inputs: head grade (lognormal around 1.10% Cu), recovery (triangular 85/90/93%), capex (triangular USD 1.2/1.5/2.2 bn), opex (triangular USD 28/35/48 per t ore), and a mean-reverting copper price around USD 9,500 per t with 20% annual volatility.
- Fixed: 5% royalty on revenue, 30% tax on profit after straight-line depreciation, no loss carry-forward.

## Result on these assumptions
| | |
| --- | --- |
| NPV P10 / P50 / P90 | USD -804 m / -27 m / +980 m |
| Probability NPV is negative | 52% |
| Median IRR | 7.9% (below the 8% hurdle) |

The project is marginal at the base case, and the spread is wide.

## What drives it
Rank correlation with NPV: head grade 0.79, copper price 0.48, capex -0.23, opex -0.15, recovery 0.04. Grade and price explain most of the outcome, so a recommendation would ask for more drilling and a view on price before it asks for capex savings.

## Where it stops
- No taxes on losses, working capital, closure cost, sustaining capex, inflation or smelter terms.
- Inputs are independent. Real grade and price risk are not.
- Triangular and lognormal shapes are convenient, not fitted. With real data the first job is to replace them.
