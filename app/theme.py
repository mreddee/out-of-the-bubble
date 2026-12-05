"""Look and feel of the app: CSS and small HTML fragments (pure functions, no Streamlit).

Visual identity "02 · Radio svizzera": a grid, thin rules and a single red dot, the dot that
has left the circle. Clean and authoritative, like an independent radio station.

* Colors: black #111111, signal red #E8361F, paper #EFEEEA, white #FFFFFF.
* Type: Inter ExtraBold for the logo and titles (tight leading, -4.5% tracking), Inter Medium
  for text and interface.
* Red is used for one thing at a time: the dot, the step number, the active choice.

Every artist name goes through ``html.escape``: names come from MusicBrainz, not from us.
"""

from __future__ import annotations

from html import escape

BLACK = "#111111"
RED = "#E8361F"
PAPER = "#EFEEEA"
WHITE = "#FFFFFF"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@500;600;800&display=swap');

:root {
  --oob-black: #111111;
  --oob-red: #E8361F;
  --oob-paper: #EFEEEA;
  --oob-white: #FFFFFF;
  --oob-muted: #5E5D59;
  --oob-rule: #111111;
  --oob-hairline: rgba(17, 17, 17, 0.16);
  --oob-font: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

/* ---------------------------------------------------------------- page */
.stApp { background: var(--oob-paper); color: var(--oob-black); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.4rem; padding-bottom: 3rem; max-width: 760px; }
.stApp *:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {
  font-family: var(--oob-font);
}
.stApp p, .stApp li, .stApp span, .stApp label, .stApp input { font-weight: 500; }
p, li { line-height: 1.5; }

/* ---------------------------------------------------------------- header: the logo */
.oob-hero { margin: 0 0 0.4rem; padding-bottom: 1.1rem; border-bottom: 1px solid var(--oob-rule); }
.oob-logo { display: block; width: min(420px, 100%); height: auto; overflow: visible; }
.stApp .oob-logo text { font-family: "Inter", sans-serif !important; font-weight: 800; }
.stApp .oob-hero p.oob-tagline {
  margin: 0.9rem 0 0; color: var(--oob-black); font-size: 1rem !important; line-height: 1.4;
}
.stApp .oob-hero p.oob-tagline b { font-weight: 800; }

/* ---------------------------------------------------------------- titles */
.oob-step { display: flex; align-items: baseline; gap: 0.45rem; margin: 2.2rem 0 0.9rem;
            font-size: clamp(1.4rem, 4.6vw, 1.75rem); line-height: 1.1; }
.oob-step-num, .oob-step-title { font-weight: 800 !important; letter-spacing: -0.045em; }
.oob-step-num { color: var(--oob-red); flex: 0 0 auto; }
.oob-step-title { color: var(--oob-black); }

/* ---------------------------------------------------------------- search field: a rule
   (Streamlit 1.67 DOM: stTextInput > div > stTextInputRootElement > input) */
[data-testid="stTextInputRootElement"] {
  background: transparent !important; border: none !important; border-radius: 0 !important;
  border-bottom: 2px solid var(--oob-black) !important; box-shadow: none !important;
}
[data-testid="stTextInput"] input {
  background: transparent !important; padding: 0.55rem 0 !important; font-size: 1.02rem;
  color: var(--oob-black); caret-color: var(--oob-black);
}
[data-testid="stTextInput"] input::placeholder { color: var(--oob-muted); opacity: 1; }

/* ---------------------------------------------------------------- options: a grid of cells
   (Streamlit 1.67 DOM: group > option wrapper > label + caption) */
.stElementContainer:has([data-testid="stRadio"]), [data-testid="stRadio"],
[data-testid="stRadioGroup"] { width: 100% !important; }
[data-testid="stRadioGroup"] {
  display: grid !important; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0;
  align-items: stretch !important; border: 1px solid var(--oob-rule);
}
[data-testid="stRadioGroup"] > div {
  /* no explicit height: a percentage height would switch off the grid's stretching */
  box-sizing: border-box; align-self: stretch !important; height: auto !important;
  position: relative; margin: 0; padding: 0.85rem 1rem 0.9rem; border-radius: 0;
  background: var(--oob-white); border-left: 1px solid var(--oob-rule);
}
[data-testid="stRadioGroup"] > div:first-child { border-left: none; }
[data-testid="stRadioGroup"] > div:hover { background: #F7F6F2; }
[data-testid="stRadioGroup"] > div[data-selected="true"] { background: var(--oob-black); }
[data-testid="stRadioGroup"] > div[data-selected="true"] p { color: var(--oob-white) !important; }
[data-testid="stRadioGroup"] > div[data-selected="true"] [data-testid="stRadioCaption"] p {
  color: #CFCDC7 !important;
}
/* the active choice gets the red dot */
[data-testid="stRadioGroup"] > div[data-selected="true"] [data-testid="stRadioOption"] p::after {
  content: ""; display: inline-block; width: 0.6em; height: 0.6em; margin-left: 0.4em;
  border-radius: 50%; background: var(--oob-red); vertical-align: 0.02em;
}
/* the whole cell is clickable: stretch the label over it, hide the round radio */
[data-testid="stRadioOption"]::after { content: ""; position: absolute; inset: 0; }
[data-testid="stRadioOption"] > div > div:first-child { display: none; }
[data-testid="stRadioOption"] p { font-weight: 800 !important; font-size: 1.02rem;
                                  letter-spacing: -0.02em; color: var(--oob-black); }
/* the caption sits outside the label and above the stretched click area: let clicks pass
   through it, or the lower half of every cell would not respond */
[data-testid="stRadioCaption"] { margin: 0.2rem 0 0 !important; padding: 0 !important;
                                 pointer-events: none; }
[data-testid="stRadioCaption"] p { color: var(--oob-muted); font-size: 0.86rem; }
@media (max-width: 560px) {
  [data-testid="stRadioGroup"] { grid-template-columns: 1fr; }
  [data-testid="stRadioGroup"] > div { border-left: none; border-top: 1px solid var(--oob-rule); }
  [data-testid="stRadioGroup"] > div:first-child { border-top: none; }
}

/* ---------------------------------------------------------------- buttons: square, ruled */
.stButton button, .stLinkButton a {
  border-radius: 0; border: 1px solid var(--oob-rule); background: var(--oob-white);
  color: var(--oob-black); font-weight: 600; box-shadow: none;
}
.stButton button p, .stLinkButton a p { font-weight: 600; }
.stButton button:hover, .stLinkButton a:hover {
  background: var(--oob-black); color: var(--oob-white); border-color: var(--oob-black);
}
.stButton button:hover p, .stLinkButton a:hover p { color: var(--oob-white); }
.stButton button[kind="primary"], [data-testid="stBaseButton-primary"] {
  background: var(--oob-black); border-color: var(--oob-black); color: var(--oob-white);
}
.stButton button[kind="primary"] p { color: var(--oob-white); font-weight: 800; }
.stButton button[kind="primary"]:hover { background: #2A2A2A; }
.stButton button:disabled { background: transparent; color: var(--oob-muted);
                            border-color: var(--oob-hairline); }
.stButton button:disabled p { color: var(--oob-muted); }
.st-key-go { width: 100% !important; }
.st-key-go button { width: 100%; padding: 0.9rem 1rem; }
.st-key-go button p { font-size: 1.05rem; }

/* search results: rows separated by hairlines */
[class*="st-key-add"] { width: 100% !important; }
[class*="st-key-add"] button {
  width: 100%; justify-content: flex-start; text-align: left; padding: 0.55rem 0;
  background: transparent; border: none; border-bottom: 1px solid var(--oob-hairline);
}
[class*="st-key-add"] button:hover { background: transparent; color: var(--oob-black); }
[class*="st-key-add"] button:hover p { text-decoration: underline; text-underline-offset: 3px; }
[class*="st-key-add"] button > div { justify-content: flex-start; width: 100%; }
[class*="st-key-add"] button p { text-align: left; color: var(--oob-black); }

/* every control is clickable over its whole surface, text included: a hand cursor and no
   text selection (dragging a little while clicking used to select words instead) */
.stButton button, .stButton button *, .stLinkButton a, .stLinkButton a *,
[data-testid="stRadioGroup"] > div, [data-testid="stRadioGroup"] > div * {
  cursor: pointer !important; -webkit-user-select: none; user-select: none;
}

/* ---------------------------------------------------------------- results */
.oob-results-title { font-weight: 800; letter-spacing: -0.045em; line-height: 1;
                     font-size: clamp(2.2rem, 8vw, 3.2rem); margin: 0.6rem 0 0.9rem;
                     color: var(--oob-black); }
.oob-chip {
  display: inline-block; padding: 0.2rem 0.6rem; margin: 0 0.35rem 0.4rem 0;
  border: 1px solid var(--oob-rule); background: var(--oob-white);
  font-size: 0.86rem; font-weight: 600; color: var(--oob-black);
}
.oob-muted { color: var(--oob-muted); font-size: 0.92rem; }
/* artist cards: the bordered block is the stVerticalBlock holding the card head */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .oob-card-head) {
  border-radius: 0 !important; border: 1px solid var(--oob-rule) !important;
  background: var(--oob-white); padding: 0.35rem 0.4rem; margin-bottom: 0.5rem;
}
.oob-card-head { display: flex; align-items: center; gap: 0.9rem; margin-bottom: 0.7rem; }
.oob-rank { font-weight: 800; font-size: 1.6rem; letter-spacing: -0.045em; min-width: 1.6rem;
            color: var(--oob-black); flex: 0 0 auto; white-space: nowrap; }
.oob-cover {
  flex: 0 0 auto; width: 56px; height: 56px; display: flex; align-items: center;
  justify-content: center; background: var(--oob-black); color: var(--oob-white);
  font-weight: 800; font-size: 1.25rem; letter-spacing: -0.04em;
}
.oob-name { font-weight: 800; font-size: 1.25rem; letter-spacing: -0.03em; line-height: 1.15;
            color: var(--oob-black); }
.oob-path { display: flex; flex-wrap: wrap; align-items: center; gap: 0.35rem;
            margin: 0.8rem 0 0.2rem; font-size: 0.88rem; }
.oob-path .oob-chip { margin: 0; }
.oob-path .oob-arrow { color: var(--oob-muted); }
.oob-path .oob-chip.oob-here { background: var(--oob-black); color: var(--oob-white); }
.oob-why { color: var(--oob-muted); font-size: 0.9rem; margin: 0.35rem 0 0.6rem; }
.oob-footer { color: var(--oob-muted); font-size: 0.8rem; margin-top: 2.4rem;
              padding-top: 0.7rem; border-top: 1px solid var(--oob-rule); }

/* phones: Streamlit stacks columns one per row; keep buttons two per row instead */
@media (max-width: 640px) {
  [data-testid="stHorizontalBlock"] {
    flex-direction: row !important; flex-wrap: wrap !important; gap: 8px !important;
  }
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    flex: 1 1 calc(50% - 8px) !important; width: calc(50% - 8px) !important;
    min-width: calc(50% - 8px) !important;
  }
  .stButton button, .stLinkButton a { min-height: 2.5rem; padding: 0.35rem 0.6rem; }
  .stButton button p, .stLinkButton a p { font-size: 0.9rem; }
}
@media (max-width: 480px) {
  .oob-rank { min-width: 1.3rem; font-size: 1.35rem; }
  .oob-cover { width: 46px; height: 46px; font-size: 1.05rem; }
}
</style>
"""


def symbol_svg(ring: str = BLACK, size: int | None = None) -> str:
    """The symbol alone: a ring with the red dot that has left it (icon, favicon)."""
    dims = f" width='{size}' height='{size}'" if size else ""
    return (
        f"<svg viewBox='0 0 100 100'{dims} xmlns='http://www.w3.org/2000/svg'>"
        f"<circle cx='44' cy='56' r='34' fill='none' stroke='{ring}' stroke-width='4.5'/>"
        f"<circle cx='71' cy='31' r='15' fill='{RED}'/></svg>"
    )


def logo() -> str:
    """The horizontal logo (site header) as inline SVG: the ring with the red dot that has
    left it, then "Out of the bubble" in Inter ExtraBold, tight tracking. ``textLength`` keeps
    the layout identical even before the web font loads."""
    return (
        "<svg class='oob-logo' viewBox='0 8 432 84' aria-hidden='true' focusable='false'>"
        f"<circle cx='40' cy='52' r='34' fill='none' stroke='{BLACK}' stroke-width='3.4'/>"
        f"<circle cx='67' cy='27' r='14.5' fill='{RED}'/>"
        f"<text x='94' y='67.5' font-size='44' fill='{BLACK}' textLength='334' "
        "lengthAdjust='spacingAndGlyphs' letter-spacing='-2'>Out of the bubble</text>"
        "</svg>"
    )


TAGLINE = (
    "Lesser-known artists connected to what you love, and <b>why</b> each one is suggested. "
    "No account needed."
)


def bubble_title() -> str:
    """Header: the logo (announced to screen readers as a heading), the tagline, a rule."""
    return (
        "<div class='oob-hero'><div role='heading' aria-level='1' "
        f"aria-label='Out of the bubble'>{logo()}</div>"
        f"<p class='oob-tagline'>{TAGLINE}</p></div>"
    )


def step_header(number: int | None, title: str) -> str:
    num = f"<span class='oob-step-num'>{number}</span>" if number is not None else ""
    return f"<div class='oob-step'>{num}<span class='oob-step-title'>{escape(title)}</span></div>"


def initials(name: str) -> str:
    """Up to two letters for a cover: "Lucio Dalla" -> "LD", "MØ" -> "M", "宇多田" -> "宇"."""
    words = [w for w in name.replace("-", " ").split() if w[:1].isalnum()]
    if not words:
        return name[:1] or "?"
    letters = [words[0][0]] + ([words[1][0]] if len(words) > 1 else [])
    return "".join(letters).upper()


def cover(artist_id: int, name: str) -> str:
    """A black square with the artist's initials (no color: red is kept for the dot)."""
    return f"<div class='oob-cover' aria-hidden='true'>{escape(initials(name))}</div>"


def card_head(rank: int | None, artist_id: int, name: str, meta: str) -> str:
    rank_html = f"<div class='oob-rank'>{rank}</div>" if rank is not None else ""
    return (
        f"<div class='oob-card-head'>{rank_html}{cover(artist_id, name)}"
        f"<div><div class='oob-name'>{escape(name)}</div>"
        f"<div class='oob-muted'>{escape(meta)}</div></div></div>"
    )


def bridge_path(names: list[str]) -> str:
    """Seed -> intermediate(s) -> suggestion as ruled chips; the last one is filled black."""
    chips = [
        f"<span class='oob-chip{' oob-here' if i == len(names) - 1 else ''}'>{escape(n)}</span>"
        for i, n in enumerate(names)
    ]
    return "<div class='oob-path'>" + "<span class='oob-arrow'>→</span>".join(chips) + "</div>"


def chips(names: list[str]) -> str:
    return "".join(f"<span class='oob-chip'>{escape(n)}</span>" for n in names)
