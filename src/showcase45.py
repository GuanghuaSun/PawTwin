"""Build an in-memory sample rack from approved gallery assets only."""

from base64 import b64encode
from html import escape
from io import BytesIO

from PIL import Image

from . import gallery27
from .prints45 import render_print
from .retrieval import read_upload


def _link(url, text):
    return (f'<a href="{escape(url)}" target="_blank" rel="noreferrer noopener">'
            f'{escape(text)}</a>')


def gallery():
    """Preset pairs are first-ranked examples from the frozen reference search."""
    examples = (("cat", "cat04", "Milo", "Maple", "peach", "postcard", "Home is wherever you are."),
                ("dog", "dog30", "Sunny", "Toffee", "forest", "poster", "The day we found each other."),
                ("cat", "cat04", "Milo", "Maple", "night", "wallpaper", "Always a part of me."))
    images, notices = [], {}
    for key, pet, name, twin, theme, kind, note in examples:
        files = [f"queries/{key}.jpg", f"gallery/{pet[:3]}/{pet}.jpg"]
        pair = []
        for side, path in zip(("Left", "Right"), files):
            row = gallery27.credit(path)
            pair.append(gallery27.card_credit(side, row))
            notices[path] = (f'<li>{_link(row["url"], row["title"])} · {escape(row["attribution"])}'
                             f' · {_link(row["license_url"], row["license"])}</li>')
        photos = [read_upload(gallery27.verified_bytes(path)) for path in files]
        data = render_print(*photos, name, twin, theme, kind, note, credits=pair)
        thumb = BytesIO()
        with Image.open(BytesIO(data)) as art:
            art.thumbnail((1080, 940), Image.Resampling.LANCZOS)
            art.save(thumb, "JPEG", quality=89, optimize=True)
        payload = b64encode(thumb.getvalue()).decode("ascii")
        hidden = "" if not images else " hidden"
        images.append(f'<img class="{kind}" src="data:image/jpeg;base64,{payload}"'
                      f' alt="{name} &amp; {twin} · {kind}"{hidden}>')
    return "".join(images), "".join(notices.values())


def add_samples(html):
    try:
        images, credits = gallery()
    except (OSError, ValueError, KeyError):
        return html
    return (html.replace('id="showcase" hidden', 'id="showcase"')
            .replace("<!-- sample-prints -->", images)
            .replace("<!-- sample-credits -->", credits))
