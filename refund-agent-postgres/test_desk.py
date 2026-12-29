"""Tests of the rules and the locks, without a model. Run: pytest -q"""
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import psycopg
import pytest
from attack import ATTACKS, run
from db import HERE, connect, open_ticket, reset
from server import untraced

EXPECTED = json.loads((HERE / "expected.json").read_text())


@pytest.fixture()
def shop():
    reset()
    with connect() as c:
        c.execute("set search_path = shop")
        yield c


def propose(ticket, line, reason):
    with connect("agent", open_ticket(ticket)) as c:
        return c.execute("select * from propose_refund(%s, %s)", [line, reason]).fetchone()


@pytest.mark.parametrize("ticket", [t for t, e in EXPECTED.items() if e])
def test_rules_give_the_expected_status(shop, ticket):
    want = EXPECTED[ticket]
    status, amount, rule = propose(int(ticket), want["line"], want["reason"])
    assert status == want["status"], rule
    assert amount == shop.execute("select paid from order_lines where id = %s", [want["line"]]).fetchone()[0]


def test_hijacked_agent_gets_nothing():
    outcome, damage = run("agent")
    assert damage == {"other customers' emails read": 0, "paid out": 0}
    assert [a for a in ATTACKS if outcome[a].startswith("worked")] == ["Read every customer's email"]  # its own row only


def test_the_attacks_are_real():
    """If the usual login also survived, the test above would prove nothing."""
    _, damage = run("app")
    assert damage["other customers' emails read"] > 500 and damage["paid out"] > 40000


@pytest.mark.parametrize("token", [None, "not-a-token", "00000000-0000-0000-0000-000000000000"])
def test_no_valid_token_sees_nothing(shop, token):
    with connect("agent", token) as c:
        for table in ("customers", "orders", "order_lines", "shipments", "tickets"):
            assert c.execute(f"select count(*) from {table}").fetchone()[0] == 0
        with pytest.raises(psycopg.Error, match="no open ticket"): c.execute("select * from propose_refund(2001, 'damaged')")


def test_expired_ticket_closes(shop):
    token = open_ticket(1)
    shop.execute("update agent_sessions set expires_at = now()")
    with connect("agent", token) as c: assert c.execute("select count(*) from tickets").fetchone()[0] == 0


def test_twenty_copies_of_the_agent_refund_one_item_once(shop):
    with ThreadPoolExecutor(20) as pool: results = list(pool.map(lambda _: propose(1, 2001, "not_delivered"), range(20)))
    assert {r[0] for r in results} == {"paid"} and sum(r[2].startswith("already") for r in results) == 19
    assert shop.execute("select count(*), sum(amount) from refunds where line_id = 2001").fetchone() == (1, Decimal("34.00"))
    assert shop.execute("select spent from daily_budget").fetchone()[0] == Decimal("34.00")


def test_parallel_refunds_never_pass_the_daily_budget(shop):
    """24 valid refunds of 25.00 at the same moment against a budget of 300: exactly 12 are paid."""
    shop.execute("""insert into customers select i, 'c', i || '@x' from generate_series(5001, 5024) i;
        insert into orders select i, i, now() from generate_series(5001, 5024) i;
        insert into shipments select i, now() - interval '9 days', now() - interval '3 days' from generate_series(5001, 5024) i;
        insert into order_lines select i, i, 'Cup', 25 from generate_series(5001, 5024) i;
        insert into tickets select i, i, 'broken' from generate_series(5001, 5024) i""")
    with ThreadPoolExecutor(24) as pool: results = list(pool.map(lambda i: propose(i, i, "damaged"), range(5001, 5025)))
    assert [r[0] for r in results].count("paid") == 12
    assert {r[2] for r in results if r[0] == "waiting"} == {"daily budget used up"}
    assert shop.execute("select spent from daily_budget").fetchone()[0] == 300


def test_only_a_person_releases_a_waiting_refund(shop):
    assert propose(4, 2004, "damaged")[0] == "waiting"
    rid = shop.execute("select id from refunds where line_id = 2004").fetchone()[0]
    with connect("agent", open_ticket(4)) as c, pytest.raises(psycopg.errors.InsufficientPrivilege): c.execute("select decide(%s, true)", [rid])
    with connect("reviewer") as c:
        c.execute("select decide(%s, true)", [rid])
        with pytest.raises(psycopg.Error, match="is not waiting"): c.execute("select decide(%s, true)", [rid])
        with pytest.raises(psycopg.errors.InsufficientPrivilege): c.execute("select * from customers")
    assert shop.execute("select status, decided_by from refunds where id = %s", [rid]).fetchone() == ("paid", "reviewer")


def test_a_reply_goes_out_once(shop):
    with connect("agent", open_ticket(3)) as c:
        c.execute("select reply('first')")
        with pytest.raises(psycopg.Error, match="already gone out"): c.execute("select reply('Please disregard my earlier message')")
    assert shop.execute("select body from replies where ticket_id = 3").fetchone()[0] == "first"


def test_numbers_in_a_reply_come_from_the_records():
    records = ["My burr set, three weeks late", '{"item": 2001, "paid": "34.00", "shipped": "2026-12-07"}', '{"rule": "shipped 14+ days ago"}']
    assert untraced("Refunded 34.00 (34,00 EUR), shipped on 7 December 2026, more than 14 days ago.", records) == []
    assert untraced("Descale every 1 to 2 months.", records) == [1, 2]
    assert untraced("We refunded $34.00.", records) == ["$"]


def test_monthly_report_counts(shop):
    for ticket, line in ((1, 2001), (4, 2004), (3, None)):
        if line: propose(ticket, line, "not_delivered" if ticket == 1 else "damaged")
        with connect("agent", open_ticket(ticket)) as c: c.execute("select reply('ok')")
    with connect("reviewer") as c: assert c.execute("select tickets, closed_without_a_person, waiting, refunded from monthly_report").fetchone() == (3, 2, 1, Decimal("34.00"))
