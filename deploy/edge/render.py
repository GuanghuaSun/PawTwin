"""Check the RC8 edge profile or print a candidate configuration. No service control or network IO."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
FILES = {
    "nginx.conf.in": "e92db47f3c7d63468856842d53e01400a1f73a7da9b85ebc783ef2e30c6b099f",
    "pawtwin.service": "5a3cd6daa0a4ae1a8a5b44d2fde864815e5962fe291b87019e52c7604a4aee16",
    "pawtwin-edge.service": "97a8c8a73b892c8acc3af9f5737c9643444db774726321da94c6b7ac9e0f6a03",
}
RUNTIME = "/run/pawtwin-edge"
CERT = "/etc/pawtwin-edge/fullchain.pem"
KEY = "/etc/pawtwin-edge/key.pem"
UPSTREAM = 8739


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked_files():
    """Check the three reviewed inputs before making any substitutions."""
    files = {}
    for name, pin in FILES.items():
        path = HERE / name
        require(path.resolve() == path and path.is_file(), "Missing or redirected profile file")
        data = path.read_bytes()
        require(sha256(data).hexdigest() == pin, "Profile differs from the reviewed bytes")
        files[name] = data.decode("utf-8")
    return files


def render(host="pawtwin.test", port=9443, upstream=UPSTREAM, runtime=RUNTIME,
           certificate=CERT, key=KEY, *, external_preview=False, prerequisites_confirmed=False):
    """Return text only. The external profile uses a fixed layout and HTTPS port."""
    require(isinstance(host, str) and len(host) <= 253 and
            re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host),
            "Use a lower-case DNS host name only")
    require(type(port) == type(upstream) == int and 0 < port < 65536 and 1024 <= upstream < 65536
            and port != upstream, "Invalid port pair")
    require(type(external_preview) is bool and type(prerequisites_confirmed) is bool and
            external_preview == prerequisites_confirmed, "External preview requires explicit prerequisites")
    bind = "127.0.0.1"
    if external_preview:
        require(port == 443 and upstream == UPSTREAM and
                (runtime, certificate, key) == (RUNTIME, CERT, KEY), "Use the dedicated HTTPS profile")
        require(not host.endswith((".test", ".local", ".example", ".localhost", ".invalid", ".internal"))
                and not any(host == name or host.endswith("." + name)
                            for name in ("example.com", "example.org", "example.net")),
                "Use an approved dedicated domain")
        bind = "0.0.0.0"
    for path in (runtime, certificate, key):
        require(re.fullmatch(r"(?:/[a-zA-Z0-9_.-]+)+", str(path)) and
                not {".", ".."}.intersection(str(path).split("/")), "Unsafe nginx path")
    require(len({str(runtime), str(certificate), str(key)}) == 3, "Use distinct paths")
    fields = dict(HOST=host, PORT=str(upstream), BIND=f"{bind}:{port}",
                  AUTHORITY=host if port == 443 else f"{host}:{port}", RUNDIR=str(runtime),
                  CERT=str(certificate), KEY=str(key))
    conf = checked_files()["nginx.conf.in"]
    for field, value in fields.items():
        conf = conf.replace("{{" + field + "}}", value)
    require("{{" not in conf and "}}" not in conf, "Unresolved configuration")
    return conf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="pawtwin.test")
    parser.add_argument("--port", type=int, default=9443)
    parser.add_argument("--external-preview", action="store_true", help="Select the external IPv4 template")
    parser.add_argument("--prerequisites-confirmed", action="store_true",
                        help="Acknowledge authorization, dedicated DNS, TLS, firewall and host review")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--render", action="store_true", help="Print the candidate on stdout")
    mode.add_argument("--verify", type=Path, help="Compare a local candidate byte for byte")
    args = parser.parse_args()
    try:
        body = render(args.host, args.port, external_preview=args.external_preview,
                      prerequisites_confirmed=args.prerequisites_confirmed).encode("utf-8")
        if args.verify is not None:
            path = args.verify.absolute()
            require(path.resolve() == path and path.is_file() and path.stat().st_size == len(body)
                    and path.read_bytes() == body, "Configuration mismatch")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.render:
        sys.stdout.buffer.write(body)
    else:
        print("Profile OK", "external preview" if args.external_preview else "loopback",
              "sha256", sha256(body).hexdigest())


if __name__ == "__main__":
    main()
