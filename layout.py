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

# Colours. Fenn's named colours work everywhere; hex works on canvases (the badges),
# where a two-digit alpha suffix gives the soft tint behind each icon.
ACCENT = "#7C5CFF"      # replaced with Fenn's accent before every draw (configure)
GOLD, GREEN, BLUE, ROSE = "#E3B341", "#3FB950", "#4EA8FF", "#E06C9F"
ORANGE, TEAL, VIOLET, GREY = "#F0883E", "#2DBBA6", "#9D7CFF", "#8B95A7"

# Each prayer has its own colour through the day: dawn orange, sunrise gold, midday blue,
# afternoon teal, sunset pink, night purple. HEX for badges, NAMED for text, rings and bars.
PRAYER_HEX = {"Fajr": ORANGE, "Sunrise": GOLD, "Dhuhr": BLUE, "Asr": TEAL, "Maghrib": ROSE, "Isha": VIOLET}
PRAYER_NAMED = {"Fajr": "orange", "Sunrise": "yellow", "Dhuhr": "blue", "Asr": "teal",
                "Maghrib": "pink", "Isha": "purple"}

SECTION_COLOURS = {
    "list-checks": VIOLET, "eye": BLUE, "calculator": TEAL, "alarm": ORANGE, "bell-simple-ringing": ORANGE,
    "map-pin": ROSE, "bookmark-simple": GOLD, "crosshair": TEAL, "map-trifold": BLUE,
    "clock": BLUE, "calendar-blank": GREEN, "folder-open": GOLD, "gear": VIOLET,
    "sliders-horizontal": BLUE, "moon-stars": VIOLET, "map-pin-line": ROSE,
}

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


def configure(accent):
    """Use Fenn's accent colour for badges that follow the theme."""
    global ACCENT
    if isinstance(accent, str) and len(accent) == 7 and accent.startswith("#"):
        ACCENT = accent


def tint(colour):
    return ACCENT if colour in (None, "accent") else colour


def badge(icon, colour=None, size=30, fill=True):
    """An icon on a soft tinted circle, drawn on a canvas so the tint can be any colour."""
    col = tint(colour)
    r = size / 2
    return fenn.canvas(size, [fenn.circle(r, r, r, fill=col + "2E"),
                              fenn.glyph(r, r, icon, size=int(size * 0.54), color=col, fill=True if fill else None)],
                       width=size)


def prayer_badge(prayer, size=30, dim=False):
    return badge(PRAYER_ICONS.get(prayer, "clock"), GREY if dim else PRAYER_HEX.get(prayer), size)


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
    parts = [badge(icon, SECTION_COLOURS.get(icon, ACCENT) if icon != "moon-stars" else None, 38),
             fenn.column(words, gap=0), fenn.spacer()]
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


def section(title, icon=None, trailing=None, colour=None):
    parts = [badge(icon, colour or SECTION_COLOURS.get(icon), 24)] if icon else []
    parts.append(fenn.text(title, bold=True))
    return line(parts, trailing, gap=8)


def caption(value, color="dim", bold=None):
    return fenn.text(value, size="small", color=color, bold=bold)


def note(value, color="dim"):
    """Small wrapping text: only ever placed in columns/cards, never in rows."""
    return fenn.text(value, size="small", color=color, wrap=True)


def card(children, gap=CARD_GAP, padding=CARD_PAD, tooltip=None):
    """A card. Seen on screen in Fenn: a row placed straight in as a card's second
    child gets extra height, so its words drift above its icon. When the second
    child would be a row, everything after the first child goes in one column."""
    kids = [c for c in children if c is not None]
    if len(kids) > 2 and kids[1].get("type") == "row":
        kids = [kids[0], fenn.column(kids[1:], gap=gap)]
    elif len(kids) == 2 and kids[1].get("type") == "row":
        kids = [kids[0], fenn.column([kids[1]], gap=gap)]
    return fenn.card(kids, padding=padding, gap=gap, tooltip=tooltip)


def banner(icon, message, color="orange", action=None):
    """A notice card: icon and title line, wrapping message, optional button."""
    hexes = {"orange": ORANGE, "red": "#F85149", "green": GREEN, "teal": TEAL, "yellow": GOLD}
    body = [line([badge(icon, hexes.get(color, None if color == "accent" else ORANGE), 28),
                  fenn.text(message[0], bold=True)], gap=10)]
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


def toggle_line(control_id, value, label, hint=None, icon=None, colour=None):
    """A switch with its label (and a small coloured icon) on the left."""
    return setting(label, hint, fenn.toggle(control_id, value), icon, colour)


def setting(label, hint, control, icon=None, colour=None):
    """A settings row: a coloured icon, the words, and the control on the right."""
    words = [fenn.text(label)]
    if hint:
        words.append(caption(hint))
    left = [badge(icon, colour, 26)] if icon else []
    left.append(fenn.column(words, gap=0))
    return line(left, control, gap=10)
