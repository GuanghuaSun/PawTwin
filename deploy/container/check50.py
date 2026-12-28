"""Validate the offline CPU image and probe a dedicated, disposable judge station."""
import argparse
import base64
from contextlib import closing
from hashlib import file_digest
from http.client import HTTPConnection
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import sys


APP = Path("/app")
HERE = Path(__file__).resolve().parent
MODEL = "models/dinov2-vision.bin"


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def verify(root, pins):
    for name, digest in pins.items():
        path = root / name
        check(path.resolve() == path and path.is_file(), f"Missing or redirected file: {name}")
        with path.open("rb") as stream:
            check(file_digest(stream, "sha256").hexdigest() == digest, f"Digest mismatch: {name}")


def image():
    check(sys.version_info[:3] == (3, 14, 4) and os.getuid() == os.getgid() == 10001,
          "Unexpected interpreter or user")
    pins = json.loads((HERE / "manifest.json").read_bytes())
    verify(HERE, {"check50.py": pins["recipe"]["check50.py"]})
    verify(APP, pins["app"])
    verify(Path("/"), pins["fonts"])
    from PIL import ImageFont
    face = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 24)
    missing = bytes(face.getmask("\U0010ffff"))
    check(all(bytes(face.getmask(c)) != missing for c in "宠物笔友"), "Missing CJK glyphs")
    packages = json.loads((APP / "deploy/packages.json").read_bytes())["packages"]
    check(len(packages) == 18 and {"uvicorn", "click", "h11", "cryptography"} <= packages.keys(),
          "Expected CPU and ASGI packages")
    for name, dep in packages.items():
        pkg = distribution(name)
        check(pkg.version == dep["version"], f"Wrong installed version: {name}")
        verify(Path(pkg.locate_file("")), dep["notice_sha256"])
    return dict(app=len(pins["app"]), fonts=len(pins["fonts"]), cjk_glyphs=True,
                packages=len(packages), notices=sum(len(p["notice_sha256"]) for p in packages.values()),
                uid=os.getuid(), python=sys.version.split()[0])


def inputs():
    pins = {name: digest for digest, name in (line.split("  ") for line in
            (APP / "assets.sha256").read_text("ascii").splitlines())}
    check(len(pins) == 68 and MODEL in pins, "Unexpected asset list")
    # Only a deliberate, empty model mount may exercise the missing-model fallback.
    if os.getenv("PAWTWIN_HSV_DRILL") == "1":
        del pins[MODEL]
    files = set()
    for root in (APP / "data", APP / "models"):
        check(root.is_dir() and root.resolve() == root and os.statvfs(root).f_flag & os.ST_RDONLY,
              "Expected separate read-only input mounts")
        for path in root.rglob("*"):
            check(not path.is_symlink(), "Redirected input")
            if not path.is_dir():
                files.add(str(path.relative_to(APP)))
    check(files == pins.keys(), "Input set mismatch")
    verify(APP, pins)
    return len(pins)


def call(route, key="", token="", data=None, status=200, get=False):
    host = "127.0.0.1:" + os.getenv("PAWTWIN_PORT", "8739")
    with closing(HTTPConnection(host, timeout=60)) as client:
        if get:
            client.request("GET", "/" + route)
        else:
            headers = {"Origin": "http://" + host, "Content-Type": "application/json"}
            if key:
                headers["X-Room"] = key
            if token:
                headers["X-Session"] = token
            client.request("POST", "/" + route, json.dumps(data or {}).encode(), headers)
        response = client.getresponse()
        check(response.status == status, f"Unexpected HTTP {response.status} at {route}")
        return json.loads(response.read())


def rankings(keys, methods):
    gallery = APP / "data/commons27"
    expected = json.loads((APP / "tests/reference41.json").read_bytes())
    credits = json.loads((gallery / "catalog.json").read_bytes())["assets"]
    first = call("begin", keys["owner"])
    view = first["view"]

    def action(kind, **values):
        nonlocal view
        request = dict(type=kind, revision=view["revision"], lang="en", **values)
        view = call("action", keys["owner"], first["token"], request)["view"]
        check(not view["error"], f"Action failed: {kind}")
        return view

    errors = []
    for species in ("cat", "dog"):
        if errors:
            action("reset")
        name = f"queries/{species}.jpg"
        action("receive", photo=base64.b64encode((gallery / name).read_bytes()).decode("ascii"))
        for method in methods:
            if method == "dinov2":
                action("edit")
            rows = action("hsv" if method == "hsv" else "search", crop=0, species=species)
            check(rows["method"] == method and len(rows["choices"]) == 3, "Wrong ranking")
            for row, credit, (item, score) in zip(rows["choices"], rows["credits"][-3:],
                                                   expected[name][method], strict=True):
                check(credit["page_id"] == credits[item]["page_id"], "Wrong result or credit")
                errors.append(abs(row["score"] - score))
    check(max(errors) <= 0.00006, "Score outside HTTP rounding tolerance")
    return dict(methods=methods, positions=len(errors), max_delta=round(max(errors), 8))


def pen_pals(keys):
    def act(role, op, **values):
        version = call("pals", keys[role], data=dict(op="read"))["version"]
        request = dict(op=op, pet="cat04", version=version, data=values)
        return call("pals", keys[role], data=request)["pals"][0]

    story = act("owner", "resume", owner=False, nick="River", chapter=3)
    check(story["next_chapter"] == 4 and story["letters"][0]["seen"], "Unexpected chapter")
    order = act("owner", "pledge", gross=2000)["fund"]["orders"][0]
    desk = act("desk", "verify", id=order["id"], net=1840)
    check("letters" not in desk and "nick" not in desk and desk["fund"]["available"] == 1840,
          "Review the staff projection or simulated balance")
    draft = act("desk", "food", amount=1200)
    check(draft["fund"]["spent"] == 0, "Unapproved expense")
    approved = act("audit", "publish")["fund"]
    check((approved["spent"], approved["available"]) == (1200, 640), "Wrong simulated balance")
    return dict(chapter=3, staff_private_fields_hidden=True, simulated_balance_sen=640)


def smoke():
    report = image()
    report["inputs"] = inputs()
    degraded = report["inputs"] == 67
    available = call("healthz", get=True)
    strict = call("readyz", get=True, status=503 if degraded else 200)
    check(available["storage"] and available["hsv"] == "ready" and
          available["state"] == ("degraded" if degraded else "ready") and
          strict["state"] == ("unavailable" if degraded else "ready"), "Unexpected readiness")
    report["health"] = available
    report["strict_ready"] = not degraded
    keys = call("room")
    try:
        report["search"] = rankings(keys, ["hsv"] if degraded else ["hsv", "dinov2"])
        report["pen_pals"] = pen_pals(keys)
    finally:
        check(call("close", keys["manage"])["closed"], "Cannot close the smoke room")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("image", "serve", "health", "smoke"))
    action = parser.parse_args().action
    if action == "serve":
        check(os.statvfs(APP).f_flag & os.ST_RDONLY, "Use a read-only container root")
        check(os.getenv("PAWTWIN_STATE") == "/state" and os.getenv("PAWTWIN_BIND") == "127.0.0.1",
              "Use the isolated loopback and ephemeral state profile")
        for folder in ("/state", "/tmp"):
            info = Path(folder)
            check(info.is_mount() and info.resolve() == info and os.access(folder, os.W_OK),
                  "Expected isolated writable mounts")
        check(Path("/state").stat().st_uid == os.getuid()
              and not Path("/state").stat().st_mode & 0o077, "State must be private to the service")
        print(json.dumps(dict(**image(), inputs=inputs())), flush=True)
        os.chdir(APP)
        os.execv(sys.executable, [sys.executable, "-E", "-s", "-u", "-B", "-m", "src.serve55"])
    elif action == "health":
        print(json.dumps(call("healthz", get=True)))
    elif action == "image":
        check(not (APP / "data").exists() and not (APP / "models").exists(),
              "Runtime materials cannot be built into the application")
        print(json.dumps(image(), sort_keys=True))
    else:
        print(json.dumps(smoke(), sort_keys=True))


if __name__ == "__main__":
    main()
