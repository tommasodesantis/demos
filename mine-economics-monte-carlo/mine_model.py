"""Monte Carlo NPV and IRR for a hypothetical copper mine.

Every input below is an illustrative assumption on a made-up project, not data about any real mine.
Run: python mine_model.py   (needs numpy; matplotlib only for the chart)
"""
import json
import numpy as np

BUILD, OPERATE, RATE = 3, 15, 0.08            # years of construction, years of operation, discount rate
CAPEX_SPLIT = [0.30, 0.40, 0.30]               # share of capex spent in each build year
THROUGHPUT = [0.6, 0.9] + [1.0] * (OPERATE - 2)  # ramp-up, share of nameplate ore throughput
BASE = dict(ore_t=5e6, grade_mean=1.10, grade_sd=0.25,   # t ore a year; % Cu in ore, lognormal sd
            price=9500.0, price_sd=0.20, price_kappa=0.25,  # USD per t Cu, annual log sd, mean reversion
            royalty=0.05, tax=0.30)


def irr(cf, lo=-0.9, hi=1.0, iters=60):
    """Vectorised bisection on rows of cf. NaN where no root lies in [lo, hi]."""
    t = np.arange(cf.shape[1])
    npv = lambda r: (cf / (1 + r)[:, None] ** t).sum(axis=1)
    lo, hi = np.full(len(cf), lo), np.full(len(cf), hi)
    ok = (npv(lo) > 0) & (npv(hi) < 0)
    for _ in range(iters):
        mid = (lo + hi) / 2
        up = npv(mid) > 0
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    return np.where(ok, (lo + hi) / 2, np.nan)


def ranks(x):
    return np.argsort(np.argsort(x)).astype(float)


def simulate(n=20000, seed=7, capex_scale=1.0, **over):
    p = {**BASE, **over}
    rng = np.random.default_rng(seed)
    grade = rng.lognormal(np.log(p["grade_mean"]) - 0.5 * p["grade_sd"] ** 2, p["grade_sd"], n)
    recovery = rng.triangular(0.85, 0.90, 0.93, n)
    capex = rng.triangular(1.2e9, 1.5e9, 2.2e9, n) * capex_scale
    opex_t = rng.triangular(28, 35, 48, n)                      # USD per t ore
    x = np.zeros((n, OPERATE))                                  # log price deviation, mean reverting
    for k in range(1, OPERATE):
        x[:, k] = x[:, k - 1] * (1 - p["price_kappa"]) + p["price_sd"] * rng.standard_normal(n)
    price = p["price"] * np.exp(x)

    ore = p["ore_t"] * np.array(THROUGHPUT)
    cu = ore * (grade / 100)[:, None] * recovery[:, None]       # t Cu recovered per year
    rev = cu * price
    opex = ore * opex_t[:, None]
    royalty = p["royalty"] * rev
    dep = (capex / OPERATE)[:, None]                            # straight line, no loss carry-forward
    tax = p["tax"] * np.maximum(rev - opex - royalty - dep, 0)
    op_cf = rev - opex - royalty - tax

    cf = np.zeros((n, BUILD + OPERATE))
    cf[:, :BUILD] = -capex[:, None] * np.array(CAPEX_SPLIT)
    cf[:, BUILD:] = op_cf
    t = np.arange(cf.shape[1])
    npv = (cf / (1 + RATE) ** t).sum(axis=1)
    inputs = {"head grade": grade, "recovery": recovery, "capex": capex, "opex per t ore": opex_t,
              "average Cu price": price.mean(axis=1)}
    return npv, irr(cf), inputs


def spearman(npv, inputs):
    return {k: float(np.corrcoef(ranks(v), ranks(npv))[0, 1]) for k, v in inputs.items()}


def selfcheck():
    r = irr(np.array([[-100.0, 60.0, 60.0]]))[0]
    assert abs(r - 0.13066) < 1e-4, r                            # root of -100 + 60/(1+r) + 60/(1+r)^2
    base, _, _ = simulate(5000)
    dear, _, _ = simulate(5000, capex_scale=1.2)
    assert np.median(dear) < np.median(base)                     # more capex, lower NPV


def main():
    selfcheck()
    npv, rate, inputs = simulate()
    m = 1e6
    out = {"paths": len(npv),
           "npv_p10_musd": float(np.percentile(npv, 10) / m), "npv_p50_musd": float(np.percentile(npv, 50) / m),
           "npv_p90_musd": float(np.percentile(npv, 90) / m), "prob_npv_negative": float((npv < 0).mean()),
           "irr_median": float(np.nanmedian(rate)), "irr_share_computed": float(np.isfinite(rate).mean()),
           "rank_correlation_with_npv": spearman(npv, inputs)}
    json.dump(out, open("results.json", "w"), indent=2)
    print(json.dumps(out, indent=2))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
        ax[0].hist(npv / m, bins=60, color="#1b6b57")
        for q in (10, 50, 90):
            ax[0].axvline(np.percentile(npv, q) / m, color="#d6502a", lw=1)
        ax[0].set(title="NPV at 8% (USD m), P10 / P50 / P90", xlabel="USD m")
        c = out["rank_correlation_with_npv"]
        ks = sorted(c, key=lambda k: abs(c[k]))
        ax[1].barh(ks, [c[k] for k in ks], color="#14231f")
        ax[1].set(title="Rank correlation with NPV", xlim=(-1, 1))
        fig.tight_layout()
        fig.savefig("result.png", dpi=130)
    except ImportError:
        pass


if __name__ == "__main__":
    main()
