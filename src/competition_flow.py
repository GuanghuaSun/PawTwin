"""Server-owned state for a single PawTwin session. No photos in the ledger."""

import base64
import binascii
import os
from concurrent.futures import Future, wait
from dataclasses import dataclass, field
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import sqlite3
from threading import Barrier, BoundedSemaphore, Event
from time import monotonic, thread_time
from uuid import uuid4

from PIL import Image, ImageStat

from . import competition_search as search
from .competition_search import preview as _preview
from . import gallery27, support, print_store58
from .print_schedule62 import PrintPool
from .pals47 import NAMES
from .fund_metrics import Budget, Round
from .inference29 import InferenceBusy
from .ux_metrics import Journey
from .competition_card import NAME_LIMIT, THEMES
from .framing import selection_box, valid_focus
from .prints45 import render_print, SIZES, MESSAGE_LIMIT, DEFAULT_MESSAGE, DEFAULT_ZH
from .retrieval import MAX_BYTES, pixel_hash, read_upload

# Two bounded CPU workers share the same durable inbox and six admission slots.
_PRINT_SLOT = BoundedSemaphore(6)
_RENDERER = PrintPool()


def warm_prints():
    """Exercise fonts, JPEG and both worker threads before admitting traffic."""
    ready = Barrier(2, timeout=12)
    def prime():
        im = Image.new("RGB",(96,96),"#407e70")
        ready.wait()
        data = render_print(im, im, "Demo", "Demo", "forest", "postcard", "Hello",
                            credits=[("Right", "Synthetic")])
        if not data.startswith(b"\xff\xd8"):
            raise RuntimeError("Print engine did not initialize")
    workers = [_RENDERER.submit(prime) for _ in range(2)]
    for worker in workers:
        worker.result(timeout=25)
_QUEUE_LIMIT = 24.0
_RESULT_LIMIT = 35.0


@dataclass(repr=False)
class _PrintJob:
    index: int
    name: str
    theme: str
    kind: str
    message: str
    language: str
    revision: int
    queued: float = field(default_factory=monotonic)
    started: Event = field(default_factory=Event)
    timing: dict = field(default_factory=dict)
    discarded: Event = field(default_factory=Event)
    result: Future | None = None
    ticket: int = 0
    store: object = None
    profile: dict | None = field(default=None, repr=False)
    identity: tuple | None = field(default=None, repr=False)


def _render(job, photo, crop, focus, portrait, twin, credits, permit):
    # Commit JPEG before waking waiting clients. Only a live ticket can complete.
    try:
        if job.profile:
            try:
                job.profile["picked"] = monotonic()
            except MemoryError:
                pass
        if job.store and not job.store.start(job.ticket):
            return "print_timeout", None
        error, jpeg = _draw(job, photo, crop, focus, portrait, twin, credits)
        if job.store:
            if error or job.discarded.is_set():
                job.store.drop(job.ticket)
                return error or "print_timeout", None
            if not job.store.complete(job,jpeg):
                return "print_timeout", None
            if job.profile:
                # Build separately so a missing field leaves both standard durations intact.
                try:
                    p = job.profile
                    # Adjacent intervals share one monotonic clock. Record durations only.
                    ms = lambda t: round(1000*t, 3)
                    job.timing = dict(job.timing, snapshotMs=ms(p["snap"]-job.queued),
                        lockMs=ms(p["saveLocked"]-p["snap"]), sealMs=ms(p["seal"]),
                        saveMs=ms(p["saved"]-p["saveLocked"]-p["seal"]),
                        dispatchMs=ms(p["draw"]-p["saved"]), finishMs=ms(monotonic()-p["end"]),
                        saveCommitMs=ms(p["saveCommit"]), finishSealMs=ms(p["sealed"]-p["end"]),
                        finishLockMs=ms(p["finishLocked"]-p["sealed"]),
                        finishCommitMs=ms(p["finishCommit"]),
                        saveBatch=p["saveBatch"], finishBatch=p["finishBatch"],
                        queueMs=ms(p["picked"]-p["saved"]), claimMs=ms(p["draw"]-p["picked"]),
                        drawCpuMs=ms(p["cpu"]), overtakes=p.get("overtakes",0),
                        layoutMs=ms(p.get("encoding",p["end"])-p["draw"]),
                        encodeMs=ms(p["end"]-p.get("encoding",p["end"])),
                        plateHit=p.get("plateHit",0))
                except (KeyError, MemoryError):
                    pass
        return error, jpeg
    except (OSError, sqlite3.Error, ValueError):
        return "print_storage", None
    finally:
        permit.release()


def _draw(job, photo, crop, focus, portrait, twin, credits):
    # No Studio, database handle, token or session lock enters this thread.
    try:
        if job.discarded.is_set() or monotonic() - job.queued >= _QUEUE_LIMIT:
            return "print_timeout", None
        start = monotonic()
        cpu = thread_time() if job.profile else None
        job.started.set()
        point = list(focus) if focus is not None else None
        card = render_print(_crop(photo, crop, point), portrait, job.name, twin,
                            job.theme, job.kind, job.message, credits=credits, language=job.language,
                            **({"profile":job.profile} if job.profile else {}))
        if job.discarded.is_set() or monotonic() - job.queued >= _RESULT_LIMIT:
            return "print_timeout", None
        end = monotonic()
        if job.profile:
            try:
                job.profile.update(draw=start, end=end, cpu=thread_time()-cpu)
            except MemoryError:
                pass
        job.timing = dict(waitMs=round((start-job.queued)*1000, 3), renderMs=round((end-start)*1000, 3))
        return "", card
    except (ValueError, OSError, UnicodeError):
        return "details", None
    except Exception:
        # Do not retain exception frames containing images in the result.
        return "print_failed", None

DATA = gallery27.ROOT
SAMPLES = gallery27.SAMPLES
SAMPLE_NAMES = {"cat": "Milo", "dog": "Sunny", "cat_2": "Mochi", "dog_2": "Pip"}
LEDGER_ERRORS = (sqlite3.Error, OSError, ValueError)


def _url(data):
    return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")


@lru_cache(maxsize=4)
def _sample_preview(verified):
    # Only verified reference bytes can enter the shared preview cache.
    return _preview(read_upload(verified))


def samples():
    return {key: _sample_preview(gallery27.verified_bytes(f"queries/{key}.jpg")) for key in SAMPLES}


# Only the browser sees the full-size source. Enforce a smaller message budget here.
WIRE_BYTES = 15 * 1024 * 1024
WIRE_EDGE = 1920


def _upload(payload):
    limit = min(MAX_BYTES, WIRE_BYTES)
    if not isinstance(payload, str) or not payload or len(payload) > 4*((limit+2)//3):
        raise ValueError("Invalid photo size")
    data = base64.b64decode(payload, validate=True)
    if len(data) > limit:
        raise ValueError("Image exceeds the wire limit")
    # Check dimensions before allocating a pixel buffer, even for non-UI clients.
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as header:
            short, long = sorted(header.size)
            if short < 64 or long > WIRE_EDGE or long > 6*short:
                raise ValueError("Invalid image dimensions")
    except Image.DecompressionBombError as exc:
        raise ValueError("Image too large") from exc
    image = read_upload(data)
    if max(ImageStat.Stat(image.resize((48, 48))).stddev) < 2:
        raise ValueError("Empty image")
    return image


def _crop(photo, percent, focus=None):
    box = selection_box(photo.size, percent, focus)
    if box == (0, 0, *photo.size):
        return photo
    return photo.crop(box)


@dataclass
class Studio:
    """Only the active owner session owns this instance."""

    stage: str = "home"
    revision: int = 0
    language: str = "zh"
    species: str = ""
    source: str = ""
    sample_credit: dict = field(default_factory=dict, repr=False)
    # Keep photo bytes, nicknames and checkout details out of diagnostic repr().
    photo: Image.Image | None = field(default=None, repr=False)
    preview: str = field(default="", repr=False)
    crop: int = 0
    focus: tuple[int, int] | None = field(default=None, repr=False)
    print_language: str = "en"
    print_revision: int = -1
    method: str = "dinov2"
    choices: list = field(default_factory=list, repr=False)
    evidence: dict = field(default_factory=dict, repr=False)
    _baseline: search.ShortlistBaseline | None = field(default=None, repr=False, init=False)
    kind: str = "postcard"
    dedication: str = field(default="", repr=False)
    selected: int = 0
    name: str = field(default="", repr=False)
    theme: str = "forest"
    card: bytes = field(default=b"", repr=False)
    _delivery: object = field(default=None, repr=False, init=False)
    _recovered_crop: bool = field(default=False, repr=False, init=False)
    _print_job: _PrintJob | None = field(default=None, repr=False, init=False)
    _print_timing: dict = field(default_factory=dict, repr=False, init=False)
    order: str = field(default="", repr=False)
    amount: int = field(default=0, repr=False)
    status: str = "ready"
    error: str = ""
    activity: Round = field(default_factory=Round, repr=False)
    budget: Budget = field(default_factory=Budget, repr=False)
    retry_after: int = 0
    group: str = "local"
    study_done: bool = False
    journey: Journey = field(default_factory=Journey, repr=False)

    def _reached(self, step, **measurement):
        # Keep the historical funnel and the timed cohort independent.
        self.journey.reached(step, **measurement)
        self.activity.reached(step)

    def _cooldown(self):
        try:
            return support.cooldown_remaining(support.DB, self.budget.key)
        except LEDGER_ERRORS:
            return None

    def _survey_allowed(self):
        return bool(self.card and self.stage in ("card", "support")
                    and self.status != "pending" and not self.study_done)

    def _survey(self, event):
        if not self._survey_allowed() or event.get("consent") is not True:
            self.error = "survey_invalid"
            return
        try:
            self.journey.submit(event.get("answers"))
        except ValueError:
            self.error = "survey_invalid"
        except (sqlite3.Error, OSError):
            self.error = "survey_storage"

    def _cancel(self):
        if self.status == "pending":
            try:
                self.status = support.finish_order(support.DB, self.order, "cancelled", session=self.budget.key)
            except LEDGER_ERRORS:
                self.error = "cancel"
                return

    def _reset(self, *, end=True):
        if self._print_job is not None:
            # A running Pillow call cannot be interrupted. Prevent late publication.
            self._print_job.discarded.set()
            self._print_job = None
        if self._delivery:
            self._delivery.delete()
        self._recovered_crop = False
        self._cancel()
        done = self.study_done or (end and self.group != "local" and self.stage != "home")
        fresh = Studio(revision=self.revision, language=self.language, error=self.error,
                       budget=self.budget, group=self.group, study_done=done)
        # An init=False scalar default is a class attribute, absent from fresh.__dict__.
        self._baseline = None
        self.__dict__.update(fresh.__dict__)

    def _receive(self, event):
        replacing = self.stage == "edit"
        enabled = not self.study_done and event.get("participate") is True
        activity = self.activity if replacing else Round(enabled=enabled)
        journey = self.journey if replacing else Journey(enabled=enabled, group=self.group, version=25)
        self._reset(end=False)
        key = event.get("sample")
        try:
            if key in SAMPLES:
                credit = search.verified_credit(f"queries/{key}.jpg")
                image = read_upload(gallery27.verified_bytes(f"queries/{key}.jpg"))
                self.sample_credit = credit
                self.source, self.species = key, key.split("_")[0]
                self.name = SAMPLE_NAMES[key]
            else:
                image = _upload(event.get("photo"))
                self.source = "upload"
            self.photo, self.preview = image, _preview(image)
            self.stage = "edit"
            self.activity, self.journey = activity, journey
            self._reached("started")
        except search.GalleryUnavailable:
            self.error = "gallery"
        except (binascii.Error, OSError, ValueError, TypeError, OverflowError):
            if replacing and self.group != "local":
                self.study_done = True
            self.error = "upload"

    def selection(self):
        """Ranking, explanation and artwork must use precisely the same pixels."""
        focus = list(self.focus) if self.focus is not None else None
        return _crop(self.photo, self.crop, focus)

    def _match(self, event):
        if self.stage == "edit":
            species, crop = event.get("species"), event.get("crop")
            if species not in ("cat", "dog") or type(crop) is not int or not 0 <= crop <= 30:
                self.error = "species"
                return
            focus = event.get("focus")
            if not valid_focus(focus):
                self.error = "input"
                return
            self.species, self.crop = species, crop
            self.focus = tuple(focus) if focus is not None else None
        self.journey.begin_search()
        self.choices.clear()
        self._baseline = None
        self.evidence = {}
        self.card = b""
        self.method = "hsv" if event["type"] == "hsv" else "dinov2"
        if event["type"] == "retry" and self.method == "dinov2":
            search.retry()
        if self.method == "dinov2":
            if search.start_warmup() == "loading":
                self.stage = "waiting"
                return
        self.stage = "edit"
        try:
            engine = search.get_engine(self.method)
            self.journey.engine_ready()
            selected_photo = self.selection()
            result = engine.search(selected_photo, self.species,
                                   original_hash=pixel_hash(self.photo) if selected_photo is not self.photo else None)
            self.journey.ranked()
            matches = result["matches"][:3]
            for match in matches:
                pid = match["pet_id"]
                if (not pid.startswith(self.species) or pid not in NAMES
                        or match["file"] != f"{self.species}/{pid}.jpg"):
                    raise search.GalleryUnavailable("Unexpected gallery record")
            choices = []
            portraits = search.candidates(engine, matches)
            credits = search.verified_credits(["gallery/" + m["file"] for m in matches])
            for match, (image, url), credit in zip(matches, portraits, credits, strict=True):
                pid = match["pet_id"]
                choices.append(dict(name=NAMES[pid], image=image, url=url,
                                    credit=credit, file=match['file'],
                                    score=round(match["score"], 4)))
            engine.check_current()
            if not choices:
                self.error = "empty"
                return
            self.choices, self.stage = choices, "matches"
            self._baseline = result.get("_baseline")
            self._reached("matched", method=self.method, encode_seconds=result.get("encode_seconds"))
        except InferenceBusy:
            self.error = "busy"
        except search.ModelUnavailable:
            self.error = "model" if self.method == "dinov2" else "color"
        except (search.GalleryUnavailable, OSError):
            self.error = "gallery"
        except ValueError:
            self.error = "input"

    def _limited(self):
        reason, self.retry_after = self.budget.admit()
        if reason:
            self.activity.signal(reason)
            self.error = "limit"
        return bool(reason)

    def _explain(self):
        # Compute once for these exact server-selected candidates. Never accept client paths.
        if self.evidence or self._limited():
            return
        try:
            engine = search.get_engine(self.method)
            result = engine.explain(self.selection(), self.species,
                                    [row["file"] for row in self.choices], baseline=self._baseline)
            items = result["items"]
            if (result["method"] != self.method or len(items) != len(self.choices)
                    or any(abs(a["score"] - b["score"]) > .0002
                           for a, b in zip(items, self.choices, strict=True))):
                raise ValueError("Explanation no longer matches these results")
            self.evidence = result
            self._baseline = None
        except InferenceBusy:
            self.error = "busy"
        except (search.ModelUnavailable, search.GalleryUnavailable, ValueError, OSError):
            self.error = "explanation"

    def _compose(self, event):
        selected = event.get("index", self.selected)
        name, theme = event.get("name", self.name), event.get("theme", self.theme)
        kind = event.get("kind", self.kind)
        message = event.get("message", self.dedication)
        if (type(selected) is not int or not 0 <= selected < len(self.choices)
                or not isinstance(kind, str) or kind not in SIZES
                or not isinstance(message, str) or len(message) > MESSAGE_LIMIT
                or any(not c.isprintable() and c != "　" for c in message)
                or not isinstance(name, str) or len(name) > NAME_LIMIT
                or not isinstance(theme, str) or theme not in THEMES
                or any(not c.isalnum() and c not in " -.'’·" for c in name)
                or (name.strip() and not any(c.isalnum() for c in name))):
            self.error = "details"
            return
        if self._limited():
            return
        choice = self.choices[selected]
        try:
            credits = [gallery27.card_credit("Right", choice["credit"])]
            if self.source in SAMPLES:
                cropped = self._recovered_crop or bool(self.crop) or (self.focus is not None and self.photo.width != self.photo.height)
                credits.insert(0, gallery27.card_credit("Left", self.sample_credit, cropped))
        except (ValueError, OSError, UnicodeError):
            self.error = "details"
            return
        job = _PrintJob(selected, name.strip(), theme, kind, message, self.language, self.revision)
        if not _PRINT_SLOT.acquire(blocking=False):
            self.error = "busy"
            return
        try:
            if self._delivery and event.get("deferPrint") is True:
                job.store = self._delivery.store
                values = print_store58.snapshot(self,job)
                # Only the server operator can opt into detailed local diagnostics.
                if os.environ.get("PAWTWIN_PRINT_PROFILE") == "1":
                    try:
                        job.profile = dict(snap=monotonic())
                    except MemoryError:
                        pass
                job.ticket = job.store.save(self._delivery,job,values)
                if job.profile:
                    try:
                        job.profile["saved"] = monotonic()
                    except MemoryError:
                        pass
                self._submit(job,credits)
            else:
                self._submit(job,credits)
        except (OSError, sqlite3.Error, ValueError, RuntimeError, MemoryError):
            # A returned future owns both the slot and its durable ticket.
            if job.result is not None:
                self._print_job = job
                raise
            _PRINT_SLOT.release()
            if job.ticket:
                job.store.drop(job.ticket)
            self.error = "print_storage" if job.store else "busy"
            return
        if event.get("deferPrint") is not True:
            self._collect_print(wait=True)

    def _submit(self, job, credits):
        choice = self.choices[job.index]
        job.result = _RENDERER.submit(_render,job,self.photo,self.crop,self.focus,
                                      choice["image"],choice["name"],credits,_PRINT_SLOT)
        self._print_job = job

    def resume(self,job,cropped):
        job.store = self._delivery.store
        self._recovered_crop = cropped
        credits = [gallery27.card_credit("Right",self.choices[job.index]["credit"])]
        if self.source in SAMPLES:
            credits.insert(0,gallery27.card_credit("Left",self.sample_credit,cropped))
        # Only startup uses resume. Storage failures can leave more rows than
        # the six live slots. Wait outside SQLite and let the renderer drain.
        if not _PRINT_SLOT.acquire(timeout=_RESULT_LIMIT):
            raise RuntimeError("Print recovery did not make progress")
        try:
            job.queued = monotonic()
            self._submit(job,credits)
        except BaseException:
            if job.result is None:
                _PRINT_SLOT.release()
            raise

    def restore_ready(self,job,jpeg):
        job.store = self._delivery.store
        job.result = Future()
        job.result.set_result(("",jpeg))
        self._print_job = job

    def wait_print(self):
        job=self._print_job
        if job:
            # The worker never needs a session or room lock to complete.
            wait([job.result],timeout=max(0,min(1.2, _RESULT_LIMIT-monotonic()+job.queued)))

    def acknowledge(self,revision):
        if (not self._delivery or type(revision) is not int or revision<=0 or
                revision != self.print_revision or not self.card):
            raise ValueError("Check print revision")
        self._delivery.delete(revision)

    def _collect_print(self, *, wait=False):
        # Only the owner request thread may publish a result or touch the ledger.
        job = self._print_job
        if job is None:
            return
        left = _RESULT_LIMIT - (monotonic() - job.queued)
        if not wait and left > 0 and not job.result.done():
            return
        try:
            error, card = job.result.result(timeout=max(0, left))
        except TimeoutError:
            job.discarded.set()
            error, card = "print_timeout", None
        self._print_job = None
        if job.revision != self.revision or job.discarded.is_set() or error:
            if job.store:
                job.store.drop(job.ticket)
            self.error = error or "print_failed"
            return
        self.kind, self.dedication = job.kind, " ".join(job.message.split())
        self.name, self.theme, self.selected = job.name, job.theme, job.index
        self.card, self.stage = card, "card"
        self.print_language = job.language
        self.print_revision = job.revision
        self._print_timing = job.timing
        remaining = self._cooldown() if self.status == "ready" else None
        self._reached("card", cooldown=remaining)
        if remaining:
            self.journey.reached("cooldown_seen")

    def _checkout(self, event):
        action = event["type"]
        try:
            if action == "open" and self.status == "ready":
                amount = event.get("amount")
                if type(amount) is not int or amount not in (10, 20, 50):
                    self.error = "amount"
                    self.activity.signal("invalid_amount")
                    return
                order = uuid4().hex
                self.status = support.create_order(support.DB, order, amount, session=self.budget.key)
                self.amount, self.order = amount, order
                self._reached("order")
            elif action in ("confirmed", "cancelled", "failed") and self.status == "pending":
                self.status = support.finish_order(support.DB, self.order, action, session=self.budget.key)
                if self.status == "confirmed":
                    self._reached("confirmed")
                elif self.status == "failed":
                    self.activity.signal("repeated_failure")
            elif action == "again" and self.status in ("cancelled", "failed", "skipped", "expired"):
                self._reached("support")
                self.status, self.amount, self.order = "ready", 0, ""
            elif action == "skip" and self.status == "ready":
                self.status = "skipped"
                self._reached("skip")
            elif action == "card":
                self._cancel()
                self.stage = "card"
            else:
                self.activity.signal("invalid_transition")
        except support.Limited as exc:
            self.error = "cooldown" if exc.reason == "recent_confirmation" else "limit"
            self.retry_after = exc.retry_after
            self.activity.signal(exc.reason)
            if exc.reason == "recent_confirmation":
                self.journey.reached("blocked")
        except LEDGER_ERRORS:
            self.error = "ledger"

    def download_click(self, revision):
        if (type(revision) is int and revision == self.revision and self.card
                and self.stage in ("card", "support")):
            self._reached("download_click")

    def dispatch(self, event):
        # A late upload, double click or repeated checkout cannot mutate a later screen.
        if (not isinstance(event, dict) or type(event.get("revision")) is not int
                or not isinstance(event.get("type"), str)):
            return False
        action = event["type"]
        if self._print_job is not None and action != "reset":
            return False
        if event["revision"] != self.revision:
            if action != "poll":
                self.activity.signal("replay")
            return False
        if self._delivery and self.stage=="card" and action in ("choose","support","skip"):
            # Moving on explicitly supersedes any unacknowledged delivery.
            self._delivery.delete(self.print_revision)
        self.revision += 1
        self.error = ""
        self.retry_after = 0
        if event.get("lang") in ("zh", "en"):
            self.language = event["lang"]
        if action == "survey":
            self._survey(event)
        elif action == "reset":
            self._reset()
        elif action == "receive" and self.stage in ("home", "edit"):
            if self._limited():
                wait = self.retry_after
                self._reset()
                self.retry_after = wait
            else:
                self._receive(event)
        elif action == "edit" and self.stage in ("waiting", "matches"):
            self.stage, self.choices, self.card = "edit", [], b""
            self._baseline = None
            self.evidence = {}
        elif action == "explain" and self.stage == "matches":
            self._explain()
        elif ((action in ("search", "retry") and self.stage == "edit")
              or (action == "poll" and self.stage == "waiting")
              or (action == "hsv" and self.stage in ("edit", "waiting"))):
            if action == "poll" or not self._limited():
                self._match(event)
        elif action == "pick" and self.stage == "matches" and "index" in event:
            self._compose(event)
        elif self.stage == "card":
            if action == "style":
                self._compose({**event, "index": self.selected})
            elif action == "choose":
                self.stage, self.card = "matches", b""
            elif action in ("support", "skip"):
                self.stage = "support"
                if action == "skip":
                    self._checkout(event)
                else:
                    self._reached("support")
            else:
                self.activity.signal("invalid_transition")
        elif self.stage == "support":
            self._checkout(event)
        elif action != "poll":
            self.activity.signal("invalid_transition")
        return True

    def view(self, *, known_print=None):
        self._collect_print()
        if self._print_job is not None:
            # Polls are read-only with respect to revision and never return old JPEGs.
            job = self._print_job
            return dict(stage="printing", revision=self.revision, lang=self.language, error="",
                        printState="rendering" if job.started.is_set() else "queued")
        data = dict(stage=self.stage, revision=self.revision, lang=self.language, error=self.error,
                    species=self.species, crop=self.crop, model=search.status(), method=self.method,
                    source=self.source, limit=NAME_LIMIT, status=self.status, retry=self.retry_after,
                    participate=self.activity.enabled, study=self.group != "local",
                    study_done=self.study_done, explain_fund=self.group == "B",
                    metrics_error=self.activity.unavailable or self.journey.unavailable)
        data["credits"] = []
        if self.stage == "home":
            try:
                credits = search.verified_credits([f"queries/{key}.jpg" for key in SAMPLES])
                data["samples"] = samples()
                data["credits"] = credits
            except search.GalleryUnavailable:
                data["samples"] = {}
                data["error"] = "gallery"
            except (OSError, ValueError):
                data["samples"] = {}
        elif self.source in SAMPLES:
            data["credits"].append(self.sample_credit.copy())
        if self.stage in ("edit", "waiting", "matches"):
            data["photo"] = self.preview
            if self.photo is not None:
                data["frameSize"] = self.photo.size
                data["focus"] = self.focus
        if self.stage == "matches":
            data["evidence"] = self.evidence
            data["choices"] = [dict(id=Path(row["file"]).stem, name=row["name"],
                                    url=row["url"], score=row["score"]) for row in self.choices]
            data["credits"].extend(row["credit"] for row in self.choices)
        if self.stage in ("card", "support"):
            data["credits"].append(self.choices[self.selected]["credit"])
            # Within the same authenticated session an unchanged JPEG need not cross the wire twice.
            same = type(known_print) is int and known_print == self.print_revision and known_print > 0
            data.update(card=None if same else _url(self.card), printRevision=self.print_revision,
                        printTiming=self._print_timing.copy(),
                        name=self.name, theme=self.theme,
                        kind=self.kind, dimensions=SIZES[self.kind], message=self.dedication,
                        messageLimit=MESSAGE_LIMIT, printLanguage=self.print_language,
                        defaultMessage=DEFAULT_ZH if self.print_language == "zh" else DEFAULT_MESSAGE,
                        twin=self.choices[self.selected]["name"], pet=Path(self.choices[self.selected]["file"]).stem,
                        amount=self.amount, order=self.order[:10])
            data.update(funds={str(rm): support.breakdown(rm) for rm in (10, 20, 50)},
                        expiry_minutes=support.ORDER_TTL//60, cooldown=self._cooldown(),
                        survey_allowed=self._survey_allowed(), surveyed=self.journey.submitted)
            if data["survey_allowed"] and self.journey.submitted:
                data["feedback"] = self.journey.feedback.copy()
        return data
