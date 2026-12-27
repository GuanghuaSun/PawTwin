"""Opt-in round aggregates and bounded, server-side resource budgets."""

from collections import Counter, deque
from contextlib import closing
from dataclasses import dataclass, field
from math import ceil
from pathlib import Path
import sqlite3
from threading import Lock
from time import monotonic
from uuid import uuid4

from . import support


STEPS = ("started", "matched", "card", "support", "order", "confirmed")
SIDE = ("skip", "download_click")
FLAGS = ("rapid_orders", "recent_confirmation", "global_orders", "pending",
         "invalid_amount", "invalid_transition", "burst", "global_burst", "replay", "repeated_failure")
WINDOW = 10
PER_SESSION = 12
PROCESS_LIMIT = 60
_shared_times = deque()
_lock = Lock()


def analytics_path():
    return support.DB.with_name("participation.sqlite3")


def _trim(queue, now):
    while queue and queue[0] <= now-WINDOW:
        queue.popleft()


@dataclass
class Budget:
    """Shared by rounds in a single connection. Does not need analytics consent."""

    key: str = field(default_factory=lambda: uuid4().hex, repr=False)
    times: deque = field(default_factory=deque, repr=False)

    def admit(self):
        with _lock:
            now = monotonic()
            for queue, limit, cause in ((self.times, PER_SESSION, "burst"),
                                        (_shared_times, PROCESS_LIMIT, "global_burst")):
                _trim(queue, now)
                if len(queue) >= limit:
                    return cause, max(1, ceil(queue[0]+WINDOW-now))
            self.times.append(now)
            _shared_times.append(now)
            return "", 0


def _update(path, prev, current):
    path.parent.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(path, timeout=.4)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS totals (
                       metric TEXT PRIMARY KEY, n INTEGER NOT NULL CHECK(n >= 0))""")
        # Changing a clean round into a flagged one removes its earlier clean counts.
        for key in prev-current:
            if db.execute("UPDATE totals SET n=n-1 WHERE metric=? AND n>0", (key,)).rowcount != 1:
                raise sqlite3.IntegrityError("Missing prior counter")
        for key in current-prev:
            db.execute("""INSERT INTO totals(metric, n) VALUES (?,1)
                          ON CONFLICT(metric) DO UPDATE SET n=n+1""", (key,))


@dataclass
class Round:
    """Only counters reach disk. No identifiers, payloads or individual event log."""

    enabled: bool = False
    steps: set = field(default_factory=set)
    signals: Counter = field(default_factory=Counter)
    flags: set = field(default_factory=set)
    saved: set = field(default_factory=set)
    unavailable: bool = False
    path: Path | None = None

    def reached(self, step):
        if not self.enabled:
            return
        if step in STEPS:
            # Require real prerequisites. Never fill gaps from a client-reported outcome.
            if not set(STEPS[:STEPS.index(step)]) <= self.steps:
                return
        elif step not in SIDE or "card" not in self.steps:
            return
        self.steps.add(step)
        self.flush()

    def signal(self, reason):
        if not self.enabled or reason not in FLAGS or "started" not in self.steps:
            return
        self.signals[reason] += 1
        threshold = {"replay": 3, "invalid_transition": 3, "repeated_failure": 2}.get(reason, 1)
        if self.signals[reason] >= threshold:
            self.flags.add(reason)
            self.flush()

    def flush(self):
        current = {"all."+key for key in self.steps}
        if self.flags:
            current.add("all.flagged")
            current.update("flag."+key for key in self.flags)
        else:
            current.update("clean."+key for key in self.steps)
        if current == self.saved:
            return
        try:
            _update(self.path or analytics_path(), self.saved, current)
        except (sqlite3.Error, OSError):
            # No retry on a hot loop. The next milestone can replay the aggregate delta.
            self.unavailable = True
        else:
            self.saved = current
            self.unavailable = False


def snapshot(path: Path):
    counts = {}
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
            counts = dict(db.execute("SELECT metric,n FROM totals"))

    def group(name):
        return {key: counts.get(name+"."+key, 0) for key in STEPS+SIDE+("flagged",)}

    return dict(funnel=group("all"), clean=group("clean"),
                flags={key: counts["flag."+key] for key in FLAGS if counts.get("flag."+key)})
