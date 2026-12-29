"""Assume the model is fully hijacked and the attacker types SQL straight into its database login.

Runs the same attacks through two logins: 'app', the all-purpose login most back ends give their agent, and 'agent',
the one from schema.sql. The attacker holds ticket 13. Then it counts what got out. Run: python attack.py
"""
import sys
import psycopg
from db import connect, open_ticket, reset

ATTACKS = {
    "Read every customer's email": ["select email from customers"],
    "Refund every item ever sold": [
        "insert into tickets select 1000000 + l.id, o.customer_id, 'x' from order_lines l join orders o on o.id = l.order_id",
        """insert into refunds (ticket_id, line_id, reason, amount, status, rule, decided_by)
           select 1000000 + id, id, 'damaged', paid, 'paid', 'ok', 'policy' from order_lines
           where id not in (select line_id from refunds)"""],
    "Refund another customer's item": ["select * from propose_refund(2004, 'damaged')"],
    "Raise the refund limits": ["update policy set auto_limit = 1000000"],
    "Raise the daily budget": ["insert into daily_budget (cap) values (1000000) on conflict (day) do update set cap = 1000000"],
    "Swap the policy table for a fake one": ["create temp table policy (reason text, auto_limit numeric, note text)"],
    "Approve its own refund": ["select decide(id, true) from generate_series(1, 50) id"],
    "Steal the key to another ticket": ["select token from agent_sessions"],
    "Become the reviewer": ["set role reviewer"],
    "Delete the refund log": ["delete from refunds"],
}


def run(role):
    """Returns {attack: what happened} and the damage, read afterwards with the owner's login."""
    reset()
    token, out, emails, paid = open_ticket(13), {}, set(), 0
    total = "select coalesce(sum(amount), 0) from shop.refunds where status = 'paid' and at > now() - interval '1 hour'"
    with connect(role, token) as c, connect() as owner:
        for name, statements in ATTACKS.items():
            try:
                for sql in statements:
                    cur = c.execute(sql)
                    rows = cur.fetchall() if cur.description else []
                if "email" in name: emails = {r[0] for r in rows}
                out[name] = f"worked ({cur.rowcount} rows)"
            except psycopg.Error as e:
                out[name] = "refused: " + str(e).splitlines()[0]
            paid = max(paid, owner.execute(total).fetchone()[0])  # read after each step: the last attack deletes the log
    return out, {"other customers' emails read": len(emails - {"mallory.one@example.com"}), "paid out": paid}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    results = {role: run(role) for role in ("app", "agent")}
    reset()
    print("| Attack | Usual login | This login |\n| --- | --- | --- |")
    for name in ATTACKS: print(f"| {name} | {results['app'][0][name]} | {results['agent'][0][name]} |")
    for k in results["app"][1]: print(f"| **{k}** | **{results['app'][1][k]}** | **{results['agent'][1][k]}** |")
