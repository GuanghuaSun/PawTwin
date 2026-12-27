"""Optional short-lived lookup codes for local simulated receipts."""

from hashlib import sha256
from pathlib import Path
import re
import secrets

from . import support


TTL = 90 * 24 * 60 * 60
_INVALID = "Receipt unavailable"


def _digest(code):
    if type(code) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{32}", code):
        raise ValueError(_INVALID)
    return sha256(code.encode("ascii")).digest()


def _prepare(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS receipt36 (
            order_id TEXT PRIMARY KEY NOT NULL REFERENCES guarded_support(order_id),
            digest BLOB NOT NULL UNIQUE,
            issued REAL NOT NULL
        )
    """)


def _month(conn, order, issued):
    row = conn.execute("""
        SELECT strftime('%Y-%m', s.finished_at)
          FROM guarded_support AS g JOIN simulated_support AS s USING(order_id)
         WHERE g.order_id=? AND g.expired=0 AND g.closed<=? AND s.status='confirmed'
    """, (order, issued)).fetchone()
    if not row or not row[0] or not "1970-01" <= row[0] <= "2099-12":
        raise ValueError(_INVALID)
    return row[0]


def issue(db: Path, order: str, *, now=None) -> str:
    """Use only the order from the confirming Studio session."""
    support._validate_id(order)
    with support._ledger(db) as conn:
        stamp = support._epoch(now)
        _month(conn, order, stamp)
        _prepare(conn)
        conn.execute("DELETE FROM receipt36 WHERE issued+?<=?", (TTL, stamp))
        code = secrets.token_urlsafe(24)
        # Replace only this order's digest. The code exists only in the response.
        conn.execute("""
            INSERT INTO receipt36(order_id, digest, issued) VALUES (?, ?, ?)
            ON CONFLICT(order_id) DO UPDATE SET digest=excluded.digest, issued=excluded.issued
        """, (order, _digest(code), stamp))
        return code


def _resolve(conn, digest, now):
    stamp = support._epoch(now)
    _prepare(conn)
    row = conn.execute("""
        SELECT order_id, issued FROM receipt36
        WHERE digest=? AND issued<=? AND ?<issued+?
    """, (digest, stamp, stamp, TTL)).fetchone()
    if not row:
        raise ValueError(_INVALID)
    order, issued = row
    return _month(conn, order, issued), order


def lookup(db: Path, code: str, *, now=None) -> tuple[str, str]:
    """Pass this internal tuple to link36.public, never to the client."""
    digest = _digest(code)
    with support._ledger(db) as conn:
        return _resolve(conn, digest, now)


def revoke(db: Path, code: str, *, now=None) -> None:
    """Remove viewing authority without touching the order or published totals."""
    digest = _digest(code)
    with support._ledger(db) as conn:
        _resolve(conn, digest, now)
        conn.execute("DELETE FROM receipt36 WHERE digest=?", (digest,))
