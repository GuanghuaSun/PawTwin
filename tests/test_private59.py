"""Application-level tests for the private station. Only disposable fixture keys and prose."""
from contextlib import closing
import os
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src import link36, rooms39, vault59


class PrivateStation(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root=self.base/"state"
        self.root.mkdir(mode=0o700)
        self.key=self.base/"secret"/"key"
        self.key.parent.mkdir(mode=0o700)
        self.raw=secrets.token_bytes(32)
        self.key.write_bytes(self.raw)
        self.key.chmod(0o600)
        self.enterContext(patch.dict(os.environ,PAWTWIN_KEY_FILE=str(self.key)))

    def test_missing_key_never_initializes_storage(self):
        del os.environ["PAWTWIN_KEY_FILE"]
        with self.assertRaises(vault59.Unavailable):
            vault59.load(self.root)
        self.assertFalse(list(self.root.iterdir()))
        with self.assertRaises(vault59.Unavailable):
            with rooms39.routing():
                self.fail("Missing key")
        with self.assertRaises(vault59.Unavailable):
            vault59.field(None,"dummy","draft")

    def test_external_permissions_and_length(self):
        for mode in (0o644,0o660,0o700):
            self.key.chmod(mode)
            with self.assertRaises(vault59.Unavailable):
                vault59.load(self.root)
        self.key.chmod(0o600)
        self.key.parent.chmod(0o755)
        with self.assertRaises(vault59.Unavailable):
            vault59.load(self.root)
        self.key.parent.chmod(0o700)
        for n in (0,16,31,33,64):
            self.key.write_bytes(secrets.token_bytes(n))
            with self.assertRaises(vault59.Unavailable):
                vault59.load(self.root)
        self.key.write_bytes(self.raw)
        self.key.chmod(0o400)
        vault59.load(self.root)

    def test_redirected_or_colocated_key(self):
        alias=self.key.with_name("alias")
        alias.symlink_to(self.key)
        with patch.dict(os.environ,PAWTWIN_KEY_FILE=str(alias)), self.assertRaises(vault59.Unavailable):
            vault59.load(self.root)
        alias.unlink()
        alias.hardlink_to(self.key)
        with self.assertRaises(vault59.Unavailable):
            vault59.load(self.root)
        alias.unlink()
        inside=self.root/"key"
        self.key.rename(inside)
        with patch.dict(os.environ,PAWTWIN_KEY_FILE=str(inside)), self.assertRaises(vault59.Unavailable):
            vault59.load(self.root)

    def test_reject_old_state_and_wrong_key_before_writes(self):
        old=self.root/"prints.sqlite3"
        old.write_bytes(b"pretend-legacy")
        with self.assertRaises(vault59.Unavailable):
            vault59.load(self.root)
        self.assertEqual(old.read_bytes(),b"pretend-legacy")
        self.assertEqual(list(self.root.iterdir()),[old])
        old.unlink()
        box=vault59.load(self.root)
        data=box.seal(b"fixture","purpose")
        old.write_bytes(data)
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        self.key.write_bytes(secrets.token_bytes(32))
        with self.assertRaises(vault59.Unavailable) as caught:
            vault59.load(self.root)
        self.assertNotIn(str(self.base),str(caught.exception))
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
        self.key.write_bytes(self.raw)
        self.assertEqual(vault59.load(self.root).open(data,"purpose"),b"fixture")
        (self.root/vault59.CHECK).unlink()
        with self.assertRaises(vault59.Unavailable):
            vault59.load(self.root)

    def test_application_rejects_partial_and_misrouted_fields(self):
        box=vault59.load(self.root)
        a=box.seal(b"hello","room",1,"nick")
        b=box.seal(b"hello","room",1,"nick")
        self.assertNotEqual(a,b)
        for ctx in (("room",2,"nick"),("room",1,"note"),("other",1,"nick")):
            with self.assertRaises(vault59.Unavailable):
                box.open(a,*ctx)
        for value in (b"",b"hello",a[:-1],a[:23]+b"truncated",None):
            with self.assertRaises(vault59.Unavailable):
                box.open(value,"room",1,"nick")

    def test_letter_and_audit_roundtrip(self):
        with vault59.mounted(vault59.load(self.root)), rooms39.routing():
            rooms=rooms39.Rooms(self.root)
            keys=rooms.create()
            path=next(iter(rooms.live.values())).path
            pet="cat04"
            nick="CedarPet"
            note="Small letters under the willow"
            for v,(op,body) in enumerate([("meet",dict(nick=nick,owner=True)),
                                         ("send",dict(topic="note",message=note))]):
                response=rooms.request("/pals",dict(op=op,data=body,pet=pet,version=v),keys["owner"])
            self.assertEqual(response["pals"][0]["nick"],nick)
            staff=rooms.request("/pals",{"op":"read"},keys["desk"])
            self.assertNotIn("letters",staff["pals"][0])
            with closing(sqlite3.connect(path)) as conn, conn:
                state=link36._Month("2026-12",{},draft={"ref":"INTERNAL-93"},
                                   approved={"values":{"service_ref":"MEDICAL-18"},"orders":{}})
                link36._prepare(conn,state.month)
                state.persist(conn)
                link36._record(conn,state,"approve",{"label":"APPROVED-17"})
                for sql in ("SELECT nick FROM pals","SELECT note FROM exchanges",
                            "SELECT draft,approved FROM review36","SELECT report FROM review_events36"):
                    rows=conn.execute(sql).fetchall()
                    self.assertTrue(rows)
                    self.assertTrue(all(v.startswith(b"PT59") for row in rows for v in row))
        raw=path.read_bytes()
        for marker in [self.raw,nick.encode(),note.encode(),b"INTERNAL-93",b"MEDICAL-18",b"APPROVED-17"]:
            self.assertNotIn(marker,raw)
        with vault59.mounted(vault59.load(self.root)),rooms39.routing():
            station=rooms39.Rooms(self.root)
            grants=station.request("/renew",{},keys["manage"])
            recovered=station.request("/pals",{"op":"read"},grants["owner"])["pals"][0]
            self.assertEqual(recovered["nick"],nick)
            self.assertIn(note,[t["message"] for t in recovered["letters"]])
            self.assertEqual(link36.history(path,state.month)[0]["report"],{"label":"APPROVED-17"})
            with closing(sqlite3.connect(path)) as conn:
                loaded=link36._read(conn,state.month)
                self.assertEqual(loaded.draft,state.draft)
                self.assertEqual(loaded.approved,state.approved)

    def test_room_binding_and_no_raw_ciphertext_fallback(self):
        with vault59.mounted(vault59.load(self.root)), closing(sqlite3.connect(self.root/"a")) as one, \
                closing(sqlite3.connect(self.root/"b")) as two:
            data=vault59.field(one,"Cedar","nick",1)
            with self.assertRaises(vault59.Unavailable):
                vault59.field(two,data,"nick",1,read=True)
            with self.assertRaises(vault59.Unavailable):
                vault59.field(one,"Cedar","nick",1,read=True)
