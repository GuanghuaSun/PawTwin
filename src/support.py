"""Local simulated food-fund ledger with optional session-scoped checkout."""

from contextlib import closing, contextmanager
from hashlib import sha256
from math import ceil
from pathlib import Path
import re
import sqlite3
import time

DB = Path(__file__).resolve().parents[1] / "private" / "support.sqlite3"
ORDER_TTL = 900
COOLDOWN = 600
WINDOW = 60
SESSION_LIMIT = 3
GLOBAL_LIMIT = 30


class Limited(RuntimeError):
    """A new checkout was rejected. Existing orders remain available."""

    def __init__(self, reason: str, retry_after: float):
        self.reason = reason
        self.retry_after = max(1, ceil(retry_after))
        super().__init__(reason)


def _totals(gross_sen, count):
    # Illustrative cost only. All accepted amounts are exact whole ringgit.
    fees = gross_sen * 3 // 100 + count * 100
    return dict(gross_sen=gross_sen, fee_sen=fees, net_sen=gross_sen-fees, actual_sen=0)


def breakdown(amount: int) -> dict:
    """Return one simulated contribution in integer sen. No money moves."""
    if type(amount) is not int or amount not in (10, 20, 50):
        raise ValueError("Choose RM 10, 20 or 50")
    return _totals(amount * 100, 1)


def _epoch(now):
    if now is None:
        return time.time()
    if type(now) not in (int, float) or not 0 <= now < 253402300800:
        raise ValueError("Expected a valid epoch timestamp")
    return now


def _owner(session):
    if session is None:
        return None
    if not isinstance(session, str) or not re.fullmatch("[0-9a-f]{32}", session):
        raise ValueError("Expected a server-issued session token")
    return sha256(session.encode("ascii")).hexdigest()


@contextmanager
def _ledger(db: Path):
    db.parent.mkdir(parents=True, exist_ok=True)
    # Acquire the write lock before checking limits or ownership.
    with closing(sqlite3.connect(db, timeout=10)) as conn, conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS simulated_support (
                order_id TEXT PRIMARY KEY NOT NULL,
                amount INTEGER NOT NULL CHECK (amount IN (10, 20, 50)),
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'confirmed', 'cancelled', 'failed')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                finished_at TEXT
            )
        """)
        # Leave existing research orders unchanged and outside the campaign.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS guarded_support (
                order_id TEXT PRIMARY KEY NOT NULL REFERENCES simulated_support(order_id),
                session TEXT NOT NULL,
                created REAL NOT NULL,
                closed REAL,
                expired INTEGER NOT NULL DEFAULT 0 CHECK (expired IN (0,1))
            )
        """)
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_pending_order "
                     "ON guarded_support(session) WHERE closed IS NULL")
        conn.execute("CREATE INDEX IF NOT EXISTS orders_per_session ON guarded_support(session, created)")
        conn.execute("CREATE INDEX IF NOT EXISTS recent_orders ON guarded_support(created)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS support_alerts (
                reason TEXT PRIMARY KEY NOT NULL,
                count INTEGER NOT NULL
            )
        """)
        yield conn


def _validate_id(order_id):
    if not isinstance(order_id, str) or not order_id or not order_id.isprintable() or order_id != order_id.strip():
        raise ValueError("Expected a nonempty, printable order ID without surrounding whitespace")


def _expire(conn, now):
    # Close stale simulations lazily. Legacy readers see a cancelled order.
    due = conn.execute("""
        SELECT order_id FROM guarded_support WHERE closed IS NULL AND created <= ?
    """, (now-ORDER_TTL,)).fetchall()
    if due:
        conn.executemany("""
            UPDATE simulated_support SET status='cancelled', finished_at=datetime(?, 'unixepoch')
            WHERE order_id=? AND status='pending'
        """, [(now, oid) for oid, in due])
        conn.executemany("""
            UPDATE guarded_support SET expired=1, closed=? WHERE order_id=?
        """, [(now, oid) for oid, in due])


def _confirmation_wait(conn, owner, now, db):
    # Only one-supporter room ledgers share the timer. Order ownership stays per session.
    shared = getattr(db, "shared_confirmation_window", False) is True
    confirmed = conn.execute("""
        SELECT MAX(closed) FROM guarded_support JOIN simulated_support USING(order_id)
        WHERE (session=? OR ?) AND status='confirmed'
    """, (owner, shared)).fetchone()[0]
    if confirmed is None:
        return 0
    # Anchor to the stored deadline even if the server clock moves backwards.
    return max(0, ceil(_epoch(confirmed) + COOLDOWN - now))


def cooldown_remaining(db: Path, session: str, *, now=None) -> int:
    """Read the applicable cooldown without creating a ledger or alerts."""
    owner = _owner(session)
    if owner is None:
        raise ValueError("A server-issued session token is required")
    stamp = _epoch(now)
    try:
        db.stat()
    except FileNotFoundError:
        return 0
    uri = db.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=.4)) as conn, conn:
        conn.execute("BEGIN")
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='guarded_support'").fetchone():
            return 0
        return _confirmation_wait(conn, owner, stamp, db)


def _limit(conn, owner, now, db):
    pending = conn.execute("""
        SELECT created FROM guarded_support WHERE session=? AND closed IS NULL
    """, (owner,)).fetchone()
    if pending:
        return Limited("pending", pending[0] + ORDER_TTL - now)

    wait = _confirmation_wait(conn, owner, now, db)
    if wait:
        return Limited("recent_confirmation", wait)

    # At the boundary, the oldest of the last N orders falls out of the window.
    for reason, limit, clause, args in (
        ("rapid_orders", SESSION_LIMIT, "AND session=?", (owner,)),
        ("global_orders", GLOBAL_LIMIT, "", ()),
    ):
        row = conn.execute(f"""
            SELECT created FROM guarded_support WHERE created>? {clause}
            ORDER BY created DESC LIMIT 1 OFFSET ?
        """, (now-WINDOW, *args, limit-1)).fetchone()
        if row:
            return Limited(reason, row[0] + WINDOW - now)
    return None


def _lookup(conn, order_id):
    return conn.execute("""
        SELECT amount, status, session, expired FROM simulated_support
        LEFT JOIN guarded_support USING(order_id) WHERE order_id=?
    """, (order_id,)).fetchone()


def _alert(conn, reason):
    conn.execute("""
        INSERT INTO support_alerts(reason, count) VALUES (?, 1)
        ON CONFLICT(reason) DO UPDATE SET count=count+1
    """, (reason,))


def create_order(db: Path, order_id: str, amount: int, *, session=None, now=None) -> str:
    """Create a simulated order. Retries with the same ID consume no additional quota."""
    _validate_id(order_id)
    breakdown(amount)
    owner = _owner(session)
    with _ledger(db) as conn:
        stamp = _epoch(now)
        if owner:
            _expire(conn, stamp)
        row = _lookup(conn, order_id)
        if row:
            saved, state, existing, expired = row
            # Older callers can read the outcome by ID but cannot finish guarded orders.
            if owner and owner != existing:
                raise ValueError("Unknown order ID")
            if saved != amount:
                raise ValueError("An order ID cannot be reused for a different amount")
            return "expired" if owner and expired else state

        blocked = _limit(conn, owner, stamp, db) if owner else None
        if blocked:
            _alert(conn, blocked.reason)
        else:
            conn.execute("""
                INSERT INTO simulated_support(order_id, amount, created_at)
                VALUES (?, ?, datetime(?, 'unixepoch'))
            """, (order_id, amount, stamp))
            if owner:
                conn.execute("""
                    INSERT INTO guarded_support(order_id, session, created) VALUES (?, ?, ?)
                """, (order_id, owner, stamp))
    # Raise only after the aggregate alert counter has committed.
    if blocked:
        raise blocked
    return "pending"


def finish_order(db: Path, order_id: str, status: str, *, session=None, now=None) -> str:
    """Make one authenticated state transition or replay its original result."""
    _validate_id(order_id)
    if not isinstance(status, str) or status not in ("confirmed", "cancelled", "failed"):
        raise ValueError("Expected confirmed, cancelled or failed")
    owner = _owner(session)
    with _ledger(db) as conn:
        stamp = _epoch(now)
        if owner:
            _expire(conn, stamp)
        row = _lookup(conn, order_id)
        if row is None or row[2] != owner:
            raise ValueError("Unknown order ID")
        if row[3]:
            return "expired"
        if row[1] == status:
            return status
        if row[1] != "pending":
            raise ValueError("A completed simulation cannot change outcome")
        # Two tabs can each open an order before the first confirmation.
        wait = _confirmation_wait(conn, owner, stamp, db) if owner and status == "confirmed" else 0
        if wait:
            _alert(conn, "recent_confirmation")
        else:
            conn.execute("""
                UPDATE simulated_support SET status=?, finished_at=datetime(?, 'unixepoch')
                WHERE order_id=? AND status='pending'
            """, (status, stamp, order_id))
            if owner:
                conn.execute("UPDATE guarded_support SET closed=? WHERE order_id=?", (stamp, order_id))
    if wait:
        raise Limited("recent_confirmation", wait)
    return status


def summary(db: Path) -> dict:
    """Derive totals from confirmed simulated orders only."""
    with _ledger(db) as conn:
        count, amount = conn.execute("""
            SELECT COUNT(*), COALESCE(SUM(amount), 0)
            FROM simulated_support WHERE status = 'confirmed'
        """).fetchone()
    return {"confirmed": count, "amount": amount}


def campaign_summary(db: Path, *, now=None) -> dict:
    """Snapshot only guarded checkouts, without creating or changing any ledger."""
    result = dict(orders=0, confirmed=0, pending=0, cancelled=0, failed=0,
                  expired=0, alerts={}, **_totals(0, 0))
    stamp = _epoch(now)
    try:
        db.stat()
    except FileNotFoundError:
        return result
    with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro", uri=True)) as conn, conn:
        conn.execute("BEGIN")
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='guarded_support'").fetchone():
            return result
        rows = conn.execute("""
            SELECT CASE WHEN expired=1 OR (status='pending' AND created<=?)
                        THEN 'expired' ELSE status END AS state,
                   COUNT(*), SUM(amount)
            FROM guarded_support JOIN simulated_support USING(order_id)
            GROUP BY state
        """, (stamp-ORDER_TTL,))
        for state, count, amount in rows:
            result["orders"] += count
            result[state] = count
            if state == "confirmed":
                result.update(_totals(amount*100, count))
        result["alerts"] = dict(conn.execute("SELECT reason, count FROM support_alerts ORDER BY reason"))
    return result
