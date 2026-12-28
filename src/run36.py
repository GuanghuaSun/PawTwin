"""Short-lived owner sessions and the shared food fund worksheet."""
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
import secrets
import sqlite3
from threading import Lock
import time

from . import link36, receipt36, support

IDLE = 15 * 60
OWNER = {"/": "connect36/owner.html", "/studio.js": "studio/studio.js",
         "/studio.css": "studio/studio.css", "/owner.js": "connect36/owner.js",
         "/transparency.js": "connect36/transparency.js",
         "/transparency.css": "connect36/transparency.css"}
OFFICE = {"/": "connect36/desk.html", "/desk.js": "connect36/desk.js",
          "/base.css": "shelter35/base.css", "/ledger.js": "shelter35/ledger.js",
          "/budget.css": "shelter35/budget.css", "/budget.js": "shelter35/budget.js"}


def current():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def period(data, default):
    m = data.get("month", default)
    if (not isinstance(m, str) or not re.fullmatch(r"(?:19[7-9]\d|20\d\d)-(?:0[1-9]|1[012])", m)
            or m > current()):
        raise ValueError
    return m


def report_for(studio, data):
    if set(data) - {"month"}:
        raise ValueError
    order = studio.order if studio.status == "confirmed" else None
    month = current()
    if order:
        # An order confirmed close to midnight belongs to its database UTC period.
        with closing(sqlite3.connect(support.DB)) as con:
            month, = con.execute("SELECT substr(finished_at,1,7) FROM simulated_support "
                                 "WHERE order_id=? AND status='confirmed'", (order,)).fetchone()
    selected = period(data, month)
    return link36.public(support.DB, selected, order if selected == month else None)


@dataclass
class Session:
    studio: object = field(repr=False)
    lock: object = field(default_factory=Lock)
    seen: float = field(default_factory=time.monotonic)


class Owners:
    def __init__(self):
        self.session_key = lambda token: token
        self.live = {}
        self.lock = Lock()

    def expire(self, force=False):
        with self.lock:
            for key, session in list(self.live.items()):
                if not session.lock.acquire(blocking=force):
                    continue
                try:
                    if self.live.get(key) is not session:
                        continue
                    if force or time.monotonic() - session.seen > IDLE:
                        self.live.pop(key)
                        session.studio.dispatch(dict(type="reset", revision=session.studio.revision))
                finally:
                    session.lock.release()

    def request(self, path, data, token):
        from .competition_flow import Studio
        from .studio_ui import payload
        if path == "/begin" and not data and not token:
            key = secrets.token_urlsafe(32)
            with self.lock:
                if len(self.live) >= 12:
                    raise ValueError
                s = self.live[self.session_key(key)] = Session(Studio(study_done=True))
            return dict(token=key, view=payload(s.studio))
        token = self.session_key(token)
        with self.lock:
            session = self.live.get(token)
        if not session:
            raise ValueError
        with session.lock:
            if self.live.get(token) is not session or time.monotonic() - session.seen > IDLE:
                raise ValueError
            studio = session.studio
            session.seen = time.monotonic()
            if path == "/stop" and not data:
                studio.dispatch(dict(type="reset", revision=studio.revision))
                self.live.pop(token, None)
                return dict(ok=True)
            if path == "/report":
                return report_for(studio, data)
            if path == "/issue" and set(data) == {"revision"}:
                if (type(data["revision"]) is not int or data["revision"] != studio.revision
                        or studio.status != "confirmed" or not studio.order):
                    raise ValueError
                return dict(code=receipt36.issue(support.DB, studio.order))
            if path == "/check" and set(data) == {"code"}:
                m, order = receipt36.lookup(support.DB, data["code"])
                return link36.public(support.DB, m, order)
            if path == "/revoke" and set(data) == {"code"}:
                receipt36.revoke(support.DB, data["code"])
                return dict(ok=True)
            if path == "/view":
                if set(data)=={"ackPrint"}:
                    studio.acknowledge(data["ackPrint"])
                    return dict(ok=True)
                if data:
                    if set(data)!={"waitPrint"} or data["waitPrint"] is not True:
                        raise ValueError
                    studio.wait_print()
                return dict(view=payload(studio))
            if path != "/action" or data.get("type") == "survey":
                raise ValueError
            if not studio.dispatch({**data, "participate": False}):
                raise ValueError
            return dict(view=payload(studio, known_print=data.get("knownPrint")))


class Office:
    def __init__(self):
        self.key = secrets.token_urlsafe(32)

    def request(self, path, data, token):
        if not secrets.compare_digest(token, self.key):
            raise PermissionError
        m = period(data, current())
        db = support.DB
        if path == "/trail" and set(data) == {"month"}:
            return dict(events=link36.history(db, m))
        if path == "/desk" and not set(data) - {"month"}:
            result = link36.desk(db, m)
        elif path == "/save" and set(data) == {"month", "version", "values"}:
            result = link36.save(db, m, data["version"], data["values"])
        elif path in {"/approve", "/withdraw"} and set(data) == {"month", "version"}:
            fn = link36.approve if path == "/approve" else link36.withdraw
            result = fn(db, m, data["version"])
        else:
            raise ValueError
        return result
