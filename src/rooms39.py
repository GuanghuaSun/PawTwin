"""Short-lived single-judge workspaces. Never route by a client-provided filename."""
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from hashlib import sha256
from math import ceil
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
from threading import Lock
import time

from . import link36, pals47, run36, support


SCOPES = {
    "owner": {"/begin", "/action", "/view", "/report", "/issue", "/check", "/revoke", "/stop", "/pals"},
    "desk": {"/desk", "/trail", "/save", "/pals"},
    "audit": {"/desk", "/trail", "/approve", "/withdraw", "/pals"},
    "manage": {"/close", "/renew"},
}
NAME = re.compile(r"judge-([0-9]{10})-([a-f0-9]{64})\.sqlite3")
SIDECARS = ("-journal", "-wal", "-shm")
RETIRING = ".retiring"
CURRENT = ContextVar("judge_ledger")


class Capacity(Exception):
    """The caller should wait or close an unused room."""


class Ledger:
    """One process-wide adapter, with no default path outside a room context."""
    # A demo room has one supporter, even across tabs or renewed role grants.
    shared_confirmation_window = True

    def __fspath__(self):
        return os.fspath(CURRENT.get())

    def __getattr__(self, name):
        return getattr(CURRENT.get(), name)


@contextmanager
def routing(*, test_only=False):
    # Install once for this dedicated server, never switch process globals per request.
    from . import vault59
    from contextlib import nullcontext
    # Only isolated fixture tests may use a short-lived, in-memory key.
    scope = vault59.mounted(vault59.Vault(secrets.token_bytes(32))) if test_only else nullcontext()
    with scope:
        vault59.current()
        original = support.DB
        support.DB = Ledger()
        try:
            yield
        finally:
            support.DB = original


@contextmanager
def selected(path):
    handle = CURRENT.set(path)
    try:
        yield
    finally:
        CURRENT.reset(handle)


def fingerprint(token):
    if not isinstance(token, str) or not re.fullmatch("[A-Za-z0-9_-]{43}", token):
        raise PermissionError
    return sha256(token.encode("ascii")).hexdigest()


def admit(events, limit):
    now = time.monotonic()
    while events and now - events[0] >= 60:
        events.popleft()
    if len(events) >= limit:
        raise Capacity
    events.append(now)


def regular(path):
    mode = path.lstat()
    if not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1 or path.resolve() != path:
        raise OSError("Unsafe room storage")


def present(path):
    try:
        regular(path)
    except FileNotFoundError:
        return False
    return True


@dataclass(eq=False, repr=False)
class Room:
    path: Path
    expires: int
    manager: str
    deadline: float
    owners: run36.Owners = field(default_factory=run36.Owners)
    office: run36.Office = field(default_factory=run36.Office)
    lock: object = field(default_factory=Lock)
    roles: dict = field(default_factory=dict)
    events: deque = field(default_factory=deque)
    retired: bool = False
    prints: object = field(default=None,repr=False)

    def forget(self):
        if self.prints:
            self.prints.forget(self.manager)
        with selected(self.path):
            self.owners.expire(force=True)
        self.roles.clear()

    def issue(self, manage, ttl):
        self.forget()
        grants = {r: secrets.token_urlsafe(32) for r in ("owner", "desk", "audit")}
        self.roles = {fingerprint(k): role for role, k in grants.items()}
        return dict(**grants, manage=manage, expires=self.expires, ttl=ttl)

    def purge(self):
        self.retired = True
        self.forget()
        # A restart during deletion must never reopen a partly erased ledger.
        retiring = self.path.with_name(self.path.name + RETIRING)
        if present(self.path):
            if present(retiring):
                raise OSError("Ambiguous room retirement")
            self.path.rename(retiring)
        for suffix in (*SIDECARS, RETIRING):
            item = self.path.with_name(self.path.name + suffix)
            if present(item):
                item.unlink()


class Rooms:
    def __init__(self, state, ttl=1800, capacity=8, clock=time.time, ticks=time.monotonic):
        if not 1 <= ttl <= 3600 or not 1 <= capacity <= 8:
            raise ValueError("Invalid room bounds")
        self.folder = Path(state).absolute() / "rooms"
        if self.folder.resolve() != self.folder:
            raise OSError("Redirected room directory")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.clock, self.ticks, self.ttl, self.capacity = clock, ticks, ttl, capacity
        self.lock = Lock()
        self.live = {}
        self.events = deque()
        self.prints = None
        self.cleanup_ok = True
        for item in self.folder.iterdir():
            name = item.name
            for suffix in (*SIDECARS, RETIRING):
                if name.endswith(suffix):
                    name = name.removesuffix(suffix)
                    break
            match = NAME.fullmatch(name)
            if match:
                regular(item)
                expires, key = match.groups()
                path = self.folder / name
                if key in self.live:
                    if self.live[key].path != path:
                        raise OSError("Ambiguous recovery metadata")
                    continue
                # Only a complete unexpired main file can be renewed. Clean up
                # orphaned SQLite sidecars and interrupted removals on startup.
                retired = not present(path) or present(self.folder / (name + RETIRING))
                deadline = self.ticks() + min(self.ttl, int(expires) - self.clock())
                self.live[key] = Room(path, int(expires), key, deadline, retired=retired)
        self.sweep()

    def enable_prints(self):
        # The ASGI station calls this once after taking its exclusive state lock.
        from .print_store58 import PrintStore
        self.prints=PrintStore(self.folder.parent,self.clock)
        for room in self.live.values():
            room.prints=self.prints
            room.owners.session_key=fingerprint
        self.prints.recover(self)

    def remaining(self, room):
        # A backwards wall-clock correction must not extend an active demo.
        return ceil(min(room.expires - self.clock(), room.deadline - self.ticks()))

    def sweep(self):
        # Do not block unrelated requests on a busy owner or on model inference.
        with self.lock:
            rooms = list(self.live.values())
        ok = True
        for room in rooms:
            if not room.lock.acquire(blocking=False):
                continue
            try:
                if room.retired or self.remaining(room) <= 0:
                    self.remove(room)
                else:
                    regular(room.path)
                    with selected(room.path):
                        room.owners.expire()
            except OSError:
                ok = False
            finally:
                room.lock.release()
        if self.prints:
            try:
                self.prints.sweep()
            except (OSError,sqlite3.Error,ValueError):
                ok=False
        self.cleanup_ok = ok

    def remove(self, room):
        try:
            room.purge()
        except OSError:
            self.cleanup_ok = False
            raise
        with self.lock:
            self.live.pop(room.manager, None)

    def create(self):
        self.sweep()
        with self.lock:
            if len(self.live) >= self.capacity:
                raise Capacity
            admit(self.events, 20)
            now = int(self.clock())
            expires = now + self.ttl
            manage = secrets.token_urlsafe(32)
            key = fingerprint(manage)
            path = self.folder / f"judge-{expires}-{key}.sqlite3"
            if not NAME.fullmatch(path.name):
                raise ValueError("Invalid system clock")
            path.touch(mode=0o600, exist_ok=False)
            room = Room(path, expires, key, self.ticks() + self.ttl, prints=self.prints)
            if self.prints:
                room.owners.session_key=fingerprint
            try:
                link36.desk(path, run36.current())
                ttl = self.remaining(room)
                if ttl <= 0:
                    raise Capacity
            except Exception:
                room.purge()
                raise
            self.live[key] = room
            return room.issue(manage, ttl)

    def lookup(self, digest):
        with self.lock:
            for room in self.live.values():
                if digest == room.manager or digest in room.roles:
                    return room
        raise PermissionError

    def preflight(self, path, token):
        # Reject ineligible requests before buffering a potentially large upload.
        digest = fingerprint(token)
        room = self.lookup(digest)
        role = "manage" if digest == room.manager else room.roles.get(digest)
        if (room.retired or self.remaining(room) <= 0 or not role or
                (path != "/alive" and path not in SCOPES[role])):
            raise PermissionError
        return room, digest

    @contextmanager
    def active(self, room, path, token):
        with room.lock, selected(room.path):
            # Check again after queueing. /renew or /close may have run meanwhile.
            self.preflight(path, token)
            try:
                yield
            finally:
                # A render or transaction might outlast its room. Drop the
                # result and clean up under the lock before another caller enters.
                if not room.retired and self.remaining(room) <= 0:
                    self.remove(room)
                    raise PermissionError

    def request(self, path, data, token="", session=""):
        if type(data) is not dict:
            raise ValueError
        if session and (path not in SCOPES["owner"] or path in ("/begin", "/pals")):
            raise PermissionError
        if path == "/room":
            if token or session or data:
                raise PermissionError
            return self.create()
        room, digest = self.preflight(path, token)
        with self.active(room, path, token):
            role = "manage" if digest == room.manager else room.roles[digest]
            now = int(self.clock())
            if path in ("/close", "/renew", "/alive") and data:
                raise ValueError
            if path == "/close":
                self.remove(room)
                return dict(closed=True)
            regular(room.path)
            if path == "/alive":
                return dict(expires=room.expires, ttl=self.remaining(room))
            admit(room.events, 210)
            if path == "/renew":
                return room.issue(token, self.remaining(room))
            if path == "/pals":
                return pals47.request(room.path, role, data, now)
            if role == "owner":
                if path == "/begin" and len(room.owners.live) >= 2:
                    raise Capacity
                if path != "/begin" and room.owners.session_key(session) not in room.owners.live:
                    raise PermissionError
                result=room.owners.request(path, data, session)
                if path=="/begin" and self.prints:
                    from .print_store58 import Delivery
                    key=fingerprint(result["token"])
                    room.owners.live[key].studio._delivery=Delivery(self.prints,room.manager,digest,key,room.expires)
                return result
            return room.office.request(path, data, room.office.key)
