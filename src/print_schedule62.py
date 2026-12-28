"""Schedule at worker pickup, without acquiring a session lock or delaying an idle worker."""
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from threading import Lock
from time import monotonic

# A large canvas usually costs more. Start it while another worker can process short jobs.
COST = {"poster": 3, "postcard": 2, "wallpaper": 1}
AGE_SECONDS = .180
MAX_PASSES = 1


class Permit:
    """One owner at a time. A failed handoff and a finished draw share one release."""
    def __init__(self, slot):
        self.slot = slot

    def release(self):
        if self.slot is not None:
            self.slot.release()
            self.slot = None


@dataclass(eq=False, repr=False)
class Entry:
    call: object
    args: tuple
    future: Future
    passes: int = 0

    @property
    def job(self):
        return self.args[0]

    def abandon(self):
        # A queued ticket still belongs to the encrypted inbox. Release only its in-memory slot.
        self.args[-1].release()


def pick(entries, now, poster_active=False):
    # Only adjacent entries may swap. Never put another large job ahead of a busy poster.
    head = entries[0]
    protected = (head.passes >= MAX_PASSES or now-head.job.queued >= AGE_SECONDS
                 or head.job.discarded.is_set())
    index = 0
    if len(entries) >= 2 and not protected:
        first, second = head.job.kind, entries[1].job.kind
        if poster_active:
            index = int(COST.get(second,1) < COST.get(first,1))
        elif first != "poster" and second == "poster":
            index = 1
    if index:
        head.passes += 1
    chosen = entries[index]
    if chosen.job.profile is not None:
        try:
            chosen.job.profile["overtakes"] = index
        except MemoryError:
            # An optional timing field must not strand an admitted job.
            pass
    return entries.pop(index)


class PrintPool:
    """Two workers and one FIFO admission list. The station bounds outstanding work at six."""
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="keepsake")
        self.lock = Lock()
        self.pending = []
        self.closed = False
        self.posters = 0

    def submit(self, call, *args):
        if not args:  # Warm-up barriers exercise both underlying threads directly.
            return self.pool.submit(call)
        entry = Entry(call, (*args[:-1], Permit(args[-1])), Future())
        with self.lock:
            if self.closed:
                raise RuntimeError("Print pool stopped")
            self.pending.append(entry)
            try:
                self.pool.submit(self._take)
            except BaseException:
                self.pending.remove(entry)
                raise
        return entry.future

    def _take(self):
        with self.lock:
            if not self.pending:
                return
            entry = pick(self.pending, monotonic(), self.posters > 0)
            poster = entry.job.kind == "poster"
            self.posters += int(poster)
        try:
            if not entry.future.set_running_or_notify_cancel():
                entry.abandon()
                return
            result = entry.call(*entry.args)
        except BaseException:
            # The callable may have failed before entering its own finally clause.
            entry.abandon()
            # Do not retain tracebacks with private arguments or leave an unresolved future.
            entry.future.set_result(("print_failed", None))
        else:
            entry.abandon()
            entry.future.set_result(result)
        finally:
            if poster:
                with self.lock:
                    self.posters -= 1

    def shutdown(self, wait=True, *, cancel_futures=False):
        with self.lock:
            self.closed = True
            cancelled = []
            if cancel_futures:
                cancelled, self.pending = self.pending, []
        for entry in cancelled:
            entry.abandon()
            entry.future.cancel()
        self.pool.shutdown(wait=wait, cancel_futures=cancel_futures)
