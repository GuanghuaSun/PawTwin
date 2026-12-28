"""One loopback Uvicorn process owns the model cache and room ledger routing."""
import asyncio
import fcntl
import json
import logging
import os
from pathlib import Path
import socket
import stat
import sys

import uvicorn

from . import rooms39, run39, vault59
from .asgi55 import Application


class Engine(uvicorn.Server):
    announcement = None

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started and self.announcement:
            print("Station", self.announcement, flush=True)

    def handle_exit(self, sig, frame):
        # The process supervisor owns any forced stop. Return normally after draining.
        self.should_exit = True


class Server:
    def __init__(self, host, port, public, rooms, status):
        if host != "127.0.0.1" or not 0 <= port < 65536 or not 0 <= public < 65536:
            raise ValueError("Expected IPv4 loopback and valid local ports")
        self.probe = run39.Probe(rooms, status)
        files = run39.resources()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind((host, port))
            self.server_port = self.sock.getsockname()[1]
            hosts = {f"{h}:{p}" for h in ("127.0.0.1", "localhost")
                     for p in (self.server_port, public) if p}
            self.app = Application(rooms, hosts, files, self.probe)
            config = uvicorn.Config(self.app, host=host, port=self.server_port,
                                    http="h11", ws="none", interface="asgi3", lifespan="off",
                                    workers=1, loop="asyncio", proxy_headers=False,
                                    log_config=None, access_log=False, server_header=False,
                                    h11_max_incomplete_event_size=16384, backlog=32,
                                    timeout_keep_alive=3, timeout_graceful_shutdown=25,
                                    limit_concurrency=32)
            self.engine = Engine(config)
            self.sock.listen(32)
        except BaseException:
            self.sock.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.sock.close()
        self.app.shutdown()

    async def serve(self):
        # The sweep is independent of traffic. The service owns its lifecycle.
        task = asyncio.create_task(self.app.sweep())
        try:
            await self.engine.serve(sockets=[self.sock])
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    def serve_forever(self, poll_interval=None):
        asyncio.run(self.serve())

    def shutdown(self):
        self.engine.should_exit = True


def restrict_image_math():
    """This station needs neither optional Pillow expression module."""
    for name in ("PIL.ImageMath","PIL._imagingmath"):
        if sys.modules.get(name) is not None:
            raise RuntimeError("Unexpected optional Pillow module at startup")
        sys.modules[name] = None


def main():
    restrict_image_math()
    os.umask(0o077)
    for key, value in dict(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2",
                           PAWTWIN_DINO_BACKEND="torch", TOKENIZERS_PARALLELISM="false",
                           HF_HUB_OFFLINE="1").items():
        os.environ[key] = value
    # Never print addresses, paths, request bodies or grant headers from transport errors.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "asyncio"):
        logging.getLogger(name).disabled = True
    from . import competition_search as search, competition_vectors as vectors
    host = os.environ.get("PAWTWIN_BIND", "127.0.0.1")
    port = int(os.environ.get("PAWTWIN_PORT", "8739"))
    public = int(os.environ.get("PAWTWIN_PUBLIC_PORT", port))
    if host != "127.0.0.1" or not 0 < port < 65536 or not 0 < public < 65536:
        raise ValueError("Invalid loopback configuration")
    if not os.environ.get("PAWTWIN_STATE"):
        raise vault59.Unavailable("Private storage unavailable")
    state = Path(os.environ["PAWTWIN_STATE"])
    if not state.is_absolute() or state.is_relative_to(Path(__file__).resolve().parents[1]):
        raise vault59.Unavailable("Dedicated external storage required")
    if state.resolve() != state:
        raise ValueError("Use a dedicated state directory")
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    meta = state.stat()
    if meta.st_uid != os.getuid() or meta.st_mode & 0o077:
        raise ValueError("State requires a private directory owned by this account")
    fd = os.open(state / ".lock", os.O_NOFOLLOW | os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(fd, "r+b") as lock:
        meta = os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_uid != os.getuid():
            raise ValueError("Unexpected lock file")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with vault59.mounted(vault59.load(state)), rooms39.routing():
            rooms = rooms39.Rooms(state, ttl=int(os.environ.get("PAWTWIN_TTL", "1800")))
            vectors.DEFAULT_CACHE = state / "vectors" / "dinov2-commons27.bin"
            search.warmup("hsv")
            search.warmup("dinov2")
            from .competition_flow import warm_prints
            warm_prints()
            rooms.enable_prints()
            with Server(host, port, public, rooms, search.status) as server:
                health = server.probe.check()[0]["state"]
                drill = os.getenv("PAWTWIN_HSV_DRILL") == "1"
                if health != ("degraded" if drill else "ready"):
                    raise RuntimeError("Unexpected model or storage readiness")
                server.engine.announcement = health
                server.serve_forever()
            # Leave queued tickets for restart. Finish the current transaction before unlocking.
            from .competition_flow import _RENDERER
            _RENDERER.shutdown(wait=True,cancel_futures=True)
            rooms.sweep()
            print("Station response counts", json.dumps(server.app.counts, sort_keys=True), flush=True)
    print("Station stopped cleanly", flush=True)


if __name__ == "__main__":
    try:
        main()
    except vault59.Unavailable:
        raise SystemExit("Station unavailable: check private storage and key") from None
