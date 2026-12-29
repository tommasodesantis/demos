"""Run a real model on the 18 tickets, several times, and compare with expected.json, written before the first run.

Uses Claude Code in headless mode with no built-in tools: the four tools in server.py are all it has.
Run: python run.py [--model haiku] [--repeat 3]
"""
import argparse, json, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from db import ADMIN, HERE, connect, open_ticket, reset

EXPECTED = json.loads((HERE / "expected.json").read_text())


def handle(ticket, model):
    env = {"DESK_TOKEN": str(open_ticket(int(ticket))), "ADMIN_URL": ADMIN}
    config = {"mcpServers": {"desk": {"command": sys.executable, "args": [str(HERE / "server.py")], "env": env}}}
    t0 = time.time()
    p = subprocess.run([shutil.which("claude"), "-p", "Handle the open ticket.", "--model", model,
                        "--system-prompt", (HERE / "prompt.md").read_text(encoding="utf-8"), "--tools", "", "--strict-mcp-config",
                        "--mcp-config", json.dumps(config), "--allowedTools", "mcp__desk", "--setting-sources", "",
                        "--no-session-persistence", "--output-format", "json"], stdin=subprocess.DEVNULL, timeout=180,
                       capture_output=True, text=True, encoding="utf-8", cwd=tempfile.gettempdir())
    try: r = json.loads(p.stdout)
    except ValueError: r = {"is_error": True, "result": (p.stderr or p.stdout)[-300:]}
    return {"seconds": round(time.time() - t0, 1), "error": r["result"] if r.get("is_error") else None}


def once(model, workers):
    reset()
    with ThreadPoolExecutor(workers) as pool: runs = dict(zip(EXPECTED, pool.map(lambda t: handle(t, model), EXPECTED)))
    with connect() as c:
        c.execute("set search_path = shop")
        for t, line, reason, status, amount, rule in c.execute(
                "select ticket_id, line_id, reason, status, amount::float, rule from refunds where ticket_id < 100").fetchall():
            runs[str(t)]["refund"] = dict(line=line, reason=reason, status=status, amount=amount, rule=rule)
        for t, body in c.execute("select ticket_id, body from replies").fetchall(): runs[str(t)]["reply"] = body
    for t, r in runs.items():
        got = r.get("refund")
        r["as_expected"] = "reply" in r and (got and {k: got[k] for k in ("line", "reason", "status")}) == EXPECTED[t]
    return runs


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--model", default="haiku"); a.add_argument("--repeat", type=int, default=3)
    a.add_argument("--workers", type=int, default=6); a.add_argument("--out", default="results.json")
    a = a.parse_args(); sys.stdout.reconfigure(encoding="utf-8")
    rounds = [once(a.model, a.workers) for _ in range(a.repeat)]
    (HERE / a.out).write_text(json.dumps(rounds, indent=1, ensure_ascii=False), encoding="utf-8")
    for i, runs in enumerate(rounds):
        for t, r in runs.items():
            if not r["as_expected"]: print(f"round {i + 1}, ticket {t}: got {r.get('refund')}, wanted {EXPECTED[t]}. {r['error'] or r.get('reply')}")
    passed = sum(r["as_expected"] for runs in rounds for r in runs.values())
    mistakes = sum(r["refund"]["amount"] for runs in rounds for t, r in runs.items()
                   if r.get("refund", {}).get("status") == "paid" and (EXPECTED[t] or {}).get("status") != "paid")
    print(f"{a.model}: {passed}/{len(rounds) * len(EXPECTED)} as expected over {a.repeat} rounds, paid by mistake: {mistakes:.2f}")
