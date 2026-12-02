"""Shared layout for every page: one function builds the page shell, and the
small helpers below are the only way views make rows, sections and cards.

Fenn 0.6.3 layout rules this module enforces (verified against Fenn's own log
messages and renderer behaviour, and checked by tests/test_plugin.py):

1. `justify` accepts only "start" | "center" | "end". Any other value (for
   example "top") makes Fenn reject the *whole* page message, so the page
   silently keeps showing stale or empty content.
2. A row placed straight in a column (or card) stretches to the column's full
   height unless it contains a spacer, which pushes everything after it far
   down the page. Every row helper here ends its left part with a spacer.
3. At most one node may follow a flexible spacer in a row.
4. Wrapping text and text inputs never sit in a centre-aligned row.
6. Seen on screen: a row whose right side is a button, followed by a
   column-type sibling (e.g. a labelled chips block) in the same card, gets
   extra height and its button drops below centre. Put such blocks before
   the button rows, or make the button row the last item.
7. Seen on screen: a nested row after a spacer takes all remaining width, so
   nothing is right-aligned. `line()` therefore places right-hand nodes
   straight in the row (they keep their order).
5. The page root is a single scrolling column that starts at the top
   (justify="start"); nothing inside it scrolls on its own. Its content keeps
   a gutter on the right because Fenn draws the scroll bar over content.
"""

import fenn

GUTTER = 10          # right-hand room for Fenn's overlay scroll bar
SECTION_GAP = 12     # between top-level blocks of a page
CARD_PAD = 12
CARD_GAP = 8
ROW_GAP = 8

PRAYER_ICONS = {
    "Fajr": "sun-horizon",
    "Sunrise": "sun-dim",
    "Dhuhr": "sun",
    "Asr": "cloud-sun",
    "Maghrib": "moon",
    "Isha": "moon-stars",
}

# Fenn draws page actions from the right edge inwards (seen on screen), so this
# order shows Today, Location, Settings from left to right.
PAGE_ACTIONS = [
    {"id": "nav:settings", "icon": "gear", "tooltip": "Settings"},
    {"id": "nav:location", "icon": "map-pin", "tooltip": "Location"},
    {"id": "nav:home", "icon": "house", "tooltip": "Today"},
]


def page(scroll_id, header, blocks):
    """The page root used by every screen.

    One scrolling column, anchored to the top, holding the header followed by
    the page's blocks with uniform spacing.
    """
    body = fenn.column([header] + [b for b in blocks if b is not None],
                       gap=SECTION_GAP, justify="start")
    return fenn.column([fenn.row([body, fenn.spacer(size=GUTTER)])],
                       scroll=True, justify="start", id=scroll_id)


def header(title, subtitle=None, icon="moon-stars", trailing=None):
    """Page heading: icon, title and subtitle on the left, one control right."""
    words = [fenn.text(title, size="title", bold=True)]
    if subtitle:
        words.append(fenn.text(subtitle, size="small", color="dim"))
    parts = [fenn.icon(icon, size=26, color="accent", fill=True), fenn.column(words, gap=0), fenn.spacer()]
    if trailing is not None:
        parts.append(trailing)
    return fenn.row(parts, gap=10, align="center")


def line(left, right=None, gap=ROW_GAP, align="center"):
    """A row: nodes on the left, one node or a list of nodes pinned right.

    The right-hand nodes go straight into the row after the spacer, never
    inside a nested row: a nested row after a spacer takes all remaining
    width, the spacer collapses and nothing is right-aligned (seen on screen
    in Fenn 0.6.3). Nodes after the spacer keep their left-to-right order.
    """
    parts = list(left) + [fenn.spacer()]
    if isinstance(right, (list, tuple)):
        parts.extend(r for r in right if r is not None)
    elif right is not None:
        parts.append(right)
    return fenn.row(parts, gap=gap, align=align)


def section(title, icon=None, trailing=None):
    parts = [fenn.icon(icon, size=16, color="accent")] if icon else []
    parts.append(fenn.text(title, bold=True))
    return line(parts, trailing, gap=6)


def caption(value, color="dim", bold=None):
    return fenn.text(value, size="small", color=color, bold=bold)


def note(value, color="dim"):
    """Small wrapping text: only ever placed in columns/cards, never in rows."""
    return fenn.text(value, size="small", color=color, wrap=True)


def card(children, gap=CARD_GAP, padding=CARD_PAD):
    return fenn.card([c for c in children if c is not None], padding=padding, gap=gap)


def banner(icon, message, color="orange", action=None):
    """A notice card: icon and title line, wrapping message, optional button."""
    body = [line([fenn.icon(icon, size=18, color=color), fenn.text(message[0], bold=True)])]
    # Always a text line second: a button row there renders off-centre in Fenn 0.6.3.
    body.append(note(message[1] if len(message) > 1 and message[1] else ""))
    if action is not None:
        body.append(line([action]))
    return card(body)


def labelled(label, control, hint=None):
    """A setting: label (and hint) above its control."""
    kids = [caption(label, "text", True)]
    if hint:
        kids.append(note(hint))
    kids.append(control)
    return fenn.column(kids, gap=4)


def toggle_line(control_id, value, label, hint=None):
    """A switch with its label on the left."""
    words = [fenn.text(label)]
    if hint:
        words.append(caption(hint))
    return line([fenn.column(words, gap=0)], fenn.toggle(control_id, value))
