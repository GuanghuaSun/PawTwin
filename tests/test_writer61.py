"""Exercise the writer with real, isolated SQLite transactions and no gallery."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from src import print_store58 as inbox, vault59


class BatchWrites(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(vault59.mounted(vault59.Vault(secrets.token_bytes(32))))
        self.store=inbox.PrintStore(self.root,clock=lambda:300.0)
        with self.store.access() as db:
            db.execute("CREATE TABLE probe (n INTEGER PRIMARY KEY)")

    def read(self):
        with closing(sqlite3.connect(self.store.path)) as db:
            return [x[0] for x in db.execute("SELECT n FROM probe ORDER BY n")]

    def send(self,n,profile,hook=None):
        def insert(db):
            db.execute("INSERT INTO probe VALUES (?)",(n,))
            if hook:
                hook(db)
            return n
        return self.store._write(insert,profile,"save",delay=4)

    def test_six_concurrent_writes_have_one_commit(self):
        traces=[{} for _ in range(6)]
        with patch.object(self.store,"_flush",wraps=self.store._flush) as flush, ThreadPoolExecutor(6) as pool:
            calls=[pool.submit(self.send,i,t) for i,t in enumerate(traces)]
            self.assertEqual([f.result(8) for f in calls],list(range(6)))
            self.assertEqual(flush.call_count,1)
        self.assertEqual(self.read(),list(range(6)))
        self.assertEqual({t["saveBatch"] for t in traces},{6})
        self.assertEqual(len({t["saveCommit"] for t in traces}),1)

    def test_no_success_before_commit(self):
        entered,release=Event(),Event()
        def pause(db):
            entered.set()
            release.wait(5)
        with patch.object(inbox,"BATCH",2), ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(self.send,i,{},pause) for i in range(2)]
            try:
                self.assertTrue(entered.wait(3))
                self.assertFalse(any(f.done() for f in futures))
                self.assertEqual(self.read(),[])
            finally:
                release.set()
            self.assertEqual([f.result(5) for f in futures],[0,1])
        self.assertEqual(self.read(),[0,1])

    def test_invalid_item_cannot_cancel_its_peers(self):
        def reject(db):
            raise ValueError("invalid")
        with patch.object(inbox,"BATCH",3), ThreadPoolExecutor(3) as pool:
            calls=[pool.submit(self.send,i,{},reject if i==1 else None) for i in range(3)]
            with self.assertRaises(ValueError):
                calls[1].result(6)
            self.assertEqual([calls[i].result(6) for i in (0,2)],[0,2])
        self.assertEqual(self.read(),[0,2])

    def test_database_failure_rolls_back_and_wakes_every_caller(self):
        def fail(db):
            raise sqlite3.OperationalError("synthetic I/O failure")
        with patch.object(inbox,"BATCH",3), ThreadPoolExecutor(3) as pool:
            calls=[pool.submit(self.send,i,{},fail if i==1 else None) for i in range(3)]
            for task in calls:
                with self.assertRaisesRegex(sqlite3.OperationalError,"Inbox write failed"):
                    task.result(8)
        self.assertEqual(self.read(),[])
        self.store._write(lambda db:db.execute("INSERT INTO probe VALUES(9)").rowcount)
        self.assertEqual(self.read(),[9])

    def test_no_stranded_waiters_under_contention(self):
        profiles=[{} for _ in range(40)]
        def send(i):
            return self.store._write(lambda db:db.execute("INSERT INTO probe VALUES(?)",(i,)).rowcount,
                                     profiles[i],"save",.002)
        with ThreadPoolExecutor(12) as pool:
            self.assertEqual(list(pool.map(send,range(40),timeout=20)),[1]*40)
        self.assertEqual(self.read(),list(range(40)))
        self.assertTrue(all(1<=x["saveBatch"]<=6 for x in profiles))
        self.assertFalse(self.store.flushing or self.store.pending)

    def test_completion_loses_race_to_cancellation_during_encryption(self):
        d=inbox.Delivery(self.store,"room","owner","session",600)
        j=SimpleNamespace(profile=None,revision=1,timing=dict(waitMs=1,renderMs=1))
        j.ticket=self.store.save(d,j,(b"synthetic",b"pixels"))
        self.assertTrue(self.store.start(j.ticket))
        seal=self.store.vault.seal
        entered,release=Event(),Event()
        def pause(*args):
            entered.set()
            release.wait(5)
            return seal(*args)
        with patch.object(self.store.vault,"seal",pause), ThreadPoolExecutor(2) as pool:
            f=pool.submit(self.store.complete,j,b"jpeg")
            try:
                self.assertTrue(entered.wait(3))
                pool.submit(d.delete,1).result(3)
            finally:
                release.set()
            self.assertFalse(f.result(4))
        with self.store.access() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone()[0],0)

    def test_full_sync_and_expiry_are_preserved(self):
        d=inbox.Delivery(self.store,"room","owner","session",301)
        j=SimpleNamespace(profile=None,revision=1,timing=dict(waitMs=1,renderMs=1))
        j.ticket=self.store.save(d,j,(b"synthetic",b"pixels"))
        self.assertTrue(self.store.start(j.ticket))
        self.store.clock=lambda:302
        self.assertFalse(self.store.complete(j,b"late"))
        self.store.sweep()
        with self.store.access() as db:
            for pragma,value in [("journal_mode","delete"),("synchronous",2),("foreign_keys",1),("secure_delete",1)]:
                self.assertEqual(db.execute("PRAGMA "+pragma).fetchone()[0],value)
            self.assertEqual(db.execute("SELECT count(*) FROM inputs").fetchone()[0],0)
