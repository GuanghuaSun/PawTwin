"""Map a browser selection to an integer crop on the oriented in-memory photo."""


def valid_focus(value):
    # Integer thousandths are stable across portrait, landscape and CSS scaling.
    return value is None or (type(value) is list and len(value) == 2 and
                             all(type(n) is int and 0 <= n <= 1000 for n in value))


def selection_box(size, percent, focus=None):
    """Keep the original rectangular center trim unless a person places a square."""
    if type(percent) is not int or not 0 <= percent <= 30 or not valid_focus(focus):
        raise ValueError("Invalid framing")
    w, h = size
    dx, dy = w * percent // 100, h * percent // 100
    if focus is None:
        return dx, dy, w - dx, h - dy
    edge = min(w - 2 * dx, h - 2 * dy)

    def start(length, fraction):
        midpoint = (length * fraction + 500) // 1000
        return max(0, min(length - edge, midpoint - edge // 2))

    x, y = start(w, focus[0]), start(h, focus[1])
    return x, y, x + edge, y + edge
