"""Local simulation reconciliation. All amounts use integer sen."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

from . import support, vault59


class LinkError(ValueError):
    """A safe message for the local workbench."""


_FIELDS = {"ref", "service_ref", "net", "paid", "balance", "goal", "days", "short", "checked"}
_CODE = re.compile(r"[A-Z][A-Z0-9-]{2,23}")


def _validate(values, net):
    if not net:
        raise LinkError("本月还没有可对账的模拟确认。")
    if type(values) is not dict or values.keys() != _FIELDS:
        raise LinkError("核对字段不完整或含未授权字段。")
    if values["checked"] is not True:
        raise LinkError("请先核对模拟凭据并勾选确认。")
    for field in ("net", "paid", "balance"):
        value = values[field]
        if type(value) is not int or not 0 <= value <= 100_000_000:
            raise LinkError("模拟金额必须在允许范围内，最多两位小数。")
    if values["net"] != net:
        raise LinkError("模拟净额不符，请按当月确认笔数重新核对。")
    if values["paid"] > net or values["balance"] != net - values["paid"]:
        raise LinkError("模拟支出与余额之和必须等于模拟净额。")
    for field, low, high in (("days", 0, 1_000_000), ("short", 0, 28), ("goal", 1, 1_000_000)):
        value = values[field]
        if value is not None and (type(value) is not int or not low <= value <= high):
            raise LinkError("服务记录需填写有效整数。目标须为正数，缺粮天数为 0 至 28。")
    refs = [values["ref"]]
    if values["days"] is not None or values["short"] is not None:
        refs.append(values["service_ref"])
    elif values["service_ref"] != "":
        raise LinkError("无服务记录时请留空日志代号。")
    if any(type(ref) is not str or not _CODE.fullmatch(ref) for ref in refs):
        raise LinkError("凭据及日志代号需以大写字母开头，共 3 至 24 位大写字母、数字或短横线。")
    if len(set(refs)) != len(refs):
        raise LinkError("核对凭据和服务日志需要不同的代号。")


def _totals(orders):
    counts = {"10": 0, "20": 0, "50": 0}
    gross = fee = 0
    for amount in orders.values():
        line = support.breakdown(amount)
        counts[str(amount)] += 1
        gross += line["gross_sen"]
        fee += line["fee_sen"]
    return dict(counts=counts, n=len(orders), gross=gross, fee=fee, net=gross-fee, actual=0)


def _stamp(*items):
    # The revision tracks operator edits. The order set tracks independent checkouts.
    return sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()


@dataclass
class _Month:
    month: str
    orders: dict
    revision: int = 0
    number: int = 0
    draft: dict | None = None
    approved: dict | None = None

    @property
    def version(self):
        return _stamp(self.month, self.revision, self.orders)

    @property
    def covered(self):
        return self.approved["orders"] if self.approved else {}

    def report(self):
        if self.approved is None:
            return None
        # Build the owner view from a fixed allowlist, never from the raw worksheet.
        totals = _totals(self.covered)
        values = self.approved["values"]
        _validate(values, totals["net"])
        return dict(month=self.month, number=self.number, n=totals["n"], gross=totals["gross"],
                    fee=totals["fee"], net=totals["net"], actual=0, paid=values["paid"],
                    balance=values["balance"], days=values["days"], short=values["short"],
                    goal=values["goal"])

    def desk(self):
        return dict(month=self.month, version=self.version, **_totals(self.orders),
                    report=self.report(), draft=self.draft)

    def persist(self, conn):
        self.revision += 1
        draft = {"version": self.version, "values": self.draft} if self.draft else None
        conn.execute("""
            INSERT INTO review36(month, revision, number, draft, approved)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(month) DO UPDATE SET revision=excluded.revision, number=excluded.number,
                draft=excluded.draft, approved=excluded.approved
        """, (self.month, self.revision, self.number,
              vault59.field(conn,json.dumps(draft),"draft",self.month,self.revision,self.number),
              vault59.field(conn,json.dumps(self.approved),"approved",self.month,self.revision,self.number)))


def _prepare(conn, month):
    if not isinstance(month, str) or not re.fullmatch(r"(?:19[7-9][0-9]|20[0-9]{2})-(?:0[1-9]|1[0-2])", month):
        raise LinkError("请选择 1970 至 2099 年内的有效月份。")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS review36(
            month TEXT PRIMARY KEY NOT NULL,
            revision INTEGER NOT NULL,
            number INTEGER NOT NULL,
            draft TEXT NOT NULL,
            approved TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS review_events36(
            month TEXT NOT NULL,
            revision INTEGER NOT NULL,
            action TEXT NOT NULL CHECK(action IN ('approve', 'withdraw')),
            at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            report TEXT NOT NULL,
            PRIMARY KEY(month, revision)
        )
    """)


def _record(conn, state, action, report):
    # Only the approved public projection belongs in the correction log.
    conn.execute("""
        INSERT INTO review_events36(month, revision, action, report) VALUES (?, ?, ?, ?)
    """, (state.month, state.revision, action,
          vault59.field(conn,json.dumps(report),"history",state.month,state.revision,action)))


def history(db: Path, month: str):
    """Operator-only history. Revision order resolves ties in SQLite's UTC timestamps."""
    with support._ledger(db) as conn:
        _prepare(conn, month)
        rows = conn.execute("""
            SELECT action, at, revision, report FROM review_events36 WHERE month=? ORDER BY revision DESC
        """, (month,))
        return [dict(action=action, at=at, report=json.loads(
            vault59.field(conn,report,"history",month,revision,action,read=True)))
            for action,at,revision,report in rows]


def _read(conn, month):
    _prepare(conn, month)
    # Use the UTC completion window. Receipt fingerprints stay in the private DB.
    rows = conn.execute("""
        SELECT s.order_id, s.amount FROM simulated_support AS s
        JOIN guarded_support AS g USING(order_id)
        WHERE s.status='confirmed' AND g.expired=0 AND g.closed IS NOT NULL
          AND strftime('%Y-%m', s.finished_at)=?
    """, (month,))
    state = _Month(month, {_stamp(key): amount for key, amount in rows})
    saved = conn.execute(
        "SELECT revision,number,draft,approved FROM review36 WHERE month=?", (month,)
    ).fetchone()
    if saved:
        state.revision, state.number, draft, approved = saved
        draft = json.loads(vault59.field(conn,draft,"draft",month,state.revision,state.number,read=True))
        if draft and draft["version"] == state.version:
            state.draft = draft["values"]
        state.approved = json.loads(vault59.field(conn,approved,"approved",month,state.revision,state.number,read=True))
        # New receipts can wait. If a covered receipt went missing, suppress the report.
        if not state.covered.items() <= state.orders.items():
            state.approved = None
    return state


def desk(db: Path, month: str):
    with support._ledger(db) as conn:
        return _read(conn, month).desk()


def public(db: Path, month: str, order=None):
    """Only the caller's server-side session may supply an order ID."""
    with support._ledger(db) as conn:
        state = _read(conn, month)
        key = _stamp(order) if isinstance(order, str) else None
        receipt = "none"
        if key in state.orders:
            receipt = "included" if key in state.covered else "pending"
        return dict(month=month, report=state.report(), pending=len(state.orders)-len(state.covered),
                    receipt=receipt)


def _current(conn, month, version):
    state = _read(conn, month)
    if version != state.version:
        raise LinkError("模拟确认或核对记录已更新，请刷新后重新核对。")
    return state


def save(db: Path, month: str, version: str, values: dict):
    # support._ledger begins IMMEDIATE before reading confirmations and checking the version.
    with support._ledger(db) as conn:
        state = _current(conn, month, version)
        _validate(values, _totals(state.orders)["net"])
        if state.approved == {"orders": state.orders, "values": values}:
            raise LinkError("当前月报已包含相同记录，无需重复提交。")
        state.draft = values
        state.persist(conn)
        return state.desk()


def approve(db: Path, month: str, version: str):
    with support._ledger(db) as conn:
        state = _current(conn, month, version)
        if state.draft is None:
            raise LinkError("请先按当前确认清单核对并保存草稿。")
        _validate(state.draft, _totals(state.orders)["net"])
        state.number += 1
        state.approved = {"orders": state.orders, "values": state.draft}
        state.draft = None
        state.persist(conn)
        _record(conn, state, "approve", state.report())
        return state.desk()


def withdraw(db: Path, month: str, version: str):
    with support._ledger(db) as conn:
        state = _current(conn, month, version)
        if state.approved is None:
            raise LinkError("本月暂无可撤下的月报。")
        report = state.report()
        state.approved = state.draft = None
        state.persist(conn)
        _record(conn, state, "withdraw", report)
        return state.desk()
