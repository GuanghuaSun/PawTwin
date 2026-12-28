"""Authenticated private fields for the single-station server. No plaintext migration."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import stat


TAG = b"PT59"
OVERHEAD = 32
CHECK = ".vault59"
_active = None


class Unavailable(RuntimeError):
    """A fixed message only. Do not include filenames, credentials or contents."""


def require(ok):
    if not ok:
        raise Unavailable("Private storage unavailable")


def read_private(path, size):
    require(path.is_absolute() and path.resolve() == path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        st = os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.getuid()
                and stat.S_IMODE(st.st_mode) in (0o400,0o600) and st.st_size == size)
        data = stream.read(size+1)
        require(len(data)==size)
        return data


class Vault:
    def __init__(self, key):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        require(isinstance(key,bytes) and len(key)==32)
        self._cipher = AESGCM(key)

    @staticmethod
    def associated(fields):
        return TAG + json.dumps(fields, ensure_ascii=True, allow_nan=False, separators=(",",":")).encode()

    def seal(self, raw, *fields):
        nonce = secrets.token_bytes(12)
        return TAG + nonce + self._cipher.encrypt(nonce, raw, self.associated(fields))

    def open(self, blob, *fields):
        from cryptography.exceptions import InvalidTag
        require(isinstance(blob, bytes) and len(blob)>=OVERHEAD and blob.startswith(TAG))
        try:
            return self._cipher.decrypt(blob[4:16], blob[16:], self.associated(fields))
        except InvalidTag:
            raise Unavailable("Private storage unavailable") from None

    def check_state(self, root):
        # The caller holds the process lock. Never initialize over a former unencrypted station.
        marker = root / CHECK
        if not marker.exists():
            require(not marker.is_symlink() and all(p.name==".lock" for p in root.iterdir()))
            data = self.seal(b"station", "key-check")
            with os.fdopen(os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600),"wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            fd = os.open(root,os.O_DIRECTORY | os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        require(self.open(read_private(marker,7+OVERHEAD),"key-check")==b"station")


def load(root):
    try:
        key_path = Path(os.environ["PAWTWIN_KEY_FILE"])
        app = Path(__file__).resolve().parents[1]
        require(root.is_absolute() and root.resolve()==root and key_path.is_absolute()
                and key_path.resolve()==key_path and not key_path.is_relative_to(root)
                and not key_path.is_relative_to(app))
        for directory in (root,key_path.parent):
            st = directory.stat()
            require(st.st_uid==os.getuid() and stat.S_ISDIR(st.st_mode) and not st.st_mode & 0o077)
        vault = Vault(read_private(key_path,32))
        vault.check_state(root)
        return vault
    except (KeyError, OSError, ValueError, RuntimeError):
        raise Unavailable("Private storage unavailable") from None


@contextmanager
def mounted(vault):
    global _active
    require(_active is None and isinstance(vault,Vault))
    _active=vault
    try:
        yield vault
    finally:
        _active=None


def current():
    require(_active is not None)
    return _active


def field(conn, value, *identity, read=False):
    # Fail before touching a protected column if the station has no verified key.
    current()
    filename=Path(conn.execute("PRAGMA database_list").fetchone()[2]).name
    context=("ledger",filename,*identity)
    if read:
        return current().open(value,*context).decode("utf-8")
    return current().seal(value.encode("utf-8"),*context)
