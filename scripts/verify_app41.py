"""Exercise RC8 with real inputs, a temporary local HTTP server and no user state."""
import argparse
import base64
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[1]


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def compare(result, expected, catalog):
    choices = result["choices"]
    check(len(choices) == len(expected) == 3, "Expected three choices")
    errors = []
    for row, credit, (name, score) in zip(choices, result["credits"][-3:], expected, strict=True):
        check(credit["page_id"] == catalog[name]["page_id"], "Different result or attribution")
        delta = abs(row["score"] - score)
        # The API rounds to four decimals and the reference uses six.
        check(delta <= 0.00006, "Search score outside tolerance")
        errors.append(delta)
    return errors


def run(room, host, inputs, expected, catalog):
    from PIL import Image

    def call(route, key="", token="", data=None, status=200, get=False):
        with closing(HTTPConnection(host, timeout=60)) as client:
            client.request("GET" if get else "POST", "/" + route,
                           None if get else json.dumps(data or {}).encode(),
                           {"Origin": "http://" + host, "Content-Type": "application/json",
                            "X-Room": key, "X-Session": token})
            resp = client.getresponse()
            check(resp.status == status, f"Unexpected HTTP {resp.status} at {route}")
            return json.loads(resp.read())

    ready = call("readyz", get=True)
    check(ready["state"] == "ready" and ready["storage"], "Strict readiness failed")
    keys = call("room")
    deltas = []
    try:
        first = call("begin", keys["owner"])
        session, view = first["token"], first["view"]

        def act(action, **fields):
            nonlocal view
            request = dict(type=action, revision=view["revision"], lang="en", **fields)
            view = call("action", keys["owner"], session, request)["view"]
            check(not view["error"], f"Application error for {action}: {view['error']}")
            return view

        for index, (key, path) in enumerate(inputs):
            if index:
                act("reset")
            act("receive", photo=base64.b64encode(path.read_bytes()).decode("ascii"))
            for method in ("hsv", "dinov2"):
                if method == "dinov2":
                    act("edit")
                result = act("search" if method == "dinov2" else "hsv",
                             crop=0, species=path.stem[:3])
                check(result["method"] == method, "Unexpected retrieval method")
                deltas.extend(compare(result, expected[key][method], catalog))

        data = act("pick", index=0)["card"].split(",", 1)[-1]
        with Image.open(BytesIO(base64.b64decode(data, validate=True))) as card:
            check(card.format == "JPEG" and card.size == (3000, 2160), "Unexpected postcard")
            card.load()
        act("support")
        act("open", amount=20)
        check(act("confirmed")["status"] == "confirmed", "Confirmation failed")
        desk = call("desk", keys["desk"])
        check((desk["n"], desk["net"], desk["actual"]) == (1, 1840, 0), "Wrong totals")
        values = dict(net=1840, paid=1200, balance=640, checked=True, ref="DEMO-01",
                      service_ref="LOG-01", goal=20, days=15, short=1)
        args = dict(month=desk["month"], version=desk["version"], values=values)
        draft = call("save", keys["desk"], data=args)
        check(call("report", keys["owner"], session)["report"] is None, "Visible draft")
        review = dict(month=draft["month"], version=draft["version"])
        call("approve", keys["desk"], data=review, status=403)
        result = call("approve", keys["audit"], data=review)
        receipt = call("report", keys["owner"], session)
        check(receipt["receipt"] == "included" and receipt["report"] == result["report"]
              and receipt["report"]["actual"] == 0, "Incorrect receipt")
    finally:
        call("close", keys["manage"])
    check(not room.live and not list(room.folder.iterdir()), "Cleanup incomplete")
    return dict(ready=ready, queries=len(inputs), methods=["hsv", "dinov2"], positions=len(deltas),
                max_http_score_delta=round(max(deltas), 8), postcard=True, draft_hidden=True,
                staff_approval_blocked=True, reviewer_approved=True, receipt_included=True,
                actual_sen=0, ledger_removed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Optional verified notebook input root for 20 more queries")
    args = parser.parse_args()
    os.umask(0o077)
    os.environ.update(PAWTWIN_DINO_BACKEND="torch", OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1",
                      MKL_NUM_THREADS="2", HF_HUB_OFFLINE="1")
    verify = [sys.executable, "-I", "-B", str(ROOT / "scripts/inputs41.py")]
    subprocess.run([*verify, "app"], check=True, cwd=ROOT)
    expected = json.loads((ROOT / "tests/reference41.json").read_bytes())
    gallery = ROOT / "data/commons27"
    inputs = [(k, gallery / k) for k in sorted(expected) if k.startswith("queries/")]
    if args.input:
        nb = args.input.resolve(strict=True)
        subprocess.run([*verify, "notebook", "--root", str(nb)], check=True, cwd=ROOT)
        inputs.extend((k, nb / "pawtwin-commons32" / k) for k in sorted(expected) if k.startswith("test/"))
    check(len(inputs) == (24 if args.input else 4), "Wrong test set")
    sys.path.insert(0, str(ROOT))
    from src import competition_search as search, competition_vectors as vectors, gallery27, rooms39, serve55

    with TemporaryDirectory(prefix="pt-check-") as td, rooms39.routing(test_only=True):
        vectors.DEFAULT_CACHE = Path(td) / "cache.bin"
        rooms = rooms39.Rooms(td)
        with serve55.Server("127.0.0.1", 0, 0, rooms, search.status) as app:
            for method in ("hsv", "dinov2"):
                search.warmup(method)
            thread = Thread(target=app.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
            thread.start()
            try:
                # One simulated visitor per three photos, ten budgeted operations each.
                # Pace the visits below the unmodified process and session limits.
                batches = []
                for i in range(0, len(inputs), 3):
                    if i:
                        sleep(max(0., started + 2.1 - monotonic()))
                    started = monotonic()
                    batches.append(run(rooms, f"127.0.0.1:{app.server_port}", inputs[i:i+3],
                                       expected, gallery27.catalog()))
                state = dict(batches[-1], rooms=len(batches))
                for k in ("queries", "positions"):
                    state[k] = sum(row[k] for row in batches)
                state["max_http_score_delta"] = max(row["max_http_score_delta"] for row in batches)
            finally:
                app.shutdown()
                thread.join()
            state["cache"] = search.get_engine("dinov2").cache_state
            state["reference_sha256"] = sha256((ROOT / "tests/reference41.json").read_bytes()).hexdigest()
            print(json.dumps(state, sort_keys=True))


if __name__ == "__main__":
    main()
