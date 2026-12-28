"""Bound CPU inference concurrency and waiting independently for each engine."""
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Condition
from time import monotonic


# Explicitly scope the compact readout to one explanation, never gallery builds.
_probe_mode = ContextVar("pawtwin_occlusion", default=False)


@contextmanager
def probe_batch():
    token = _probe_mode.set(True)
    try:
        yield
    finally:
        _probe_mode.reset(token)


def measuring_probes():
    return _probe_mode.get()


class InferenceBusy(RuntimeError):
    """Capacity was exhausted before acquiring a slot, no inference ran."""


class InferenceGate:
    """FIFO admission. The queue holds opaque tickets only, never image objects."""

    def __init__(self, slots=2, pending=6, timeout=2.0):
        if slots < 1 or pending < 0 or not 0 < timeout <= 60:
            raise ValueError("Invalid inference limits")
        self._condition = Condition()
        self._pending = deque()
        self._capacity = slots
        self._free = slots
        self._limit = pending
        self._timeout = timeout

    @contextmanager
    def explanation(self):
        # Occlusion needs a baseline plus four probes. Keep the same bounded FIFO.
        self.acquire(timeout=8.0)
        try:
            yield
        finally:
            self.release()

    def acquire(self, *, timeout=None):
        end = monotonic() + (self._timeout if timeout is None else timeout)
        with self._condition:
            if self._free and not self._pending:
                self._free -= 1
                return True
            if len(self._pending) >= self._limit:
                raise InferenceBusy("Inference queue is full")
            ticket = object()
            self._pending.append(ticket)
            try:
                while not self._free or self._pending[0] is not ticket:
                    left = end - monotonic()
                    if left <= 0:
                        raise InferenceBusy("Inference queue timed out")
                    self._condition.wait(left)
                if monotonic() >= end:
                    raise InferenceBusy("Inference queue timed out")
                self._free -= 1
                return True
            finally:
                self._pending.remove(ticket)
                self._condition.notify_all()

    def release(self):
        with self._condition:
            if self._free == self._capacity:
                raise RuntimeError("No occupied inference slot")
            self._free += 1
            self._condition.notify_all()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()


def inference_gate(method):
    # Two inference slots share one immutable model. Keep HSV independently available.
    return InferenceGate(slots=2 if method == "dinov2" else 1)
