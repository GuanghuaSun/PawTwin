"""Anonymous first-passage histograms and independently volunteered survey counts."""

from bisect import bisect_left
from contextlib import closing
from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
import sqlite3
from time import monotonic

from . import support
from .fund_metrics import STEPS


GROUPS = ("local", "A", "B")
SIDE = ("download_click", "skip", "cooldown_seen", "blocked")
INTERVALS = ("to_match", "to_card", "to_support", "to_order", "to_confirm")
BOUNDS = (5, 15, 30, 60, 120, 300)
PERF_BOUNDS = (.005, .01, .025, .05, .1, .25, .5, 1, 2, 5, 15, 30, 60, 120, 300)
PERFORMANCE = ("edit", "dinov2_encode", "dinov2_total", "hsv_encode", "hsv_total")
PERFORMANCE25 = PERFORMANCE + ("dinov2_acquire", "dinov2_search", "dinov2_previews",
                               "hsv_acquire", "hsv_search", "hsv_previews")
COHORTS = ("eligible", "cooling", "unknown")
CARD_STEPS = STEPS[STEPS.index("card"):]
RATINGS = ("trust", "satisfaction")
QUIZ = ("purpose", "net", "charge")
# Each first choice is the answer key, independent of the presentation order.
_CHOICES = {
    "purpose": ("food", "pet", "site", "unsure"),
    "net": ("18.40", "20", "1.60", "unsure"),
    "charge": ("0", "20", "18.40", "unsure"),
}


def ux_path():
    return support.DB.with_name("ux.sqlite3")


def _increment(path, group, keys, version=24):
    # Keep the original cumulative reports and the versioned subset atomic.
    counters = [k for k in keys if k.startswith(("step.", "time.", "survey."))]
    counters.extend(f"v{version}." + k for k in keys)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=.4)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS ux_totals (
                        cohort TEXT NOT NULL CHECK(cohort IN ('local', 'A', 'B')),
                        metric TEXT NOT NULL,
                        n INTEGER NOT NULL CHECK(n >= 0),
                        PRIMARY KEY(cohort, metric))""")
        db.executemany("""INSERT INTO ux_totals(cohort, metric, n) VALUES (?, ?, 1)
                          ON CONFLICT(cohort, metric) DO UPDATE SET n=n+1""",
                       ((group, key) for key in counters))


def _seconds(value):
    return type(value) in (float, int) and value >= 0 and isfinite(value)


def _grade_survey(answers):
    if not isinstance(answers, dict) or set(answers) != set(RATINGS + QUIZ):
        raise ValueError("Expected exactly five survey answers")
    keys = ["survey.responses"]
    feedback = {}
    for key in RATINGS:
        rating = answers[key]
        if type(rating) is not int or not 1 <= rating <= 5:
            raise ValueError("Expected an integer rating from 1 to 5")
        keys.append(f"survey.{key}.{rating}")
    for key in QUIZ:
        value = answers[key]
        choices = _CHOICES[key]
        if type(value) is not str or value not in choices:
            raise ValueError("Unexpected survey choice")
        grade = "unsure" if value == "unsure" else "correct" if value == choices[0] else "wrong"
        feedback[key] = grade
        keys.append(f"survey.{key}.{grade}")
    return keys, feedback


@dataclass
class Journey:
    """Monotonic readings and quiz feedback stay in session memory. Disk holds counts."""

    enabled: bool = False
    group: str = "local"
    path: Path | None = None
    version: int = 24
    submitted: bool = field(default=False, init=False)
    feedback: dict = field(default_factory=dict, init=False, repr=False)
    unavailable: bool = field(default=False, init=False)
    _seen: set = field(default_factory=set, init=False, repr=False)
    _pending: set = field(default_factory=set, init=False, repr=False)
    _last: float | None = field(default=None, init=False, repr=False)
    _requested: float | None = field(default=None, init=False, repr=False)
    _acquired: float | None = field(default=None, init=False, repr=False)
    _ranked: float | None = field(default=None, init=False, repr=False)
    _cohort: str = field(default="unknown", init=False, repr=False)

    def __post_init__(self):
        if type(self.group) is not str or self.group not in GROUPS:
            raise ValueError("Unknown UX cohort")
        if type(self.version) is not int or self.version not in (24, 25):
            raise ValueError("Unknown UX version")

    def begin_search(self, now=None):
        """Start once after validation. Polling and retries retain the first request."""
        if (self.enabled is not True or "started" not in self._seen or "matched" in self._seen
                or "requested" in self._seen):
            return
        self._seen.add("requested")
        stamp = monotonic() if now is None else now
        if _seconds(stamp) and self._last is not None and stamp >= self._last:
            self._requested = stamp

    def engine_ready(self):
        # A successful retry supersedes any previous partial search.
        if self.version == 25 and self._requested is not None:
            self._acquired, self._ranked = monotonic(), None

    def ranked(self):
        if self.version == 25 and self._requested is not None:
            self._ranked = monotonic()

    def _performance(self, stamp, method, encode_seconds):
        # Only successful first matches contribute. Never subtract independent quantiles.
        if (method not in ("dinov2", "hsv") or self._requested is None
                or self._last is None or stamp is None or stamp < self._requested):
            return
        total = stamp - self._requested
        values = {"edit": self._requested - self._last, method + "_total": total}
        if (_seconds(self._acquired) and _seconds(self._ranked)
                and self._requested <= self._acquired <= self._ranked <= stamp):
            values[method + "_acquire"] = self._acquired - self._requested
            values[method + "_search"] = self._ranked - self._acquired
            values[method + "_previews"] = stamp - self._ranked
        if _seconds(encode_seconds) and encode_seconds <= values.get(method + "_search", total):
            values[method + "_encode"] = encode_seconds
        for name, seconds in values.items():
            self._pending.add(f"perf.{name}.{bisect_left(PERF_BOUNDS, seconds)}")
        self._requested = self._acquired = self._ranked = None

    def _advance(self, step, now, cooldown, method, encode_seconds):
        i = STEPS.index(step)
        if i and STEPS[i-1] not in self._seen:
            return False
        stamp = monotonic() if now is None else now
        if not _seconds(stamp):
            stamp = None
        if stamp is not None and self._last is not None:
            if stamp >= self._last:
                bucket = bisect_left(BOUNDS, stamp - self._last)
                self._pending.add(f"time.{INTERVALS[i-1]}.{bucket}")
            else:
                # A clock anomaly is missing data, never a zero-second observation.
                stamp = None
        if step == "matched":
            self._performance(stamp, method, encode_seconds)
        if step == "card" and type(cooldown) is int and cooldown >= 0:
            self._cohort = "cooling" if cooldown else "eligible"
        if step in CARD_STEPS:
            # Never reclassify a round after expiry, restyling or a retry.
            self._pending.add(f"cohort.{self._cohort}.{step}")
        self._last = stamp
        return True

    def reached(self, step, now=None, *, cooldown=None, method=None, encode_seconds=None):
        """Count first arrivals once, including time across retries and backtracking."""
        if self.enabled is not True or step not in STEPS + SIDE:
            return
        if step not in self._seen:
            if step in STEPS:
                if not self._advance(step, now, cooldown, method, encode_seconds):
                    return
            else:
                required = "card" if step in ("download_click", "skip") else "started"
                if required not in self._seen:
                    return
            self._seen.add(step)
            self._pending.add(f"step.{step}")
        if self._pending:
            try:
                _increment(self.path or ux_path(), self.group, self._pending, self.version)
            except (OSError, sqlite3.Error):
                self.unavailable = True
            else:
                self._pending.clear()
                self.unavailable = False

    def submit(self, answers):
        """A deliberate survey submission is separate from behavioral opt-in."""
        if self.submitted:
            return False
        keys, feedback = _grade_survey(answers)
        _increment(self.path or ux_path(), self.group, keys, self.version)
        self.feedback = feedback
        self.submitted = True
        return True


def _snapshot(path, *, version=None):
    """Read only known aggregate counters. Do not create a database on first view."""
    path = path or ux_path()
    counts = {}
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
            counts = {(g, k): n for g, k, n in db.execute("SELECT cohort, metric, n FROM ux_totals")}

    def group(name):
        def get(key):
            return counts.get((name, f"v{version}." + key if version else key), 0)

        steps = {key: get(f"step.{key}") for key in STEPS + SIDE}
        timings = {key: {"bins": [get(f"time.{key}.{i}") for i in range(len(BOUNDS)+1)]}
                   for key in INTERVALS}
        survey = {"responses": get("survey.responses")}
        for key in RATINGS:
            survey[key] = [get(f"survey.{key}.{i}") for i in range(1, 6)]
        for key in QUIZ:
            survey[key] = {grade: get(f"survey.{key}.{grade}")
                           for grade in ("correct", "unsure", "wrong")}
        result = dict(steps=steps, timings=timings, survey=survey)
        if version:
            result["cohorts"] = {
                status: {step: get(f"cohort.{status}.{step}") for step in CARD_STEPS}
                for status in COHORTS
            }
            result["performance"] = {
                k: {"bins": [get(f"perf.{k}.{i}") for i in range(len(PERF_BOUNDS)+1)]}
                for k in (PERFORMANCE25 if version == 25 else PERFORMANCE)
            }
        return result

    return {name: group(name) for name in GROUPS}


def snapshot(path=None):
    """Cumulative counters including rounds predating the instrumented search."""
    return _snapshot(path)


def snapshot24(path=None):
    """Only measurements made under the Stage 24 definitions."""
    return _snapshot(path, version=24)


def snapshot25(path=None):
    """Keep revised questionnaire answers and latency probes out of Stage 24."""
    return _snapshot(path, version=25)
