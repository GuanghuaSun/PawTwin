"""Local-only aggregate telemetry and a heartbeat reader. No request fields enter this module."""
import argparse
from bisect import bisect_left
from collections import deque
import json
import math
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
from threading import Lock
import time


FILE = "monitor59.json"
INTERVAL = 3
STALE = 15
BUCKETS = (50, 100, 250, 500, 1000, 2000, 5000, 15000)
STATES = ("ready", "degraded", "unavailable")
ALARMS = frozenset({
    "model_degraded", "probe_unavailable", "cleanup_failed", "queue_unavailable",
    "queue_saturated", "inbox_full", "queue_old", "disk_unknown", "disk_low",
    "server_error", "throttled", "slow_requests", "stopped", "print_error",
})


def private_folder(folder):
    info = folder.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077 or folder.resolve() != folder):
        raise ValueError("Unsafe monitor folder")


def private_file(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise ValueError("Unsafe monitor file")


def replace(folder, report):
    private_folder(folder)
    target = folder / FILE
    try:
        private_file(target.lstat())
    except FileNotFoundError:
        pass
    # A heartbeat can be regenerated. Atomic visibility matters, durable writes do not.
    fd, name = tempfile.mkstemp(prefix=".pulse-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="ascii") as out:
            os.fchmod(fd, 0o600)
            json.dump(report, out, sort_keys=True, allow_nan=False, separators=(",", ":"))
            out.write("\n")
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)


class Traffic:
    def __init__(self):
        self.lock = Lock()
        self.totals = dict(in_flight=0, peak=0, completed=0, interrupted=0,
                           rejected_4xx=0, forbidden_403=0, limited_429=0, errors_5xx=0)
        self.latency = [0] * (len(BUCKETS)+1)
        self.recent = deque(maxlen=60)
        self.print_errors = dict(print_storage=0, print_failed=0, print_timeout=0)
        self.last_print_error = -math.inf

    def print_error(self, code):
        # Count returned error views, including repeated reads of the same problem.
        with self.lock:
            if type(code) is str and code in self.print_errors:
                self.print_errors[code] += 1
                self.last_print_error = time.monotonic()

    def start(self):
        with self.lock:
            t = self.totals
            t["in_flight"] += 1
            t["peak"] = max(t["peak"], t["in_flight"])
        return time.monotonic()

    def finish(self, started, status):
        now = time.monotonic()
        elapsed = 1000 * (now-started)
        with self.lock:
            t = self.totals
            t["in_flight"] -= 1
            if status is None:
                t["interrupted"] += 1
                return
            t["completed"] += 1
            t["rejected_4xx"] += 400 <= status < 500
            t["forbidden_403"] += status == 403
            t["limited_429"] += status == 429
            t["errors_5xx"] += 500 <= status < 600
            self.latency[bisect_left(BUCKETS, elapsed)] += 1
            # At most sixty aggregate records, even under a rapid stream of requests.
            if not self.recent or self.recent[-1][0] != int(now):
                self.recent.append([int(now), 0, 0, 0])
            second = self.recent[-1]
            second[1] += 500 <= status < 600
            second[2] += status == 429
            second[3] += elapsed > 5000

    def read(self):
        with self.lock:
            cutoff = int(time.monotonic()) - 60
            window = [row for row in self.recent if row[0] > cutoff]
            totals = [sum(row[i] for row in window) for i in range(1, 4)]
            return dict(**self.totals, print_error_views=self.print_errors.copy(),
                        print_error_recent=self.last_print_error > time.monotonic() - 60,
                        latency_ms=dict(upper_bounds=list(BUCKETS), bins=self.latency.copy()),
                        last_60s=dict(zip(("errors_5xx", "limited_429", "over_5s"), totals)))


def queue_stats(store):
    # The encrypted payload, ownership and identifiers never enter the result set.
    with store.access() as db:
        rows = db.execute("SELECT state, count(*), min(created) FROM jobs GROUP BY state").fetchall()
    result = dict(queued=0, running=0, ready=0, slots=6, capacity=16,
                  oldest_active_s=0, oldest_ready_s=0)
    now = store.clock()
    for state, count, created in rows:
        if state not in ("queued", "running", "ready") or not math.isfinite(created):
            raise ValueError("Invalid queue summary")
        result[state] = count
        key = "oldest_ready_s" if state == "ready" else "oldest_active_s"
        result[key] = max(result[key], int(now - created))
    return result


def alarms(data):
    out = []
    if data["stopped"]:
        out.append("stopped")
    if data["health"] == "degraded":
        out.append("model_degraded")
    elif data["health"] != "ready":
        out.append("probe_unavailable")
    if not data["cleanup_ok"]:
        out.append("cleanup_failed")
    q = data["queue"]
    if q is None:
        out.append("queue_unavailable")
    else:
        active = q["running"] + q["queued"]
        if active >= q["slots"]:
            out.append("queue_saturated")
        if active + q["ready"] >= q["capacity"]:
            out.append("inbox_full")
        if q["oldest_active_s"] >= 20:
            out.append("queue_old")
    free = data["free_mib"]
    if free is None:
        out.append("disk_unknown")
    elif free < 640:
        out.append("disk_low")
    if data["http"]["print_error_recent"]:
        out.append("print_error")
    recent = data["http"]["last_60s"]
    if recent["errors_5xx"]:
        out.append("server_error")
    if recent["limited_429"] >= 5:
        out.append("throttled")
    if recent["over_5s"] >= 3:
        out.append("slow_requests")
    return sorted(out)


class Observer:
    def __init__(self, rooms, probe):
        self.traffic = Traffic()
        self.rooms, self.probe = rooms, probe
        self.folder = rooms.folder.parent
        self.boot = time.monotonic()
        self.failures = 0
        self.failing = False

    def collect(self, sweeping, stopped=False):
        try:
            queue = queue_stats(self.rooms.prints)
        except Exception:
            queue = None
        try:
            free = shutil.disk_usage(self.folder).free // 2**20
        except OSError:
            free = None
        try:
            state = self.probe.check()[0]["state"]
        except Exception:
            state = "unavailable"
        data = dict(schema=1, heartbeat=int(time.time()), uptime_s=int(time.monotonic()-self.boot),
                    stopped=stopped, health=state if state in STATES else "unavailable",
                    cleanup_ok=bool(sweeping and self.rooms.cleanup_ok), free_mib=free,
                    queue=queue, http=self.traffic.read(), write_failures=self.failures)
        data["alerts"] = alarms(data)
        return data

    def publish(self, sweeping, stopped=False):
        try:
            replace(self.folder, self.collect(sweeping, stopped))
        except Exception:
            self.failures += 1
            if not self.failing:
                self.failing = True
                try:
                    print("Station monitor snapshot unavailable", file=sys.stderr, flush=True)
                except OSError:
                    pass
            return False
        self.failing = False
        return True


def check(folder):
    """Return only fixed alarm codes. Never echo parsed data, file paths or exception text."""
    try:
        folder = Path(folder).absolute()
        private_folder(folder)
        target = folder / FILE
        private_file(target.lstat())
        with os.fdopen(os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            private_file(os.fstat(f.fileno()))
            raw = f.read(16385)
        if len(raw) > 16384:
            raise ValueError("Oversized snapshot")
        d = json.loads(raw)
        if (d["schema"] != 1 or d["health"] not in STATES or type(d["heartbeat"]) is not int
                or d["alerts"] != alarms(d) or not set(d["alerts"]) <= ALARMS):
            raise ValueError("Invalid snapshot")
        age = int(time.time()) - d["heartbeat"]
        if not 0 <= age <= STALE:
            return 2, ["stale_heartbeat"]
        return int(bool(d["alerts"])), d["alerts"]
    except Exception:
        return 2, ["monitor_unavailable"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    code, alerts = check(parser.parse_args().state)
    print(json.dumps(dict(ok=not code, alerts=alerts)))
    sys.exit(code)
