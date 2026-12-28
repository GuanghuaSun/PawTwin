"""Per-pet simulated restricted funds. The caller owns authorization and transactions."""

import secrets


GOAL = 5000
DEADLINE = 90
SUGGESTIONS = (500, 1000, 2000)


def install(db):
    """Run each statement separately to preserve any caller-owned transaction."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS fund47_orders (
            seq INTEGER PRIMARY KEY,
            room TEXT NOT NULL, pet TEXT NOT NULL,
            id TEXT NOT NULL UNIQUE, gross INTEGER NOT NULL CHECK(gross BETWEEN 104 AND 2000),
            day INTEGER NOT NULL CHECK(day >= 0 AND day < 90),
            status TEXT NOT NULL CHECK(status IN ('pending','verified','void')),
            resolved INTEGER,
            CHECK ((status='pending') = (resolved IS NULL)),
            CHECK (resolved IS NULL OR resolved >= day)
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS fund47_updates (
            seq INTEGER PRIMARY KEY,
            room TEXT NOT NULL, pet TEXT NOT NULL,
            day INTEGER NOT NULL CHECK(day >= 0),
            kind TEXT NOT NULL, amount INTEGER NOT NULL,
            CHECK ((kind IN ('food','care') AND amount > 0)
                OR (kind IN ('closed','adopted') AND amount=0))
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS fund47_pledges ON fund47_orders(room,pet,seq)")
    db.execute("CREATE INDEX IF NOT EXISTS fund47_events ON fund47_updates(room,pet,seq)")


def _require(ok):
    if not ok:
        raise ValueError("Invalid restricted fund operation")


def _quote(gross):
    # Integer sen. Round the simulated percentage fee half up, once per order.
    fee = 100 + (3 * gross + 50) // 100
    return dict(gross=gross, fee=fee, net=gross-fee)


def _options(remaining):
    if remaining <= 0:
        return []
    offers = [_quote(x) for x in SUGGESTIONS]
    if remaining >= offers[-1]["net"]:
        return offers
    # The ceiling offer costs at most RM 20. The variable fee is at most 60 sen.
    # Adjacent gross amounts increase net by either zero or one sen.
    gross = remaining + 100
    while _quote(gross)["net"] < remaining:
        gross += 1
    return [x for x in offers if x["net"] < remaining] + [_quote(gross)]


def view(db, room, pet, day):
    """Held orders reserve capacity. Spending cannot reopen previously funded capacity."""
    _require(all(type(key) is str and key.strip() for key in (room, pet)))
    _require(type(day) is int and 0 <= day < 2**63)
    orders = []
    for row in db.execute("""
        SELECT id, gross, day, status, resolved FROM fund47_orders
        WHERE room=? AND pet=? ORDER BY seq DESC
    """, (room, pet)):
        _require(day >= (row["resolved"] or row["day"]))
        orders.append(dict(id=row["id"], status=row["status"], day=row["day"],
                           **_quote(row["gross"])))
    updates = [dict(row) for row in db.execute("""
        SELECT day, kind, amount FROM fund47_updates
        WHERE room=? AND pet=? ORDER BY seq DESC
    """, (room, pet))]
    _require(not updates or day >= updates[0]["day"])
    held = sum(x["net"] for x in orders if x["status"] == "pending")
    net = sum(x["net"] for x in orders if x["status"] == "verified")
    spent = sum(x["amount"] for x in updates)
    remaining = GOAL - held - net
    _require(remaining >= 0 and net >= spent)
    status = "open" if day < DEADLINE else "expired"
    if updates and updates[0]["kind"] in ("adopted", "closed"):
        status = updates[0]["kind"]
    return dict(goal=GOAL, deadline=DEADLINE, held=held, net=net, spent=spent,
                available=net-spent, remaining=remaining, status=status,
                options=_options(remaining) if status == "open" else [],
                orders=orders, updates=updates)


def action(db, room, pet, day, op, data):
    """Call inside BEGIN IMMEDIATE after checking role, room and one-use revision."""
    _require(db.in_transaction and type(op) is str and type(data) is dict)
    fund = view(db, room, pet, day)
    _require(fund["status"] in ("open", "expired"))
    if op == "pledge":
        _require(data.keys() == {"gross"} and type(data["gross"]) is int)
        _require(any(data["gross"] == x["gross"] for x in fund["options"]))
        db.execute("""
            INSERT INTO fund47_orders(room,pet,id,gross,day,status)
            VALUES (?,?,?,?,?,'pending')
        """, (room, pet, secrets.token_hex(8), data["gross"], day))
    elif op in ("verify", "void"):
        # Verification now requires an explicit integer net in sen. Never fill in
        # the value for a legacy id-only client. Voiding still accepts only id.
        fields = {"id", "net"} if op == "verify" else {"id"}
        _require(data.keys() == fields and type(data["id"]) is str)
        if op == "verify":
            # view() recomputes each net from its stored gross within this same
            # transaction. A match checks the demo entry, not an external payment.
            _require(type(data["net"]) is int and any(
                order["id"] == data["id"] and order["status"] == "pending" and
                order["net"] == data["net"] for order in fund["orders"]
            ))
        result = db.execute("""
            UPDATE fund47_orders SET status=?, resolved=?
            WHERE room=? AND pet=? AND id=? AND status='pending'
        """, ("verified" if op == "verify" else "void", day, room, pet, data["id"]))
        _require(result.rowcount == 1)
    elif op in ("food", "care", "adopted", "closed"):
        if op in ("food", "care"):
            _require(data.keys() == {"amount"} and type(data["amount"]) is int)
            amount = data["amount"]
            _require(0 < amount <= fund["available"])
        else:
            _require(not data and fund["held"] == 0 and fund["available"] == 0)
            amount = 0
        # The expenditure and the progress update are one immutable event.
        db.execute("""
            INSERT INTO fund47_updates(room,pet,day,kind,amount) VALUES (?,?,?,?,?)
        """, (room, pet, day, op, amount))
    else:
        raise ValueError("Unknown restricted fund operation")


def erase(db, room):
    """Remove only the specified sandbox room, as part of the caller's reset."""
    _require(db.in_transaction and type(room) is str and room.strip())
    db.execute("DELETE FROM fund47_orders WHERE room=?", (room,))
    db.execute("DELETE FROM fund47_updates WHERE room=?", (room,))
