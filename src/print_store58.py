"""Short-lived print inbox for a single locked station. Never store role bearer tokens."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
from itertools import islice
import json
import os
from pathlib import Path
import sqlite3
import stat
from collections import deque
from threading import Condition, RLock
import time

from PIL import Image
from . import vault59

TTL = 600
MAX_ATTEMPTS = 3
LIMIT = 6
MAX_INPUT = 1920 * 1920 * 3
MAX_OUTPUT = 20 * 1024 * 1024


def check(ok):
    if not ok:
        raise ValueError("Invalid print record")


def schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS jobs (
      id INTEGER PRIMARY KEY AUTOINCREMENT, room TEXT NOT NULL, owner TEXT NOT NULL,
      session TEXT NOT NULL, revision INTEGER NOT NULL,
      state TEXT NOT NULL CHECK(state IN ('queued','running','ready')),
      attempts INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, expires REAL NOT NULL,
      jpeg BLOB, image_hash TEXT, wait_ms REAL, render_ms REAL, UNIQUE(room,session)
    );
    CREATE TABLE IF NOT EXISTS inputs (
      job INTEGER PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
      details TEXT NOT NULL, pixels BLOB NOT NULL, checksum TEXT NOT NULL
    );
    """)


def snapshot(studio, job):
    # Only the selected RGB area survives a restart. No EXIF, paths, personal letters or orders.
    image = studio.selection()
    check(image.mode=="RGB" and 0 < max(image.size) <= 1920)
    pixels = image.tobytes()
    details = dict(width=image.width, height=image.height, species=studio.species, method=studio.method,
                   source=studio.source, cropped=bool(studio._recovered_crop or studio.crop or
                   (studio.focus is not None and studio.photo.width != studio.photo.height)),
                   matches=[[c["file"], c["score"]] for c in studio.choices],
                   index=job.index, name=job.name, theme=job.theme, kind=job.kind, message=job.message,
                   language=job.language, revision=job.revision)
    text=json.dumps(details, ensure_ascii=False, allow_nan=False, separators=(",",":"))
    check(len(text)<8192 and len(pixels)<=MAX_INPUT)
    return text.encode(),pixels


def context(row):
    # Authenticate the routing identity, revision and original expiry with each field.
    return ("print",row["id"],row["room"],row["owner"],row["session"],
            row["revision"],row["created"],row["expires"])


def restore_studio(row, data, vault):
    from . import competition_flow as f
    h=sha256(data["details"])
    h.update(data["pixels"])
    check(h.hexdigest()==data["checksum"])
    d=json.loads(vault.open(data["details"],*context(row),"details"))
    pixels=vault.open(data["pixels"],*context(row),"pixels")
    w,hgt=d["width"],d["height"]
    check(0<w<=1920 and 0<hgt<=1920 and len(pixels)==w*hgt*3)
    check(d["revision"]==row["revision"] and d["language"] in ("zh","en") and
          d["species"] in ("dog","cat") and d["kind"] in f.SIZES and d["theme"] in f.THEMES and
          d["method"] in ("hsv","dinov2") and len(d["name"])<=f.NAME_LIMIT and
          len(d["message"])<=f.MESSAGE_LIMIT and 0<=d["index"]<len(d["matches"])<=3)
    img=Image.frombytes("RGB",(w,hgt),pixels)
    studio=f.Studio(stage="matches", study_done=True, revision=d["revision"], species=d["species"],
                    language=d["language"], method=d["method"], source=d["source"], photo=img,
                    preview=f.search.preview(img))
    if studio.source in f.SAMPLES:
        studio.sample_credit=f.search.verified_credit(f"queries/{studio.source}.jpg")
    else:
        check(studio.source=="upload")
    engine=f.search.get_engine("hsv")
    for name,score in d["matches"]:
        pid=Path(name).stem
        check(pid in f.NAMES and name==f"{studio.species}/{pid}.jpg")
        photo,url=engine.candidate(dict(file=name,pet_id=pid))
        studio.choices.append(dict(file=name,name=f.NAMES[pid],image=photo,url=url,score=score,
                                   credit=f.search.verified_credit("gallery/"+name)))
    job=f._PrintJob(*(d[key] for key in ("index","name","theme","kind","message","language","revision")))
    job.ticket=row["id"]
    job.identity=context(row)
    return studio,job,d["cropped"]


@dataclass(frozen=True,repr=False)
class Delivery:
    store: object
    room: str
    owner: str
    session: str
    deadline: int

    def delete(self, revision=None):
        query="DELETE FROM jobs WHERE room=? AND owner=? AND session=?"
        values=(self.room,self.owner,self.session)
        if revision is not None:
            query+=" AND revision=?"
            values+=(revision,)
        self.store._write(lambda db: db.execute(query,values).rowcount)


@dataclass(eq=False, repr=False)
class _Write:
    apply: object
    deadline: float
    profile: dict | None
    phase: str
    done: bool = False
    result: object = None
    rejected: bool = False
    failed: bool = False


BATCH = 6
JOIN_SECONDS = .004


def _take_batch(pending):
    # Build both containers before publishing either. Failed allocation leaves the FIFO intact.
    group = tuple(islice(pending, BATCH))
    return group, deque(islice(pending, len(group), None))


class PrintStore:
    """SQLite commits precede acknowledgement. One process owns dispatch via the station lock."""
    def __init__(self,state,clock=time.time):
        self.vault=vault59.current()
        self.clock=clock
        self.path=Path(state).absolute()/"prints.sqlite3"
        self.lock=RLock()
        self.changed=Condition()
        self.pending=deque()
        self.flushing=False
        fd=os.open(self.path,os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"rb") as stream:
            st=os.fstat(stream.fileno())
            check(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.getuid() and
                  not st.st_mode & 0o077 and self.path.resolve()==self.path)
            self.identity=(st.st_dev,st.st_ino)
        with self.access() as db:
            check(db.execute("PRAGMA journal_mode=DELETE").fetchone()[0]=="delete")
            schema(db)

    @contextmanager
    def access(self):
        # No network filesystem or concurrent engine. Keep SQLite transactions short.
        with self.lock:
            st=self.path.lstat()
            check((st.st_dev,st.st_ino)==self.identity and st.st_nlink==1 and not st.st_mode & 0o077)
            with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True,timeout=2)) as db:
                db.row_factory=sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA secure_delete=ON")
                db.execute("PRAGMA synchronous=FULL")
                db.execute("PRAGMA cache_size=-16384")
                db.execute("PRAGMA temp_store=MEMORY")
                with db:
                    yield db

    def _write(self, apply, profile=None, phase="", delay=0):
        # A waiting caller runs one FIFO batch. No background thread or uncommitted receipt.
        item = _Write(apply, time.monotonic()+delay, profile, phase)
        with self.changed:
            self.pending.append(item)
            group = None
            try:
                self.changed.notify_all()
                self.changed.wait_for(lambda: item.done or
                                      (not self.flushing and self.pending[0] is item))
                if not item.done:
                    self.changed.wait_for(lambda: len(self.pending)>=BATCH,
                                          max(0, item.deadline-time.monotonic()))
                    group, rest = _take_batch(self.pending)
            except BaseException as error:
                if item in self.pending:
                    # Withdraw only this caller and pass leadership to the next waiter.
                    self.pending.remove(item)
                    self.changed.notify_all()
                    raise
                if not isinstance(error, MemoryError):
                    raise
                # A peer already owns the entry. Do not resubmit a possibly committed write.
                while not item.done:
                    self.changed.wait()
            if group:
                self.pending = rest
                self.flushing = True
        if group:
            committed = False
            try:
                self._flush(group)
                committed = True
            except (sqlite3.Error, OSError):
                # Never share exception objects or tracebacks across sessions.
                pass
            finally:
                with self.changed:
                    for request in group:
                        request.done = True
                        request.failed = not committed
                    self.flushing = False
                    self.changed.notify_all()
        if item.failed:
            raise sqlite3.OperationalError("Inbox write failed")
        check(not item.rejected)
        return item.result

    def _flush(self, group):
        # Callbacks use only this connection and captured data. Never take a session lock.
        with self.access() as db:
            db.execute("BEGIN IMMEDIATE")
            locked = time.monotonic()
            for item in group:
                db.execute("SAVEPOINT entry")
                try:
                    item.result = item.apply(db)
                except ValueError:
                    # An invalid entry must not undo another room's valid work.
                    db.execute("ROLLBACK TO entry")
                    item.rejected = True
                db.execute("RELEASE entry")
            before = time.monotonic()
            db.commit()
            try:
                elapsed = time.monotonic()-before
            except MemoryError:
                return
        # The transaction is durable. Optional timings cannot reverse its result.
        for item in group:
            if item.profile is not None:
                try:
                    item.profile[item.phase+"Locked"] = locked
                    item.profile[item.phase+"Commit"] = elapsed
                    item.profile[item.phase+"Batch"] = len(group)
                except MemoryError:
                    continue

    def save(self,binding,job,values):
        def insert(db):
            now=self.clock()
            expires=min(now+TTL,binding.deadline)
            check(expires>now)
            db.execute("DELETE FROM jobs WHERE room=? AND session=?", (binding.room,binding.session))
            check(db.execute("SELECT count(*) FROM jobs").fetchone()[0]<16)
            task=db.execute("""INSERT INTO jobs(room,owner,session,revision,state,created,expires)
                    VALUES (?,?,?,?,'queued',?,?)""",
                    (binding.room,binding.owner,binding.session,job.revision,now,expires)).lastrowid
            identity=context(db.execute("SELECT * FROM jobs WHERE id=?",(task,)).fetchone())
            started = time.monotonic()
            details=self.vault.seal(values[0],*identity,"details")
            pixels=self.vault.seal(values[1],*identity,"pixels")
            if job.profile is not None:
                try:
                    job.profile["seal"] = time.monotonic()-started
                except MemoryError:
                    pass
            h=sha256(details)
            h.update(pixels)
            db.execute("INSERT INTO inputs VALUES(?,?,?,?)",(task,details,pixels,h.hexdigest()))
            return task,identity
        ticket,job.identity = self._write(insert,job.profile,"save",JOIN_SECONDS)
        return ticket

    def start(self,ticket):
        def claim(db):
            return db.execute("""UPDATE jobs SET state='running',attempts=attempts+1
                WHERE id=? AND state='queued' AND attempts<? AND expires>?""",
                (ticket,MAX_ATTEMPTS,self.clock())).rowcount==1
        return self._write(claim,delay=.001)

    def complete(self,job,jpeg):
        check(0<len(jpeg)<=MAX_OUTPUT and job.identity and job.ticket==job.identity[1])
        # Seal before entering the writer queue. Recheck the exact ticket at publication.
        sealed=self.vault.seal(jpeg,*job.identity,"jpeg")
        checksum=sha256(sealed).hexdigest()
        if job.profile is not None:
            try:
                job.profile["sealed"] = time.monotonic()
            except MemoryError:
                pass

        def publish(db):
            return db.execute("""UPDATE jobs SET state='ready',jpeg=?,image_hash=?,wait_ms=?,render_ms=?
                WHERE id=? AND room=? AND owner=? AND session=? AND revision=? AND created=? AND expires=?
                AND state='running' AND expires>?""",
                (sealed,checksum,job.timing["waitMs"],job.timing["renderMs"],
                 *job.identity[1:],self.clock())).rowcount==1
        return self._write(publish,job.profile,"finish",.001)

    def drop(self,ticket):
        with self.access() as db:
            db.execute("DELETE FROM jobs WHERE id=?",(ticket,))

    def forget(self,room):
        with self.access() as db:
            db.execute("DELETE FROM jobs WHERE room=?",(room,))

    def sweep(self):
        with self.access() as db:
            db.execute("DELETE FROM jobs WHERE expires<=? OR created>?",(self.clock(),self.clock()+5))

    def recover(self,rooms):
        from . import run36
        self.sweep()
        with self.access() as db:
            db.execute("DELETE FROM jobs WHERE attempts>=? AND state!='ready'",(MAX_ATTEMPTS,))
            db.execute("UPDATE jobs SET state='queued' WHERE state='running'")
            ids=[r[0] for r in db.execute("SELECT id FROM jobs ORDER BY id")]
        check(len(ids)<=16)
        for ticket in ids:
            with self.access() as db:
                row=db.execute("SELECT * FROM jobs WHERE id=?",(ticket,)).fetchone()
                data=db.execute("SELECT * FROM inputs WHERE job=?",(ticket,)).fetchone()
            room=rooms.live.get(row["room"])
            if not room or room.retired or rooms.remaining(room)<=0 or row["expires"]>room.expires:
                self.drop(ticket)
                continue
            try:
                check(data is not None and len(room.owners.live)<2 and
                      (not room.roles or room.roles.get(row["owner"])=="owner"))
                studio,job,cropped=restore_studio(row,data,self.vault)
                binding=Delivery(self,room.manager,row["owner"],row["session"],room.expires)
                studio._delivery=binding
                if row["state"]=="ready":
                    check(row["jpeg"] and len(row["jpeg"])<=MAX_OUTPUT+vault59.OVERHEAD and
                          sha256(row["jpeg"]).hexdigest()==row["image_hash"])
                    job.timing=dict(waitMs=row["wait_ms"],renderMs=row["render_ms"])
                    studio._recovered_crop=cropped
                    studio.restore_ready(job,self.vault.open(row["jpeg"],*context(row),"jpeg"))
                else:
                    studio.resume(job,cropped)
                room.roles[row["owner"]]="owner"
                room.owners.live[row["session"]]=run36.Session(studio)
            except (ValueError,KeyError,IndexError,TypeError,OverflowError):
                # Reject damaged payloads individually. Storage errors must block startup.
                self.drop(ticket)
