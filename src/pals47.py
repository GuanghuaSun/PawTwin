"""Restricted case work and bilingual correspondence inside one expiring judge room."""
from contextlib import closing
from io import BytesIO
import sqlite3
from threading import Lock
import unicodedata

from PIL import Image

from . import fund47, gallery27, mail47, vault59
from .competition_card import NAME_LIMIT
from .retrieval import read_upload

# Authorization, expiry and on-disk isolation belong to Rooms. No secondary tokens.
SPACE = "case48"
DAY = 86400
CHAPTERS = 12
LAST_MAIL_DAY = CHAPTERS * 30
CLOSE = {"adopted", "closed"}
DRAFT = {"food", "care"} | CLOSE
OPS = {"owner": {"meet", "resume", "send", "open", "schedule", "advance", "pledge"},
       "desk": {"verify", "void"} | DRAFT,
       "audit": {"publish", "reject"}}
TOPIC_OPS = {"send", "open", "schedule", "advance"}
TOPICS = {"sun", "seat", "dream", "note"}
GREETINGS = {"sun": "要不要分一小块阳光？", "seat": "给你留了个座位。", "dream": "今晚想做什么梦？"}

# Fictional names are consistent across AI results, prints, letters and accounts.
_BY_SPECIES = {
    "cat": (
        "Bean Poppy Kit Maple Olive Luna Basil Yuki Pearl Fig "
        "Biscuit Blue Miso Suki Pepper Ivy Hazel Opal Pip Cherry "
        "Oreo Nori Mochi Mango Honey Misty Lily Ginger Plum Mint"
    ).split(),
    "dog": (
        "Scout Bear Dottie Ruby Cooper Finn Dash Coco Bowie Teddy "
        "Banjo River Ziggy Dusty Lucky Peppercorn Daisy Gus Echo Sandy "
        "Rex Cleo Nova Tucker Barney Sunnyboy Waffle Clover Archie Toffee"
    ).split(),
}
NAMES = {f"{species}{idx:02}": name for species, entries in _BY_SPECIES.items()
         for idx, name in enumerate(entries, 1)}
_thumbnails = {}
_decode = Lock()


def catalog():
    rows = gallery27.catalog()
    out = {}
    for pet, name in NAMES.items():
        c = gallery27.credit(f"gallery/{pet[:3]}/{pet}.jpg", rows=rows)
        out[pet] = dict(id=pet, species=pet[:3], name=name, credit=f'{c["title"]} · {c["attribution"]}',
                        url=c["url"], license=c["license"], license_url=c["license_url"])
    return out


def photo(pet):
    check(pet in NAMES)
    # Recheck the pinned source on access, retaining at most 60 EXIF-free previews.
    with _decode:
        source = gallery27.verified_bytes(f"gallery/{pet[:3]}/{pet}.jpg")
        if pet not in _thumbnails:
            with read_upload(source) as im, BytesIO() as output:
                im.thumbnail((640, 640), Image.Resampling.LANCZOS)
                im.save(output, "JPEG", quality=88)
                _thumbnails[pet] = output.getvalue()
        return _thumbnails[pet]


def check(ok):
    if not ok:
        raise ValueError("Check the request")


def clean(text, limit):
    check(isinstance(text, str) and 0 < len(text.strip()) <= limit)
    check(not any(unicodedata.category(c).startswith("C") for c in text))
    return text.strip()


def day_for(pal, now):
    return max(0, (now - pal["started"]) // DAY) + pal["offset"]


def next_issue(db, room, pet):
    # A new room may begin in the middle of the public story.
    last, = db.execute("""SELECT max(cycle) FROM exchanges
                         WHERE room=? AND pet=? AND topic='month'""", (room, pet)).fetchone()
    return 1 if last is None else last + 2


def can_schedule(day, status, issue):
    return day + 30 <= LAST_MAIL_DAY and status not in CLOSE and issue <= CHAPTERS


def add_letter(db, room, pet, day, topic, note="", seen=False, parent=None, chapter=None):
    if topic == "month":
        check(type(chapter) is int and 1 <= chapter <= CHAPTERS)
        n = chapter - 1
    else:
        n = db.execute("SELECT count(*) FROM exchanges WHERE room=? AND pet=? AND topic=?",
                       (room, pet, topic)).fetchone()[0]
    db.execute("INSERT INTO exchanges(room,pet,day,topic,cycle,note,seen,parent) VALUES (?,?,?,?,?,?,?,?)",
               (room, pet, day, topic, n, vault59.field(db,note,"note",room,pet,day,topic,n,parent), int(seen), parent))


def schedule(db, room, now):
    """Materialize each due issue once. The clock is per friendship."""
    pals = db.execute("SELECT * FROM pals WHERE room=? AND due IS NOT NULL", (room,)).fetchall()
    for pal in pals:
        today = day_for(pal, now)
        due = pal["due"]
        issue = next_issue(db, room, pal["pet"])
        while due <= min(today, LAST_MAIL_DAY) and issue <= CHAPTERS:
            add_letter(db, room, pal["pet"], due, "month", chapter=issue)
            issue += 1
            due += 30
        if due > LAST_MAIL_DAY or issue > CHAPTERS:
            due = None
        if due != pal["due"]:
            db.execute("UPDATE pals SET due=? WHERE room=? AND pet=?", (due, room, pal["pet"]))


def lookup(db, room, pet):
    return db.execute("SELECT * FROM pals WHERE room=? AND pet=?", (room, pet)).fetchone()


def snapshot(db, room, now, staff=False):
    ver = db.execute("SELECT version FROM spaces WHERE room=?", (room,)).fetchone()[0]
    pals = []
    for p in db.execute("SELECT * FROM pals WHERE room=? ORDER BY rowid DESC", (room,)):
        pet = p["pet"]
        day = day_for(p, now)
        item = dict(id=pet, day=day, fund=fund47.view(db, room, pet, day))
        draft = db.execute("SELECT kind,amount FROM case48_drafts WHERE pet=?", (pet,)).fetchone()
        if draft and draft["kind"] in CLOSE:
            item["fund"]["options"] = []
        if staff:
            item["draft"] = dict(draft) if draft else None
        else:
            letters = []
            issue = next_issue(db, room, pet)
            bookmark = issue if issue <= CHAPTERS else None
            for rec in db.execute("SELECT * FROM exchanges WHERE room=? AND pet=? ORDER BY seq DESC",
                                  (room, pet)):
                topic = rec["topic"]
                args = p["species"], bool(p["owner"]), topic, rec["cycle"]
                lines, lines_en = mail47.reply(*args), mail47.reply_en(*args)
                letters.append(dict(id=rec["seq"], day=rec["day"], topic=topic, lines=lines, parent=rec["parent"],
                                    lines_en=lines_en, seen=bool(rec["seen"]),
                                    message=GREETINGS.get(topic, vault59.field(db,rec["note"],"note",room,pet,
                                        rec["day"],topic,rec["cycle"],rec["parent"],read=True))))
                if topic == "month":
                    letters[-1]["chapter"] = rec["cycle"] + 1
                    # Newest first, so the final unread chapter is the earliest.
                    if not rec["seen"]:
                        bookmark = rec["cycle"] + 1
            days = db.execute("SELECT * FROM pal_days WHERE room=? AND pet=?", (room, pet)).fetchall()
            item.update(owner=bool(p["owner"]), nick=vault59.field(db,p["nick"],"nick",room,pet,read=True),
                        due=p["due"], offset=p["offset"],
                        next_chapter=bookmark, can_schedule=can_schedule(day, item["fund"]["status"], issue),
                        letters=letters, active_days=len(days), pledge_days=sum(d["pledged"] for d in days))
        pals.append(item)
    return dict(version=ver, pals=pals)


def install(db):
    # Keep table creation atomic with the first action on existing room files.
    fund47.install(db)
    db.execute("CREATE TABLE IF NOT EXISTS spaces(room TEXT PRIMARY KEY, version INTEGER NOT NULL)")
    db.execute("INSERT OR IGNORE INTO spaces VALUES (?,0)", (SPACE,))
    db.execute("""CREATE TABLE IF NOT EXISTS pals(
        room TEXT, pet TEXT, species TEXT, nick TEXT, owner INTEGER, started INTEGER,
        offset INTEGER DEFAULT 0, due INTEGER, PRIMARY KEY(room,pet))""")
    db.execute("""CREATE TABLE IF NOT EXISTS exchanges(
        seq INTEGER PRIMARY KEY, room TEXT, pet TEXT, day INTEGER, topic TEXT,
        cycle INTEGER, note TEXT, seen INTEGER, parent INTEGER,
        UNIQUE(room,pet,topic,cycle))""")
    db.execute("""CREATE TABLE IF NOT EXISTS pal_days(
        room TEXT, pet TEXT, stamp INTEGER, pledged INTEGER, PRIMARY KEY(room,pet,stamp))""")
    db.execute("""CREATE TABLE IF NOT EXISTS case48_drafts(
        pet TEXT PRIMARY KEY, kind TEXT NOT NULL, amount INTEGER NOT NULL)""")


def request(path, role, body, now):
    """Call only from an authenticated, locked room, never via a client-supplied path."""
    op = body.get("op")
    if role not in OPS or not isinstance(op, str) or op not in OPS[role] | {"read", "catalog"}:
        raise PermissionError
    if op in ("read", "catalog"):
        check(set(body) == {"op"})
        if op == "catalog":
            return dict(catalog=catalog())
    else:
        check(set(body) == {"op", "pet", "data", "version"} and type(body["data"]) is dict
              and type(body["version"]) is int and isinstance(body["pet"], str) and body["pet"] in NAMES)
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        install(db)
        schedule(db, SPACE, now)
        if op != "read":
            # One room revision covers orders, approvals and conversation threads.
            changed = db.execute("UPDATE spaces SET version=version+1 WHERE room=? AND version=?",
                                 (SPACE, body["version"]))
            check(changed.rowcount == 1)
            change(db, SPACE, body["pet"], now, op, body["data"])
        return snapshot(db, SPACE, now, staff=role != "owner")


def change(db, room, pet, now, op, data):
    pal = lookup(db, room, pet)
    args = (room, pet)
    if op in ("meet", "resume"):
        fields = {"owner", "nick", "chapter"} if op == "resume" else {"owner", "nick"}
        check(not pal and set(data) == fields and type(data["owner"]) is bool)
        check(db.execute("SELECT count(*) FROM pals WHERE room=?", (room,)).fetchone()[0] < 12)
        db.execute("INSERT INTO pals(room,pet,species,nick,owner,started) VALUES (?,?,?,?,?,?)",
                   (room, pet, pet[:3], vault59.field(db,clean(data["nick"], NAME_LIMIT),"nick",room,pet),
                    data["owner"], now))
        if op == "resume":
            # A chapter selects a prewritten story only. Never look up any prior room.
            add_letter(db, room, pet, 0, "month", seen=True, chapter=data["chapter"])
        pal = lookup(db, room, pet)
    else:
        check(pal is not None)
        day = day_for(pal, now)
        if op in TOPIC_OPS:
            correspondence(db, room, pal, now, op, data)
        else:
            finance(db, room, pet, day, op, data)
    if op in ("meet", "resume", "send", "open", "pledge"):
        real_day = max(0, now - pal["started"]) // DAY
        db.execute("""INSERT INTO pal_days VALUES (?,?,?,?)
            ON CONFLICT(room,pet,stamp) DO UPDATE SET pledged=max(pledged,excluded.pledged)""",
                   (*args, real_day, int(op == "pledge")))


def finance(db, room, pet, day, op, data):
    draft = db.execute("SELECT kind,amount FROM case48_drafts WHERE pet=?", (pet,)).fetchone()
    if op in DRAFT:
        fund = fund47.view(db, room, pet, day)
        check(not draft and fund["status"] in {"open", "expired"})
        if op in CLOSE:
            check(not data and not fund["held"] and not fund["available"])
            amount = 0
        else:
            amount = data.get("amount")
            check(set(data) == {"amount"} and type(amount) is int and 0 < amount <= fund["available"])
        db.execute("INSERT INTO case48_drafts VALUES (?,?,?)", (pet, op, amount))
    elif op in {"publish", "reject"}:
        check(draft and not data)
        if op == "publish":
            # Only a saved draft may become an expense. Recheck balances at approval.
            kind = draft["kind"]
            payload = {} if kind in CLOSE else dict(amount=draft["amount"])
            fund47.action(db, room, pet, day, kind, payload)
            if kind in CLOSE:
                db.execute("UPDATE pals SET due=NULL WHERE room=? AND pet=?", (room, pet))
        db.execute("DELETE FROM case48_drafts WHERE pet=?", (pet,))
    else:
        check(not (op == "pledge" and draft and draft["kind"] in CLOSE))
        fund47.action(db, room, pet, day, op, data)


def correspondence(db, room, pal, now, op, data):
    pet, day = pal["pet"], day_for(pal, now)
    args = (room, pet)
    if op == "send":
        check(set(data) in ({"topic", "message"}, {"topic", "message", "parent"})
              and data["topic"] in TOPICS)
        parent = data.get("parent")
        if parent is not None:
            check(type(parent) is int and db.execute(
                "SELECT 1 FROM exchanges WHERE room=? AND pet=? AND seq=? AND seen=1",
                (*args, parent)).fetchone())
        topic = data["topic"]
        check(topic == "note" or data["message"] == "")
        note = clean(data["message"], 80) if topic == "note" else ""
        count = db.execute("SELECT count(*) FROM exchanges WHERE room=? AND pet=? AND topic!='month'",
                           args).fetchone()[0]
        check(count < 100)
        add_letter(db, room, pet, day, topic, note, seen=True, parent=parent)
    elif op == "open":
        check(set(data) == {"id"} and type(data["id"]) is int)
        cur = db.execute("UPDATE exchanges SET seen=1 WHERE room=? AND pet=? AND seq=? AND seen=0",
                         (*args, data["id"]))
        check(cur.rowcount == 1)
    elif op == "schedule":
        check(set(data) == {"enabled"} and type(data["enabled"]) is bool)
        check(data["enabled"] == (pal["due"] is None))
        if data["enabled"]:
            status = fund47.view(db, room, pet, day)["status"]
            check(can_schedule(day, status, next_issue(db, room, pet)))
        db.execute("UPDATE pals SET due=? WHERE room=? AND pet=?",
                   (day+30 if data["enabled"] else None, *args))
    elif op == "advance":
        check(not data and day + 30 <= LAST_MAIL_DAY)
        check(fund47.view(db, room, pet, day)["status"] not in CLOSE)
        db.execute("UPDATE pals SET offset=offset+30 WHERE room=? AND pet=?", args)
        schedule(db, room, now)
