"""Run a disposable, offline RC8 demo or check it and exit. No Docker required."""
import argparse
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import runpy
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep


ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
ARCHIVES = {
    "app-photos.zip": "3d285d461517c61cc51be9b694f2b74fa0d248d3250a23a9acb109815c85632d",
    "pawtwin-dinov2-small.zip": "bd3e30414af3a4c5ddb6262ac5def51a3375f63a3bc11bb009dda533d0f84e0f",
}
FONT_TEST = """
from src.competition_card import _font, _east_asian_font, _supports, _source, FONTS
face = _east_asian_font(24)
if not face or not _supports(face, '宠物笔友'):
    raise SystemExit('No working CJK font. Check Noto Sans CJK or the WSL Windows font mount.')
# Cached font data uses a BytesIO stream. Check the actual source and rendered glyphs.
for style in FONTS:
    if not _source(style):
        raise SystemExit('Check DejaVu core and extra fonts or the WSL Windows font mount.')
    latin = _font(style, 24)
    missing = bytes(latin.getmask(chr(0x10ffff)))
    for letter in 'PawTwin08':
        glyph = latin.getmask(letter)
        if not glyph.getbbox() or bytes(glyph) == missing:
            raise SystemExit('Check Latin font coverage for ' + style + '.')
"""


def stage(tmp, wheels, packs, check):
    # Reuse the source inventory and file verifier without invoking Docker.
    recipe = runpy.run_path(str(ROOT / "deploy/container/prepare50.py"))
    copy, app = recipe["copy"], tmp / "app"
    files = dict(recipe["PINS"])
    files.update(dict.fromkeys(recipe["FILES"]))
    files.update({f"src/{module}.py": None for module in recipe["MODULES"]})
    files.update({f"src/{d}/{p}": None for d, names in recipe["WEB"].items() for p in names.split()})
    files.update({
        "notebooks/inputs.sha256": "029157970ebd39630ba5dcbf5ac29f87804d879b1ae52d8491f038839368a3f5",
        "scripts/inputs41.py": "6ff3efca1c6d1756df2d9ee9e1e0f6534fae3cbe261d95d95a3d1233d3a5d102",
    })
    if check:
        files["scripts/verify_app41.py"] = None
        tests = list((ROOT / "tests").glob("test_*.py"))
        if not tests:
            raise ValueError("Missing the release test suite")
        files.update({f"tests/{test.name}": None for test in tests})
    for name, pin in files.items():
        copy(ROOT / name, app / name, pin)
    packages = json.loads((app / "deploy/packages.json").read_bytes())["packages"]
    if len(packages) != 18 or (app / "VERSION").read_text().strip() != "1.0.0-rc.8.3":
        raise ValueError("Use a complete, verified RC8 source checkout")
    for item in packages.values():
        name = item["wheel"]
        copy(wheels / name, tmp / "wheels" / name, item["sha256"])
    for name, pin in ARCHIVES.items():
        copy(packs / name, tmp / "packs" / name, pin)
    return app


@contextmanager
def child(command, folder, env, **options):
    # A private process group includes ensurepip and any test helpers.
    proc = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                            start_new_session=True, **options)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGINT)
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            except ProcessLookupError:
                proc.wait()


def prepare(tmp, args):
    print("Checking the local CPU wheels and two input archives...", flush=True)
    app = stage(tmp, args.wheels, args.packs, args.check)
    env = dict(PATH=os.defpath, HOME=str(tmp), TMPDIR=str(tmp), LANG="C.UTF-8",
               PIP_NO_INDEX="1", PIP_CONFIG_FILE=os.devnull, HF_HUB_OFFLINE="1",
               PAWTWIN_BIND=HOST, PAWTWIN_PORT=str(args.port), PAWTWIN_PUBLIC_PORT=str(args.port),
               PAWTWIN_STATE=str(tmp / "state"), PAWTWIN_DINO_BACKEND="torch",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2", OMP_NUM_THREADS="2")
    secret=tmp/"private-key"
    secret.mkdir(mode=0o700)
    with (secret/"key").open("xb") as sink:
        os.fchmod(sink.fileno(),0o600)
        sink.write(os.urandom(32))
    env["PAWTWIN_KEY_FILE"]=str(secret/"key")
    py = tmp / "env/bin/python"

    def run(hint, *command):
        with child(command, app, env) as proc:
            if proc.wait(timeout=600):
                raise RuntimeError(hint)

    run("Check Python 3.14 venv support and free space in /var/tmp.",
        sys.executable, "-IB", "-m", "venv", tmp / "env")
    pip = (py, "-IB", "-m", "pip", "--isolated", "--disable-pip-version-check")
    run("Check the Linux amd64 wheel directory and CPU lock.", *pip, "install", "-q", "--no-index",
        "--only-binary=:all:", "--no-deps", "--no-cache-dir", "--no-compile", "--require-hashes",
        "--find-links", tmp / "wheels", "-r", "deploy/requirements-linux-amd64.lock")
    run("Review the CPU dependency report.", *pip, "check")
    run("Check font availability for both languages.", py, "-B", "-c", FONT_TEST)
    run("Check the original app and model archives.", py, "-IB", "scripts/inputs41.py",
        "app", "--packs", tmp / "packs")
    for path in app.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    if args.check:
        run("Review the failing test above.", py, "-B", "-m", "unittest", "discover", "-s", "tests")
        run("Review the HTTP and ranking checks above.", py, "-IB", "scripts/verify_app41.py")
    return py, app, env


def serve(tmp, args):
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((HOST, args.port))
        except OSError as error:
            raise RuntimeError("Port unavailable. Try --port with another free port.") from error
    py, app, env = prepare(tmp, args)
    print("Warming HSV and DINOv2 on the CPU...", flush=True)
    log = tmp / "startup.log"
    # Apply the same glibc policy as the private service, only to the server process.
    service = dict(env, MALLOC_ARENA_MAX="2", MALLOC_MMAP_THRESHOLD_="4194304")
    with log.open("wb") as out, child([py, "-B", "-u", "-m", "src.serve55"], app, service,
                                      stdout=out, stderr=subprocess.STDOUT) as proc:
        deadline = monotonic() + 180
        while proc.poll() is None and monotonic() < deadline:
            # Do not probe a different service if the chosen port was taken during setup.
            startup = log.read_bytes()
            if b"Station degraded" in startup or b"Station unavailable" in startup:
                raise RuntimeError("Warm-up failed. Check RAM, free space in /var/tmp and the CPU wheel set.")
            if b"Station ready" in startup:
                conn = HTTPConnection(HOST, args.port, timeout=3)
                try:
                    conn.request("GET", "/readyz")
                    response = conn.getresponse()
                    ready = json.loads(response.read())
                    if (response.status == 200 and proc.poll() is None and ready["storage"]
                            and ready["state"] == ready["hsv"] == ready["dinov2"] == "ready"):
                        if args.check:
                            print("Checks passed. Both models and storage are ready.", flush=True)
                            return
                        print(f"Ready at http://{HOST}:{args.port}/   Press Ctrl+C to stop.", flush=True)
                        proc.wait()
                        raise RuntimeError("The application stopped unexpectedly.")
                finally:
                    conn.close()
            sleep(.25)
        raise RuntimeError("Startup failed. Check the port, available memory and input files. Run --check.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheels", required=True, type=Path, help="Local Linux CPU wheel directory")
    parser.add_argument("--packs", required=True, type=Path, help="Local app and DINOv2 ZIP directory")
    parser.add_argument("--port", type=int, default=8739)
    parser.add_argument("--check", action="store_true", help="Run tests, probe readiness and exit")
    args = parser.parse_args()
    if (sys.platform != "linux" or os.uname().machine != "x86_64" or sys.implementation.name != "cpython"
            or sys.version_info[:2] != (3, 14) or os.geteuid() == 0):
        parser.error("Use a regular account with CPython 3.14 on Linux x86-64 or WSL2 Ubuntu.")
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port between 1024 and 65535.")
    args.wheels, args.packs = (Path(os.path.abspath(p)) for p in (args.wheels, args.packs))
    os.umask(0o077)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, signal.default_int_handler)
    try:
        with TemporaryDirectory(dir="/var/tmp", prefix="pawtwin-local-") as folder:
            print(f"Temporary workspace {folder}", flush=True)
            serve(Path(folder), args)
    except KeyboardInterrupt:
        print("\nStopped. The temporary workspace was removed.")
        return 130 if args.check else 0
    except (OSError, ValueError, HTTPException, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"PawTwin could not start. {error} See deploy/LOCAL.md.", file=sys.stderr)
        return 1
    print("Temporary workspace removed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
