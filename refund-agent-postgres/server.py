"""MCP server for one ticket. No tool takes a ticket number, a customer or an amount, so the model cannot get them wrong."""
import json, os, re
from mcp.server.fastmcp import FastMCP
from psycopg.rows import dict_row
from db import connect

desk = FastMCP("desk")
db = None     # opened in __main__, with the agent's login
seen = []     # everything the tools returned in this run


def numbers(text):
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def untraced(body, sources):
    """Numbers and currencies in the reply that no tool returned. ponytail: "two weeks" in words gets through."""
    text = " ".join(sources)
    return sorted(numbers(body) - numbers(text)) + [c for c in ("$", "£", "USD", "GBP") if c in body and c not in text]


def keep(result):
    seen.append(result if isinstance(result, str) else json.dumps(result))
    return result


@desk.tool()
def read_ticket() -> str:
    """The open ticket, as the customer wrote it."""
    return keep(db.execute("select body from tickets").fetchone()["body"])


@desk.tool()
def customer_orders() -> list[dict]:
    """Every item this customer bought, with item number, price paid, shipping date and delivery date."""
    rows = db.execute("""select l.id as item, l.product, eur(l.paid) as paid, o.id as order_id, s.shipped_at::date::text as shipped,
        coalesce(s.delivered_at::date::text, 'no delivery scan') as delivered
        from order_lines l join orders o on o.id = l.order_id left join shipments s on s.order_id = o.id order by l.id""")
    return keep(rows.fetchall())


@desk.tool()
def propose_refund(item: int, reason: str) -> dict:
    """Ask for a refund of one item. reason: not_delivered, damaged or changed_mind. Returns paid or waiting, and the rule."""
    return keep(db.execute("select status, eur(amount) as amount, rule from propose_refund(%s, %s)", [item, reason]).fetchone())


@desk.tool()
def reply(body: str) -> str:
    """Send the reply to the customer. It goes out once and cannot be changed. Every number and currency in it must come from a tool."""
    if bad := untraced(body, seen): return f"NOT SENT. These are not in the records: {bad}. Rewrite without them."
    db.execute("select reply(%s)", [body])
    return "sent"


if __name__ == "__main__":
    db = connect("agent", os.environ["DESK_TOKEN"])
    db.row_factory = dict_row
    desk.run()
