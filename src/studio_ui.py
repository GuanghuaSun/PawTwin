"""Transport helpers for the competition component. All user data stays session-local."""
from functools import lru_cache
from pathlib import Path

from PIL import ImageOps

from .competition_search import preview


@lru_cache(maxsize=1)
def assets():
    # Only immutable application code is shared between sessions.
    folder = Path(__file__).resolve().parent / "studio"
    return tuple((folder / f"studio.{ext}").read_text(encoding="utf-8") for ext in ("css", "js"))


def handle_event(session, key):
    """Consume the trigger before Streamlit renders the next view."""
    studio = session.get("studio")
    value = session.get("pawtwin", {}).get(key)
    if studio is None or value is None:
        return
    if key == "saved":
        studio.download_click(value)
    elif key == "action":
        studio.dispatch(value)


def payload(studio, *, known_print=None):
    """The result screen displays the input only as a small avatar."""
    data = studio.view(known_print=known_print)
    if data["stage"] == "matches" and studio.photo is not None:
        data["photo"] = preview(ImageOps.contain(studio.selection(), (144, 144)))
    return data
