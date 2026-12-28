"""RC8 keeps private letters and restricted case work in short-lived judge rooms."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src import competition_flow, gallery27, pals47, rooms39, run39, serve55


class CaseTests(TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.now = 1800000000
        self.enterContext(rooms39.routing(test_only=True))
        self.rooms = self.start()
        self.keys = self.rooms.create()

    def start(self):
        return rooms39.Rooms(self.state, ttl=30, clock=lambda: self.now)

    def query(self, role="owner", **payload):
        return self.rooms.request("/pals", payload or {"op": "read"}, self.keys[role])

    def mutate(self, op, role="owner", pet="cat04", **data):
        return self.query(role, op=op, pet=pet, data=data, version=self.query(role)["version"])

    def meet(self, pet="cat04", owner=False):
        return self.mutate("meet", pet=pet, owner=owner, nick="A"*16)

    def test_match_choice_and_artwork_id_are_the_same(self):
        self.assertEqual(len(set(pals47.NAMES.values())), 60)
        self.assertEqual(pals47.NAMES["cat04"], "Maple")
        self.assertEqual(pals47.NAMES["dog30"], "Toffee")
        credit = dict(title="Animal", attribution="Artist", url="https://example.org",
                      license="CC0", license_url="https://creativecommons.org", page_id=45)
        with patch.object(gallery27, "catalog", return_value={f"gallery/{k[:3]}/{k}.jpg": credit
                                                               for k in pals47.NAMES}):
            catalog = self.query(op="catalog")["catalog"]
            self.assertEqual(self.query("desk", op="catalog")["catalog"], catalog)
            self.assertEqual(self.query("audit", op="catalog")["catalog"], catalog)
        for key, row in catalog.items():
            self.assertEqual(row["id"], key)
            self.assertEqual(row["credit"], "Animal · Artist")
            self.assertEqual(row["name"], pals47.NAMES[key])
        pick = dict(name="Maple", url="img", credit={}, file="cat/cat04.jpg", score=.75)
        studio = competition_flow.Studio(stage="matches", choices=[pick], species="cat")
        self.assertEqual(studio.view()["choices"][0]["id"], "cat04")
        self.assertNotIn("file", studio.view()["choices"][0])
        studio.stage = "card"
        with patch.object(competition_flow.Studio, "_cooldown", return_value=0):
            view = studio.view()
        self.assertEqual(catalog[view["pet"]]["name"], view["twin"])

    def test_no_cross_role_writes_or_private_correspondence_in_office(self):
        self.meet()
        self.mutate("send", topic="note", message="Private note")
        for role in ("desk", "audit"):
            staff = self.query(role)
            self.assertEqual(set(staff["pals"][0]), {"id", "fund", "day", "draft"})
            self.assertNotIn("Private note", json.dumps(staff))
            self.assertNotIn("A"*16, json.dumps(staff))
        for role in ("owner", "desk", "audit"):
            for operation in set.union(*pals47.OPS.values()) - pals47.OPS[role]:
                with self.subTest(role=role, op=operation), self.assertRaises(PermissionError):
                    self.mutate(operation, role)
        with self.assertRaises(PermissionError):
            self.query("manage")
        with self.assertRaises(PermissionError):
            self.rooms.request("/pals", {"op": "read"}, self.keys["owner"], "wrong-session")
        with self.assertRaises(ValueError):
            self.query(op="read", role_override="desk")
        with self.assertRaises(ValueError):
            self.mutate("meet", pet="dog29", nick="A"*17, owner=False)

    def test_bilingual_letters_parent_check_and_no_activity_for_fast_forward(self):
        for key, owner in (("cat04", False), ("dog30", True)):
            self.meet(key, owner)
            self.mutate("send", pet=key, topic="seat", message="")
            item = self.query()["pals"][0]
            letter, = item["letters"]
            self.assertEqual(letter["lines_en"], pals47.mail47.reply_en(key[:3], owner, "seat", 0))
            self.assertEqual(letter["lines"], pals47.mail47.reply(key[:3], owner, "seat", 0))
            self.assertNotEqual(letter["lines"], letter["lines_en"])
        self.mutate("schedule", enabled=True)
        self.mutate("advance")
        pal = self.query()["pals"][-1]
        self.assertEqual((pal["due"], pal["day"], pal["active_days"], pal["pledge_days"]), (60, 30, 1, 0))
        scheduled = pal["letters"][0]
        self.assertFalse(scheduled["seen"])
        parent = scheduled["id"]
        with self.assertRaises(ValueError):
            self.mutate("send", topic="sun", message="", parent=parent)
        self.mutate("open", id=parent)
        with self.assertRaises(ValueError):
            self.mutate("send", pet="dog30", topic="sun", message="", parent=parent)
        self.mutate("send", topic="dream", message="", parent=parent)
        self.mutate("schedule", enabled=False)
        self.mutate("advance")
        pal = self.query()["pals"][-1]
        self.assertEqual(len(pal["letters"]), 3)
        self.assertEqual(pal["letters"][0]["parent"], parent)
        self.assertIsNone(pal["due"])

    def test_verification_rejects_legacy_or_inexact_net_without_consuming_revision(self):
        self.meet()
        owner = self.mutate("pledge", gross=2000)
        before = self.query("desk")
        ref = before["pals"][0]["fund"]["orders"][0]["id"]
        request = dict(op="verify", pet="cat04", version=before["version"])
        # Include the id-only protocol, a matching float, a gross entry and one-sen errors.
        invalid = [{}, {"id": ref}, {"net": 1840}, {"id": ref, "amount": 1840},
                   {"id": ref, "net": 1840, "extra": 0}, {"id": [], "net": 1840},
                   {"id": "", "net": 1840}]
        invalid.extend({"id": ref, "net": n} for n in
                       (None, True, False, 1840.0, "1840", "18.40", [], {}, -1, 0, 1740, 1839, 1841, 2000))
        for data in invalid:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    self.query("desk", **request, data=data)
                self.assertEqual(self.query("desk"), before)
                self.assertEqual(self.query(), owner)
        with self.assertRaises(ValueError):
            self.mutate("void", "desk", id=ref, net=1840)
        self.assertEqual(self.query("desk"), before)
        data = {"id": ref, "net": 1840}
        for role in ("owner", "audit"):
            with self.assertRaises(PermissionError):
                self.query(role, **request, data=data)
        verified = self.query("desk", **request, data=data)
        self.assertEqual(verified["version"], before["version"] + 1)
        fund = verified["pals"][0]["fund"]
        self.assertEqual((fund["held"], fund["net"], fund["available"]), (0, 1840, 1840))
        for op in ("verify", "void"):
            with self.assertRaises(ValueError):
                self.mutate(op, "desk", **(data if op == "verify" else {"id": ref}))
            self.assertEqual(self.query("desk"), verified)

    def test_verification_matches_one_order_not_another_open_order_or_the_total(self):
        self.meet()
        self.mutate("pledge", gross=500)
        self.mutate("pledge", gross=1000)
        before = self.query("desk")
        refs = {o["gross"]: o["id"] for o in before["pals"][0]["fund"]["orders"]}
        for net in (870, 1255):
            with self.assertRaises(ValueError):
                self.mutate("verify", "desk", id=refs[500], net=net)
            self.assertEqual(self.query("desk"), before)
        fund = self.mutate("verify", "desk", id=refs[500], net=385)["pals"][0]["fund"]
        self.assertEqual((fund["held"], fund["available"]), (870, 385))
        fund = self.mutate("verify", "desk", id=refs[1000], net=870)["pals"][0]["fund"]
        self.assertEqual((fund["held"], fund["available"]), (0, 1255))

    def test_verification_requires_current_pet_room_revision_and_role_link(self):
        self.meet()
        first = self.mutate("pledge", gross=1000)
        ref = first["pals"][0]["fund"]["orders"][0]["id"]
        self.meet("dog30")
        self.mutate("pledge", pet="dog30", gross=1000)
        before = self.query("desk")
        data = dict(id=ref, net=870)
        with self.assertRaises(ValueError):
            self.mutate("verify", "desk", pet="dog30", **data)
        with self.assertRaises(ValueError):
            self.query("desk", op="verify", pet="cat04", version=first["version"], data=data)
        self.assertEqual(self.query("desk"), before)

        other = self.rooms.create()
        read = {"op": "read"}
        for op, args in (("meet", dict(owner=False, nick="A")), ("pledge", dict(gross=1000))):
            version = self.rooms.request("/pals", read, other["owner"])["version"]
            self.rooms.request("/pals", dict(op=op, pet="cat04", version=version, data=args), other["owner"])
        there = self.rooms.request("/pals", read, other["desk"])
        request = dict(op="verify", pet="cat04", version=there["version"], data=data)
        with self.assertRaises(ValueError):
            self.rooms.request("/pals", request, other["desk"])
        self.assertEqual(self.rooms.request("/pals", read, other["desk"]), there)
        old = self.keys["desk"]
        self.keys = self.rooms.request("/renew", {}, self.keys["manage"])
        request["version"] = before["version"]
        with self.assertRaises(PermissionError):
            self.rooms.request("/pals", request, old)
        self.assertEqual(self.query("desk"), before)
        self.now += 30
        with self.assertRaises(PermissionError):
            self.query("desk", **request)

    def test_ceiling_order_has_its_own_net_and_can_be_settled_after_gifts_close(self):
        self.meet()
        for _ in range(2):
            order = self.mutate("pledge", gross=2000)["pals"][0]["fund"]["orders"][0]
            fund = self.mutate("verify", "desk", id=order["id"], net=1840)["pals"][0]["fund"]
        self.assertEqual((fund["net"], fund["remaining"]), (3680, 1320))
        self.assertEqual(fund["options"][-1], dict(gross=1464, fee=144, net=1320))
        order = self.mutate("pledge", gross=1464)["pals"][0]["fund"]["orders"][0]
        ref = order["id"]
        before = self.query("desk")
        fund = before["pals"][0]["fund"]
        self.assertEqual((fund["held"], fund["remaining"], fund["options"]), (1320, 0, []))
        for net in (1840, 1464, 1319, 1321):
            with self.assertRaises(ValueError):
                self.mutate("verify", "desk", id=ref, net=net)
            self.assertEqual(self.query("desk"), before)
        restored = self.mutate("void", "desk", id=ref)["pals"][0]["fund"]
        self.assertEqual((restored["remaining"], restored["held"]), (1320, 0))
        new = self.mutate("pledge", gross=1464)["pals"][0]["fund"]["orders"][0]
        for _ in range(3):
            self.mutate("advance")
        before = self.query("desk")
        self.assertEqual(before["pals"][0]["fund"]["status"], "expired")
        with self.assertRaises(ValueError):
            self.mutate("verify", "desk", id=ref, net=1320)
        self.assertEqual(self.query("desk"), before)
        fund = self.mutate("verify", "desk", id=new["id"], net=1320)["pals"][0]["fund"]
        self.assertEqual((fund["held"], fund["net"], fund["available"], fund["remaining"]), (0, 5000, 5000, 0))

    def test_pending_verification_draft_reject_and_publish(self):
        self.meet()
        self.mutate("schedule", enabled=True)
        self.mutate("pledge", gross=2000)
        fund = self.query("desk")["pals"][0]["fund"]
        ref = fund["orders"][0]["id"]
        self.assertEqual((fund["held"], fund["net"], fund["available"]), (1840, 0, 0))
        with self.assertRaises(ValueError):
            self.mutate("food", "desk", amount=100)
        self.mutate("verify", "desk", id=ref, net=1840)
        self.mutate("food", "desk", amount=1000)
        audit = self.query("audit")["pals"][0]
        self.assertEqual(audit["draft"], {"kind": "food", "amount": 1000})
        self.assertNotIn("draft", self.query()["pals"][0])
        self.assertEqual(audit["fund"]["updates"], [])
        with self.assertRaises(ValueError):
            self.mutate("publish", "audit", amount=1840)
        with self.assertRaises(ValueError):
            self.mutate("care", "desk", amount=1840)
        self.mutate("reject", "audit")
        self.assertIsNone(self.query("desk")["pals"][0]["draft"])
        self.assertEqual(self.query()["pals"][0]["fund"]["available"], 1840)
        for kind, amount in (("food", 1000), ("care", 840)):
            self.mutate(kind, "desk", amount=amount)
            self.mutate("publish", "audit")
        fund = self.query()["pals"][0]["fund"]
        self.assertEqual((fund["available"], fund["spent"], fund["remaining"]), (0, 1840, 3160))
        self.assertEqual([v["kind"] for v in fund["updates"]], ["care", "food"])
        self.assertEqual(self.rooms.request("/desk", {}, self.keys["desk"])["gross"], 0)
        self.mutate("adopted", "desk")
        self.assertEqual(self.query()["pals"][0]["fund"]["options"], [])
        with self.assertRaises(ValueError):
            self.mutate("pledge", gross=500)
        self.mutate("reject", "audit")
        self.assertTrue(self.query()["pals"][0]["fund"]["options"])
        self.mutate("adopted", "desk")
        self.mutate("publish", "audit")
        pal = self.query()["pals"][0]
        self.assertIsNone(pal["due"])
        self.assertEqual(pal["fund"]["status"], "adopted")
        with self.assertRaises(ValueError):
            self.mutate("schedule", enabled=True)
        with self.assertRaises(ValueError):
            self.mutate("pledge", gross=500)

    def test_replay_caps_void_and_expiry(self):
        self.meet()
        before = self.query()["version"]
        barrier = Barrier(2)

        def compete(_):
            barrier.wait(timeout=5)
            try:
                self.query(op="pledge", version=before, data={"gross": 2000}, pet="cat04")
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(compete, range(2))), 1)
        self.mutate("pledge", gross=2000)
        with self.assertRaises(ValueError):
            self.mutate("pledge", gross=2000)
        self.mutate("pledge", gross=1464)
        fund = self.query()["pals"][0]["fund"]
        self.assertEqual((fund["options"], fund["held"]), ([], 5000))
        ref = fund["orders"][0]["id"]
        with self.assertRaises(ValueError):
            self.mutate("closed", "desk")
        self.mutate("void", "desk", id=ref)
        self.assertEqual(self.query()["pals"][0]["fund"]["remaining"], 1320)
        with self.assertRaises(ValueError):
            self.mutate("verify", "desk", id=ref, net=1320)
        for _ in range(3):
            self.mutate("advance")
        self.assertEqual(self.query()["pals"][0]["fund"]["status"], "expired")
        with self.assertRaises(ValueError):
            self.mutate("pledge", gross=500)

    def test_isolation_restart_ttl_and_deletion(self):
        self.meet()
        self.mutate("send", topic="note", message="One room only")
        self.mutate("pledge", gross=500)
        self.mutate("void", "desk", id=self.query()["pals"][0]["fund"]["orders"][0]["id"])
        self.mutate("closed", "desk")
        other = self.rooms.create()
        self.assertEqual(self.rooms.request("/pals", {"op":"read"}, other["owner"])["pals"], [])
        self.rooms.request("/close", {}, other["manage"])
        self.now += 10
        self.rooms = self.start()
        with self.assertRaises(PermissionError):
            self.query()
        self.keys = self.rooms.request("/renew", {}, self.keys["manage"])
        self.assertEqual(self.keys["ttl"], 20)
        self.assertEqual(self.query()["pals"][0]["letters"][0]["message"], "One room only")
        self.assertEqual(self.query("audit")["pals"][0]["draft"]["kind"], "closed")
        self.mutate("publish", "audit")
        self.now += 20
        with self.assertRaises(PermissionError):
            self.query()
        self.rooms.sweep()
        self.assertFalse(list(self.rooms.folder.iterdir()))

    def test_image_transport_allowlist_and_role_http(self):
        with patch.object(run39, "resources", return_value={}):
            server = self.enterContext(serve55.Server("127.0.0.1", 0, 0, self.rooms, lambda _: "ready"))
        thread = Thread(target=server.serve_forever, args=(.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        host = "127.0.0.1:" + str(server.server_port)

        def call(path, status, key=""):
            headers = {"Origin": "http://"+host, "X-Room": key, "Content-Type": "application/json"}
            with closing(HTTPConnection(host, timeout=5)) as client:
                if key:
                    client.request("POST", path, b'{"op":"read"}', headers)
                else:
                    client.request("GET", path, headers=headers)
                response = client.getresponse()
                self.assertEqual(response.status, status)
                return response.getheader("Content-Type"), response.read()

        self.meet()
        for role in ("owner", "desk", "audit"):
            self.assertEqual(json.loads(call("/pals", 200, self.keys[role])[1])["pals"][0]["id"], "cat04")
        call("/pals", 403, self.keys["manage"])
        for path in ("/photo/cat00.jpg", "/photo/%2e.jpg", "/photo/cat31.jpg", "/photo/cat04.jpg?unknown"):
            call(path, 404)
        with BytesIO() as buf, Image.new("RGB", (900, 700), "orange") as sample:
            sample.save(buf, "JPEG")
            with patch.object(pals47, "_thumbnails", {}):
                with patch.object(gallery27, "verified_bytes", return_value=buf.getvalue()) as photo:
                    mime, pixels = call("/photo/cat04.jpg", 200)
                    self.assertEqual(mime, "image/jpeg")
                    photo.assert_called_once_with("gallery/cat/cat04.jpg")
                    with Image.open(BytesIO(pixels)) as image:
                        self.assertEqual(max(image.size), 640)
                        self.assertFalse(image.getexif())
                with patch.object(gallery27, "verified_bytes", side_effect=ValueError):
                    call("/photo/cat04.jpg", 503)
