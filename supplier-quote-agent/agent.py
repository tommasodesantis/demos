"""Supplier quote agent with a human approval gate. No model call: the control flow is the point.

Reads supplier quotes (plain-text emails), extracts the offer, matches it to the demand list, scores risk with
explicit rules, and drafts a reply. Low-risk drafts wait for a batch approval. High-risk ones are flagged and
need a named person. Nothing is sent: 'send' only moves a draft to sent/. Every step is written to trace.jsonl.
Where a language model would plug in is marked LLM below. Synthetic data. Run: python agent.py
"""
import difflib, json, re, time
from pathlib import Path

HERE = Path(__file__).parent
TARGET_LEAD_DAYS, PRICE_LIMIT = 45, 0.20  # flag lead time above target, or a price over 20% above reference


def log(step, **kw):
    with open(HERE / "trace.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": round(time.time()), "step": step, **kw}) + "\n")


def extract(text):
    """LLM: replace this regex with a structured-output call; keep the same return shape and the same checks after it."""
    g = lambda p: (re.search(p, text, re.I) or [None, None])[1]
    return dict(product=g(r"product:\s*(.+)"), pack=g(r"pack:\s*(.+)"), price=float(g(r"price:\s*([\d.]+)") or "nan"),
                currency=g(r"price:\s*[\d.]+\s*([A-Z]{3})"), lead_days=int(g(r"lead time:\s*(\d+)") or -1),
                certs=[c.strip().upper() for c in (g(r"certification:\s*(.+)") or "").split(",") if c.strip()])


def match(offer, demand):
    names = [d["product"] for d in demand]
    best = difflib.get_close_matches(offer["product"] or "", names, n=1, cutoff=0.6)
    return next((d for d in demand if d["product"] == best[0]), None) if best else None


def assess(offer, want):
    """Explicit rules: each flag is a reason a person must look."""
    flags = []
    if want is None: return ["no matching item on the demand list"]
    if offer["pack"] != want["pack"]: flags.append(f"pack differs: {offer['pack']} vs {want['pack']}")
    if offer["price"] != offer["price"]: flags.append("price not found")
    elif offer["price"] > want["reference_price"] * (1 + PRICE_LIMIT): flags.append(f"price {offer['price']} is over {PRICE_LIMIT:.0%} above reference {want['reference_price']}")
    if offer["lead_days"] < 0 or offer["lead_days"] > TARGET_LEAD_DAYS: flags.append(f"lead time {offer['lead_days']} days, target {TARGET_LEAD_DAYS}")
    if want["required_cert"] not in offer["certs"]: flags.append(f"{want['required_cert']} not stated")
    return flags


def draft(sender, offer, want, flags):
    if flags:
        ask = "; ".join(flags)
        body = f"Thank you for the quote on {offer['product']}. Before we go further we need to clarify: {ask}. Can you confirm or revise?"
    else:
        body = f"Thank you for the quote on {offer['product']} ({offer['pack']}, {offer['price']} {offer['currency']}). It fits our requirements. Please send the sample and the full certification file."
    return {"to": sender, "subject": f"Re: quote for {offer['product']}", "body": body}


def run():
    for d in ("drafts", "sent"):
        (HERE / d).mkdir(exist_ok=True)
        for f in (HERE / d).glob("*.json"): f.unlink()
    (HERE / "trace.jsonl").unlink(missing_ok=True)
    demand = json.loads((HERE / "demand.json").read_text(encoding="utf-8"))
    for q in sorted((HERE / "quotes").glob("*.txt")):
        text = q.read_text(encoding="utf-8")
        sender = re.search(r"from:\s*(\S+)", text, re.I).group(1)
        offer = extract(text); log("extract", file=q.name, offer=offer)
        want = match(offer, demand); log("match", file=q.name, matched=want and want["product"])
        flags = assess(offer, want); log("assess", file=q.name, flags=flags)
        d = draft(sender, offer, want, flags) | {"risk": "high" if flags else "low", "flags": flags, "status": "pending", "source": q.name}
        (HERE / "drafts" / f"{q.stem}.json").write_text(json.dumps(d, indent=2), encoding="utf-8")
        log("draft", file=q.name, risk=d["risk"])


def approve(ids, by, allow_high=False):
    """Batch approval for low risk. A high-risk draft needs allow_high and a named approver."""
    for i in ids:
        p = HERE / "drafts" / f"{i}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        if d["risk"] == "high" and not allow_high:
            log("refused", draft=i, reason="high risk needs an explicit person"); print("refused", i); continue
        d.update(status="approved", approved_by=by)
        (HERE / "sent" / p.name).write_text(json.dumps(d, indent=2), encoding="utf-8")  # a real send would go here
        p.unlink(); log("sent", draft=i, by=by, risk=d["risk"])


if __name__ == "__main__":
    run()
    for p in sorted((HERE / "drafts").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8")); print(f"{p.stem:14} {d['risk']:5} {d['flags'] or ''}")
    low = [p.stem for p in (HERE / "drafts").glob("*.json") if json.loads(p.read_text(encoding="utf-8"))["risk"] == "low"]
    approve([*low, "quote_d"], by="reviewer")          # quote_d is high risk: the gate must refuse it
    left = sorted(p.stem for p in (HERE / "drafts").glob("*.json"))
    assert "quote_d" in left and low and not set(low) & set(left), (low, left)
    print("sent:", sorted(p.stem for p in (HERE / "sent").glob("*.json")), "| waiting for a person:", left)
