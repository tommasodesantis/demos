"""Connections. ADMIN_URL is the owner of the database; the agent and the reviewer have their own logins."""
import os
from pathlib import Path
import psycopg
from psycopg.conninfo import make_conninfo

ADMIN = os.environ.get("ADMIN_URL", "postgresql://postgres:postgres@127.0.0.1:5432/postgres")
HERE = Path(__file__).parent


def connect(role=None, token=None):
    dsn = make_conninfo(ADMIN, user=role, password=role) if role else ADMIN
    c = psycopg.connect(dsn, autocommit=True, connect_timeout=5)
    if token: c.execute("select set_config('app.token', %s, false)", [str(token)])
    return c


def reset():
    with connect() as c:
        for f in ("schema.sql", "seed.sql"): c.execute((HERE / f).read_text(encoding="utf-8"))


def open_ticket(ticket_id):
    """Only the owner can open a ticket. The token goes to the agent's process, never to the model."""
    with connect() as c:
        return c.execute("insert into shop.agent_sessions (ticket_id) values (%s) returning token", [ticket_id]).fetchone()[0]
