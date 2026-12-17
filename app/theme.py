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

import itertools
import re
import unicodedata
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
.oob-logo { display: block; width: min(580px, 100%); height: auto; overflow: visible; }
.stApp .oob-logo text { font-family: "Inter", sans-serif !important; font-weight: 800; }
.stApp .oob-hero p.oob-tagline {
  margin: 0.9rem 0 0; color: var(--oob-black); font-size: 1rem !important; line-height: 1.4;
}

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
.st-key-go button, .st-key-nextbatch button { width: 100%; padding: 0.9rem 1rem; }
.st-key-go button p, .st-key-nextbatch button p { font-size: 1.05rem; }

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
  max-width: 100%; box-sizing: border-box; overflow-wrap: anywhere;
}
.oob-muted { color: var(--oob-muted); font-size: 0.92rem; }
/* artist cards: the bordered block is the stVerticalBlock holding the card head */
/* ---------------------------------------------------------------- artist card ("scheda
   artista M5"): a white top band (cover, number, name, listen button), a paper band with the
   trail of shared audiences, a white band with the feedback buttons; thin black rules. */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .oob-card) {
  border-radius: 0 !important; border: 1px solid var(--oob-rule) !important;
  background: var(--oob-white); padding: 0 !important; gap: 0 !important;
  margin-bottom: 1.1rem; overflow: hidden;
}
.oob-card-top { display: flex; align-items: center; justify-content: space-between;
                flex-wrap: wrap; gap: 1rem 1.5rem; padding: 1.5rem 1.6rem; }
.oob-card-id { display: flex; align-items: center; gap: 1.3rem; min-width: 0; }
.oob-cover {
  flex: 0 0 auto; width: 80px; height: 80px; display: flex; align-items: center;
  justify-content: center; background: var(--oob-black); color: var(--oob-white);
  font-weight: 800; font-size: 1.6rem; letter-spacing: -0.04em;
}
.oob-title-row { display: flex; align-items: baseline; gap: 0.55rem; flex-wrap: wrap; }
/* (.stApp prefix: the base rule gives every span the medium weight) */
.stApp .oob-rank { color: var(--oob-red); font-weight: 600; font-size: 1rem; flex: 0 0 auto; }
.stApp .oob-name { font-weight: 800; font-size: clamp(1.5rem, 4.5vw, 2.1rem); line-height: 1.05;
            letter-spacing: -0.045em; color: var(--oob-black); }
.oob-meta { color: var(--oob-muted); font-size: 0.95rem; margin-top: 0.35rem; }
.oob-card-id { flex: 1 1 auto; }
/* a single word wider than the card ("Llanfairpwllgwyngyll…") wraps instead of pushing the
   page sideways on phones: the flex children may shrink below their content */
.oob-card-id > div:last-child, .oob-title-row { min-width: 0; }
.stApp .oob-name, .oob-meta { overflow-wrap: anywhere; min-width: 0; }
/* the listen block hugs the right edge, also when a long name pushes it onto its own line;
   it is as wide as its widest line ("or YouTube · Bandcamp · MusicBrainz") and the button
   stretches to exactly that width */
.oob-listen { margin-left: auto; display: flex; flex-direction: column; align-items: stretch;
              width: max-content; text-align: right; }
.stApp a.oob-listen-btn {
  display: flex; justify-content: center; align-items: center; gap: 0.6rem;
  padding: 0.8rem 0.6rem;
  background: var(--oob-black); color: var(--oob-white) !important; font-weight: 600;
  text-decoration: none !important; white-space: nowrap;
}
.stApp a.oob-listen-btn:hover { background: #2A2A2A; }
.oob-dot { display: inline-block; width: 0.6em; height: 0.6em; border-radius: 50%;
           background: var(--oob-red); }
.oob-alt { color: var(--oob-muted); font-size: 0.85rem; margin-top: 0.45rem;
           white-space: nowrap; }
.stApp .oob-alt a { color: var(--oob-muted) !important; text-decoration: underline;
                    text-underline-offset: 2px; }
.oob-why-band { background: var(--oob-paper); border-top: 1px solid var(--oob-rule);
                border-bottom: 1px solid var(--oob-rule); padding: 1rem 1.6rem 1.2rem; }
.oob-why-label { font-size: 0.76rem; font-weight: 600; letter-spacing: 0.08em;
                 text-transform: uppercase; color: var(--oob-muted); }
.oob-trail { position: relative; display: grid; margin-top: 0.75rem; }
/* the line stops on the suggestion instead of running on to nothing: the last of n equal
   columns starts at (n-1)/n, and the centre of its 24px dot (which starts 3px before the
   column) is 9px further */
.oob-trail::before { content: ""; position: absolute; left: 8px; top: 8px;
                     right: calc(100% / var(--oob-nodes, 1) - 9px);
                     height: 2px; background: var(--oob-black); }
.oob-node { position: relative; min-width: 0; padding-right: 0.6rem; }
.oob-node-dot { position: relative; z-index: 1; width: 18px; height: 18px; border-radius: 50%;
                box-sizing: border-box; border: 2px solid var(--oob-black);
                background: var(--oob-white); }
.oob-node.oob-here .oob-node-dot { width: 24px; height: 24px; margin: -3px 0 0 -3px;
                                   border: none; background: var(--oob-red); }
.oob-node-role { color: var(--oob-muted); font-size: 0.85rem; margin-top: 0.75rem; }
.oob-node.oob-here .oob-node-role { color: var(--oob-red); }
.oob-node-name { font-weight: 700; font-size: 1.02rem; color: var(--oob-black);
                 letter-spacing: -0.01em; overflow-wrap: anywhere; hyphens: auto; }
/* a shared audience's name opens its listen links (a closed <details>, so no script) */
.oob-node-more summary { list-style: none; cursor: pointer; display: inline; }
.oob-node-more summary::-webkit-details-marker { display: none; }
.oob-nowrap { white-space: nowrap; }
.stApp .oob-node-more summary .oob-nowrap { font-weight: 700; }  /* .stApp span is 500 */
.oob-node-more summary:hover { text-decoration: underline; text-underline-offset: 3px; }
.oob-caret { display: inline-block; width: 0.42em; height: 0.42em; margin: 0 0 0.18em 0.4em;
             border-right: 2px solid var(--oob-muted); border-bottom: 2px solid var(--oob-muted);
             transform: rotate(45deg); vertical-align: middle; transition: transform 0.15s; }
.oob-node-more[open] .oob-caret { transform: rotate(-135deg); margin-bottom: -0.1em; }
.oob-node-links { display: flex; flex-direction: column; margin-top: 0.35rem;
                  border-left: 2px solid var(--oob-black); }
.stApp .oob-node-links a { color: var(--oob-black) !important; font-size: 0.85rem;
  font-weight: 500; text-decoration: none; padding: 0.3rem 0 0.3rem 0.6rem; min-height: 1.9rem;
  box-sizing: border-box; }
.stApp .oob-node-links a:hover { text-decoration: underline; text-underline-offset: 2px; }
/* bottom band: the feedback row (a Streamlit columns block inside the card) */
/* Streamlit gives markdown blocks a -1rem bottom margin, which pulled the feedback row up
   against the trail band: cancel it inside the card so the row sits centered in its band */
[data-testid="stMarkdownContainer"]:has(> .oob-card) { margin-bottom: 0 !important; }
/* (Streamlit 1.67 wraps the columns block: card > stLayoutWrapper > stHorizontalBlock) */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .oob-card)
  [data-testid="stHorizontalBlock"] {
  padding: 1.2rem 1.6rem 1.15rem !important; align-items: center; gap: 0.6rem !important;
}
[class*="st-key-fbup"] button, [class*="st-key-fbdown"] button {
  width: 46px; min-height: 46px; padding: 0; justify-content: center;
}
[class*="st-key-fbknew"] button { min-height: 46px; padding: 0 1.4rem; }
/* "More like this →" sits at the right edge: its column stacks its content to the end */
[data-testid="stColumn"]:has([class*="st-key-more"]) [data-testid="stVerticalBlock"] {
  align-items: flex-end;
}
[class*="st-key-more"] button, [class*="st-key-more"] button:hover {
  background: transparent !important; border: none !important; color: var(--oob-black) !important;
  padding: 0; min-height: 46px;
}
[class*="st-key-more"] button p { font-weight: 600; color: var(--oob-black) !important;
                                  font-size: 1rem; }
[class*="st-key-more"] button:hover p { text-decoration: underline; text-underline-offset: 3px; }
@media (max-width: 640px) {
  .oob-card-top, .oob-why-band { padding-left: 1rem; padding-right: 1rem; }
  /* phones: the listen block spans the card from the left to the right margin, and
     "or YouTube · Bandcamp · MusicBrainz" lines up on the left, under the button */
  .oob-listen { width: 100%; text-align: left; }
  .oob-cover { width: 60px; height: 60px; font-size: 1.25rem; }
  /* four nodes (far) on phones: a vertical trail, one node per row and the names at full
     width. In four ~77px columns the caret dropped alone below 20% of the names ("Whitemary")
     and long words lost their last letter ("Hilmarsso / n"); every horizontal variant tried
     moved the problem elsewhere. Each node draws the line down to the next dot's centre. */
  .oob-trail[style*="--oob-nodes: 4"] { grid-template-columns: 1fr !important; row-gap: 0.85rem; }
  .oob-trail[style*="--oob-nodes: 4"]::before { display: none; }
  .oob-trail[style*="--oob-nodes: 4"] .oob-node {
    display: grid; grid-template-columns: 18px 1fr; column-gap: 0.7rem; padding-right: 0; }
  .oob-trail[style*="--oob-nodes: 4"] .oob-node-dot { grid-row: 1 / span 2; }
  .oob-trail[style*="--oob-nodes: 4"] .oob-node-role { grid-column: 2; margin-top: 0;
                                                        line-height: 1.2; }
  .oob-trail[style*="--oob-nodes: 4"] .oob-node > :last-child { grid-column: 2; }
  .oob-trail[style*="--oob-nodes: 4"] .oob-node:not(:last-child)::after {
    content: ""; position: absolute; left: 8px; top: 9px; width: 2px;
    height: calc(100% + 0.85rem); background: var(--oob-black); }
  /* feedback row on phones: 👍 👎 "Already knew it" on one line, "More like this" below */
  [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .oob-card)
    [data-testid="stHorizontalBlock"] { padding: 1rem !important; }  /* same left margin */
  [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .oob-card)
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    flex: 0 0 auto !important; width: auto !important; min-width: 0 !important;
  }
  [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .oob-card)
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(4) { display: none; }
  [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .oob-card)
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(5) {
    flex: 1 1 100% !important;
  }
  [data-testid="stColumn"]:has([class*="st-key-more"]) [data-testid="stVerticalBlock"] {
    align-items: flex-start;
  }
}
.oob-footer { color: var(--oob-muted); font-size: 0.8rem; margin-top: 2.4rem;
              padding-top: 0.7rem; border-top: 1px solid var(--oob-rule); }

/* picked artists ("✕ 坂本龍一 (Ryūichi Sakamoto)"): wrap long names instead of cutting them,
   above all the Latin form that follows a name in another script */
[class*="st-key-rm"] button { height: auto; min-height: 2.5rem; padding-top: 0.35rem;
                              padding-bottom: 0.35rem; }
[class*="st-key-rm"] button p { white-space: normal !important; overflow: visible !important;
                                text-overflow: clip !important; overflow-wrap: anywhere;
                                line-height: 1.25; }
/* "Try Sideways · Niche →": alternatives under a short or empty list */
[data-testid="stHorizontalBlock"]:has([class*="st-key-try_"]) { margin-top: 0.5rem; }
@media (max-width: 640px) {  /* one per row on phones: their labels are long */
  [data-testid="stHorizontalBlock"]:has([class*="st-key-try_"]) > [data-testid="stColumn"] {
    flex: 1 1 100% !important; width: 100% !important; min-width: 100% !important;
  }
}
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
  /* the search placeholder keeps two examples, so the third is not cut at the edge: the
     real one turns transparent and the short text is drawn over the empty field, a little
     smaller (338px at 1.02rem, the field is 328px wide on a 360px phone) */
  .st-key-query input::placeholder { color: transparent; }
  .st-key-query [data-testid="stTextInputRootElement"] { position: relative; }
  .st-key-query:has(input:placeholder-shown) [data-testid="stTextInputRootElement"]::after {
    content: "Search an artist, e.g. Bob Dylan, Neil Young";
    position: absolute; left: 0; top: 50%; transform: translateY(-50%);
    color: var(--oob-muted); font-size: 0.95rem; white-space: nowrap; pointer-events: none;
  }
  /* the two "Show" buttons stay taller than the rest: they are the next step */
  .st-key-go button, .st-key-nextbatch button { min-height: 3.25rem; padding: 0.75rem 1rem; }
  .st-key-go button p, .st-key-nextbatch button p { font-size: 1rem; }
}
</style>
"""


STAFF_LINES = (212, 236, 260, 284, 308)  # y of the five lines of the staff


def _mark(ring: str) -> str:
    """The mark, in the coordinates of the PDF artwork: a ring crossed by a red five-line
    staff, and the red note that has left it (top right)."""
    staff = "".join(
        f"<line x1='57' y1='{y}' x2='458' y2='{y}' stroke='{RED}' stroke-width='3.2'/>"
        for y in STAFF_LINES
    )
    return (
        f"<g>{staff}</g>"
        f"<circle cx='208' cy='260' r='128' fill='none' stroke='{ring}' stroke-width='9'/>"
        f"<g fill='{RED}'><ellipse cx='387' cy='151' rx='30' ry='21' "
        "transform='rotate(-25 387 151)'/>"
        # stem: rounded top only; its right edge is tangent to the head at its rightmost
        # point (415.6, 145), where the stem ends, so the two join without a step
        "<path d='M404 145V60a5.8 5.8 0 0 1 11.6 0V145Z'/></g>"
    )


def symbol_svg(ring: str = BLACK, size: int | None = None) -> str:
    """The symbol alone: the ring, the staff and the note that has left it (icon, favicon)."""
    dims = f" width='{size}' height='{size}'" if size else ""
    return (
        f"<svg viewBox='50 32 416 416'{dims} xmlns='http://www.w3.org/2000/svg'>{_mark(ring)}</svg>"
    )


def logo() -> str:
    """The horizontal logo (site header) as inline SVG: the symbol, then "Out of the bubble"
    in Inter ExtraBold, tight tracking. ``textLength`` keeps the layout identical even before
    the web font loads."""
    return (
        "<svg class='oob-logo' viewBox='50 48 1466 352' aria-hidden='true' focusable='false'>"
        f"{_mark(BLACK)}"
        f"<text x='500' y='307' font-size='133' fill='{BLACK}' textLength='1008' "
        "lengthAdjust='spacingAndGlyphs' letter-spacing='-6'>Out of the bubble</text>"
        "</svg>"
    )


TAGLINE = (
    "From the artists you love to the ones you've never heard, one shared audience at a time."
    # non-breaking spaces: on phones "they should be." wraps as one, never "should be." alone
    "<br>Choose how far to go and how unknown they&nbsp;should&nbsp;be."
    "<br>No account needed."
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
    """Up to two letters for a cover: "Lucio Dalla" -> "LD", "MØ" -> "M", "宇多田" -> "宇",
    "[IVY]" -> "I", "...And You Will Know Us" -> "AY". Leading punctuation is skipped,
    symbols that are part of the name are kept ("$uicideboy$" -> "$")."""
    stripped = (
        "".join(itertools.dropwhile(lambda c: unicodedata.category(c).startswith("P"), w))
        for w in name.replace("-", " ").split()
    )
    words = [w for w in stripped if w[:1].isalnum() or w[:1] == "$"]
    if not words:
        return name[:1] or "?"
    letters = [words[0][0]] + ([words[1][0]] if len(words) > 1 else [])
    return "".join(letters).upper()


def cover(artist_id: int, name: str) -> str:
    """A black square with the artist's initials (no color: red is kept for the dot)."""
    return f"<div class='oob-cover' aria-hidden='true'>{escape(initials(name))}</div>"


TRAIL_ROLES = ("You picked", "Shared audience", "Suggested")


def _links_html(links: dict[str, str]) -> str:
    return "".join(
        f"<a href='{escape(url)}' target='_blank' rel='noopener'>{escape(n)}</a>"
        for n, url in links.items()
    )


def trail(names: list[str], links: list[dict[str, str] | None] | None = None) -> str:
    """The path as a line with nodes: hollow for your artist and the shared audiences, the
    red dot for the suggestion. Nodes sit at the start of equal columns, so with three of them
    they fall at 0, 1/3 and 2/3 of the width, and the line ends on the last one.

    ``links`` (one entry per node, None = plain name) turns a shared audience's name into a
    closed ``<details>``: a tap opens its Spotify / YouTube / ... links under it, no script."""
    nodes = []
    for i, name in enumerate(names):
        last = i == len(names) - 1
        role = TRAIL_ROLES[0] if i == 0 else TRAIL_ROLES[2] if last else TRAIL_ROLES[1]
        node_links = links[i] if links and 0 < i < len(names) - 1 else None
        if node_links:
            # the caret stays with the last letter, never alone on a new line; the rest of
            # the word can still wrap when it is wider than its column ("FKOFF1963" on phones)
            head, tail = name[:-1], name[-1:]
            label = (
                "<details class='oob-node-more'><summary class='oob-node-name' "
                f"title='Listen to {escape(name)}'>{escape(head)}"
                f"<span class='oob-nowrap'>{escape(tail)}"
                "<span class='oob-caret' aria-hidden='true'></span></span></summary>"
                f"<div class='oob-node-links'>{_links_html(node_links)}</div></details>"
            )
        else:
            label = f"<div class='oob-node-name'>{escape(name)}</div>"
        nodes.append(
            f"<div class='oob-node{' oob-here' if last else ''}'><div class='oob-node-dot'></div>"
            f"<div class='oob-node-role'>{role}</div>{label}</div>"
        )
    return (
        "<div class='oob-why-band'>"
        "<div class='oob-why-label'>Why this artist · each step is a shared audience</div>"
        f"<div class='oob-trail' lang='en' "  # lang: hyphens: auto needs it
        f"style='--oob-nodes: {len(names)}; grid-template-columns: repeat({len(names)}, 1fr)'>"
        f"{''.join(nodes)}</div></div>"
    )


def artist_card(
    rank: int | None,
    name: str,
    meta: str,
    links: dict[str, str],
    path: list[str] | None = None,
    path_links: list[dict[str, str] | None] | None = None,
) -> str:
    """Top band (cover, red number, name, meta, "Listen on Spotify" and the other links) and,
    when a path is given, the band with the trail (``path_links``: see ``trail``). ``links``
    maps service name -> URL, the first one being the main button."""
    (main_name, main_url), *others = links.items()
    alt = " · ".join(
        f"<a href='{escape(url)}' target='_blank' rel='noopener'>{escape(n)}</a>"
        for n, url in others
    )
    number = f"<span class='oob-rank'>{rank:02d}</span>" if rank is not None else ""
    return (
        "<div class='oob-card'><div class='oob-card-top'><div class='oob-card-id'>"
        f"{cover(0, name)}<div><div class='oob-title-row'>{number}"
        f"<span class='oob-name'>{escape(name)}</span></div>"
        + (f"<div class='oob-meta'>{escape(meta)}</div>" if meta else "")
        + "</div></div>"
        "<div class='oob-listen'>"
        f"<a class='oob-listen-btn' href='{escape(main_url)}' target='_blank' rel='noopener'>"
        f"<span class='oob-dot'></span>Listen on {escape(main_name)}</a>"
        f"<div class='oob-alt'>or {alt}</div></div></div>"
        + (trail(path, path_links) if path else "")
        + "</div>"
    )


DISTANCE_NOTES = {  # the line above the cards: how each suggestion was reached
    "near": "Straight from your artists' fans.",
    "sideways": "Each one comes through an artist your fans love.",
    "far": "Each one comes through two artists in between.",
}
TIER_NOTES = {  # and, on the line below, what the tier means ("\n" starts another line)
    "less_known": (
        "A real audience, just not the usual picks.\nTo dig deeper, try Niche or Hidden gems."
    ),
    "niche": "A small audience, mostly within their scene.",
    "hidden_gems": "A tiny audience, still waiting to be found.",
}


def distance_note(distance: str, tier: str) -> str:
    """Two short lines above the cards: how the artists were reached, and what the tier is."""
    lines = [DISTANCE_NOTES[distance], *TIER_NOTES[tier].split("\n")]
    return "<div class='oob-why'>" + "<br>".join(escape(line) for line in lines) + "</div>"


STEPS_AWAY = {"near": "one step", "sideways": "two steps", "far": "three steps"}
TIER_NOUNS = {  # singular, plural
    "less_known": ("less obvious artist", "less obvious artists"),
    "niche": ("niche artist", "niche artists"),
    "hidden_gems": ("hidden gem", "hidden gems"),
}


def _sentence(text: str) -> str:
    """End with a full stop, unless the last name already does ("Fred again..", "B.I.G.")."""
    return text if text.endswith(".") else text + "."


def _either(names: list[str]) -> str:
    """ "A", "A or B", "A, B or C"."""
    return " or ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _both(names: list[str]) -> str:
    """ "A", "A and B", "A, B and C"."""
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _shared_clause(many: str, steps: str, shared: list[str], others: str) -> str:
    """Picks whose artists at this distance are all claimed by another pick (each candidate
    belongs to the pick it shares the most fans with): they have some, so "nothing" would be
    wrong."""
    return f"the {many} {steps} from {_both(shared)} share even more fans with {others}"


NEAR_REASONS = {
    "better_known": "their fans mostly play better-known names",
    "lesser_known": "their fans mostly play lesser-known names",
    "few": "only a few artists share enough fans with them in our listening data",
}


def shortfall_note(
    n: int,
    distance: str,
    tier: str,
    missing: list[str],
    offer: bool = True,
    shared: list[str] | None = None,
    source: str | None = None,
    isolated: bool = False,
    reason: str = "better_known",
) -> str:
    """Why a list has fewer than 8 artists (or none): a distance never borrows artists from
    another, so popular picks can leave ``near`` short. ``missing`` = picks with no artist at
    this distance and tier; ``shared`` = picks whose artists all went to another pick;
    ``offer`` = "Try ..." buttons follow; ``source`` = the one artist of "More like this",
    named instead of "your picks"; ``isolated`` = no answer at all gives an artist, so the
    reason is too few shared fans, not the distance or tier; ``reason`` = why ``near`` is short
    (``recommend.near_reason``: "few", "better_known" or "lesser_known")."""
    if isolated and n == 0:
        who, verb = (source, "shares") if source else ("Your picks", "share")
        nxt = "try More like this on another artist" if source else "try other artists"
        text = (
            f"{who} {verb} too few fans with other artists in our listening data: "
            f"nothing at any distance or tier yet. To explore, {nxt}."
        )
        return f"<div class='oob-why'>{escape(text)}</div>"
    one, many = TIER_NOUNS[tier]
    steps = STEPS_AWAY[distance]
    far_why = "few chains of shared fans reach this tier"
    why = NEAR_REASONS[reason] if distance == "near" else far_why
    picks = source or "your picks"
    if n == 0:
        text = f"No {one} is {steps} from {picks}: {why}."
    elif n == 1:
        text = f"Only one {one} is {steps} from {picks}: {why}."
    else:
        text = f"Only {n} {many} are {steps} from {picks}: {why}."
    if missing and n and not source:
        text += " " + _sentence(f"Nothing {steps} from {_either(missing)}")
    if shared and n:
        clause = _shared_clause(many, steps, shared, "your other picks")
        text += " " + _sentence(clause[0].upper() + clause[1:])
    if offer:
        text += " Try another distance or tier:"
    return f"<div class='oob-why'>{escape(text)}</div>"


def missing_note(
    contributors: list[str],
    missing: list[str],
    distance: str,
    tier: str,
    offer: bool,
    shared: list[str] | None = None,
    ended: str | None = None,
    more: bool = False,
) -> str:
    """A full list that comes from only some of the picks says which ones gave nothing, e.g.
    "All from SOPHIE: no niche artist is one step from Charli xcx or Caroline Polachek."
    ``missing`` = picks with no artist at all; ``shared`` = picks whose artists all share
    more fans with another pick ("the niche artists two steps from Metallica share even more
    fans with your other picks").

    ``ended`` (the picks, as named in "That's every artist we can link to …") joins the end
    of the list in the same note, so the two never offer the same Try buttons twice; ``more``
    = there are buttons, but none that includes the missing picks."""
    one, many = TIER_NOUNS[tier]
    steps = STEPS_AWAY[distance]
    others = contributors[0] if len(contributors) == 1 else "your other picks"
    parts = []
    if missing:
        parts.append(f"no {one} is {steps} from {_either(missing)}")
    if shared:
        parts.append(_shared_clause(many, steps, shared, others))
    text = _sentence("; ".join(parts))
    if len(contributors) == 1:
        text = f"All from {contributors[0]}: {text}"
    else:
        text = text[0].upper() + text[1:]
    if ended:  # one sentence: what is missing first, then the end of the list
        if text.endswith(".") and not text.endswith(".."):  # "..": a name ending the sentence
            text = text[:-1]
        text += f", and that's every artist we can link to {ended} for these answers."
    if offer:
        # names, not "it" / "them": "it" reads as an object for a band ("To include it") and is
        # ambiguous after the sentence on shared fans
        names = _both(missing + (shared or []))
        text += f" To include {names} or find more, try:" if ended else f" To include {names}, try:"
    elif ended and more:
        text += " Try another distance or tier for more:"
    return f"<div class='oob-why'>{escape(text)}</div>"


def show_label(n: int | None, more: bool = False) -> str:
    """The real number on the buttons: "Show me 8 artists", "Show me 1 artist", "Show 3 more
    artists". ``None`` = not known yet (fewer than 3 picks); 0 = nothing at this distance."""
    if n is None:
        return "Show me artists"
    if n == 0:
        return "No artists here: see why"
    noun = "artist" if n == 1 else "artists"
    return f"Show {n} more {noun}" if more else f"Show me {n} {noun}"


def tier_caption(description: str, n: int | None, distance: str) -> str:
    """The caption under a tier option: its description, or, when these answers give no
    artist, that there is none ("none this close to your picks" under Niche for very popular
    picks in Near). ``n`` = artists at this distance and tier (None: fewer than 3 picks)."""
    if n != 0:
        return description
    return "none this close to your picks" if distance == "near" else "none at this distance"


def results_title(template: str, n: int, isolated: bool = False) -> str:
    """ "Your {n} artists" -> "Your 5 artists" / "Your 1 artist"; no artists at all gets its
    own title (``isolated``: none at any distance or tier)."""
    if n == 0:
        return "No artists to suggest yet" if isolated else "No artists at this distance"
    title = template.replace("{n}", str(n))
    return title.replace("1 artists", "1 artist") if n == 1 else title


# MusicBrainz genres are lowercase: these words are acronyms ("edm" -> EDM, "uk garage" -> UK
# garage, "contemporary r&b" -> contemporary R&B); "j-pop", "k-pop" stay as they are.
GENRE_ACRONYMS = frozenset(
    {
        "edm",
        "r&b",
        "ebm",
        "idm",
        "mpb",
        "aor",
        "opm",
        "uk",
        "us",
        "nwobhm",
        "asmr",
        "dnb",
        "ccm",
        "nrg",
        "c86",
    }
)


def genre_label(genre: str, capitalize: bool = True) -> str:
    """A genre as shown: acronyms in capitals, the first letter capitalized for the card
    ("Contemporary R&B"), left lowercase in the search menu ("contemporary R&B")."""
    # split on hyphens too: "hi-nrg" -> "hi-NRG" ("Hi-NRG" on a card)
    parts = re.split(r"([ -])", genre)
    text = "".join(w.upper() if w in GENRE_ACRONYMS else w for w in parts)
    return text[:1].upper() + text[1:] if capitalize else text


def chips(names: list[str]) -> str:
    return "".join(f"<span class='oob-chip'>{escape(n)}</span>" for n in names)
