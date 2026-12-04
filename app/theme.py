"""Look and feel of the app: CSS and small HTML fragments (pure functions, no Streamlit).

The style mixes two references: the bold gradients, heavy type and numbered "top" lists of a
yearly listening recap, and the frosted-glass cards, large radii and system font of a modern
music player. "Bubble" in the title is written with soap bubbles, one letter each.

Every artist name goes through ``html.escape``: names come from MusicBrainz, not from us.
"""

from __future__ import annotations

from html import escape

# Gradient pairs for artist "covers"; an artist always gets the same one (by id).
COVER_GRADIENTS = (
    ("#FF2D55", "#FF9F0A"),
    ("#7B5CFF", "#2DE2E6"),
    ("#FF375F", "#BF5AF2"),
    ("#0A84FF", "#64D2FF"),
    ("#FF9F0A", "#FFD60A"),
    ("#30D158", "#0A84FF"),
    ("#BF5AF2", "#FF6482"),
    ("#5E5CE6", "#FF2D55"),
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Nunito:wght@900&display=swap');

:root {
  --oob-bg: #0A0A0F;
  --oob-text: #F5F5F7;
  --oob-muted: #A1A1AA;
  --oob-pink: #FF2D55;
  --oob-violet: #7B5CFF;
  --oob-orange: #FF9F0A;
  --oob-glass: rgba(255, 255, 255, 0.06);
  --oob-glass-strong: rgba(255, 255, 255, 0.10);
  --oob-line: rgba(255, 255, 255, 0.12);
  --oob-gradient: linear-gradient(120deg, #FF2D55 0%, #BF5AF2 50%, #7B5CFF 100%);
  --oob-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI", sans-serif;
  --oob-display: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
}

/* ---------------------------------------------------------------- page */
.stApp {
  background:
    radial-gradient(42rem 42rem at 100% -8%, rgba(255, 45, 85, 0.30), transparent 62%),
    radial-gradient(38rem 38rem at -12% 28%, rgba(123, 92, 255, 0.28), transparent 62%),
    radial-gradient(34rem 34rem at 90% 78%, rgba(255, 159, 10, 0.14), transparent 62%),
    var(--oob-bg);
  background-attachment: fixed;
  color: var(--oob-text);
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; padding-bottom: 4rem; max-width: 760px; }
.stApp *:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {
  font-family: var(--oob-font);
}
.stApp h1, .stApp h2, .stApp h3, .stApp .oob-kicker,
.stApp .oob-step-num, .stApp .oob-step-title, .stApp .oob-results-title, .stApp .oob-rank,
.stApp .oob-cover, .stApp .oob-name {
  font-family: var(--oob-display); letter-spacing: -0.03em;
}
p, li { line-height: 1.5; }

/* ---------------------------------------------------------------- hero */
.oob-hero { text-align: center; margin: 0.2rem 0 1.4rem; }
.oob-kicker {
  display: inline-flex; align-items: center; justify-content: center; gap: 0.02em;
  font-family: var(--oob-display); font-weight: 800; letter-spacing: -0.04em;
  font-size: clamp(2.3rem, 9vw, 3.6rem); line-height: 1; margin-bottom: 0.7rem;
}
/* Glass bubble letters: SF Pro Rounded on Apple devices, Nunito elsewhere */
.stApp .oob-glass-text, .oob-glass-text {
  font-family: ui-rounded, "SF Pro Rounded", "Nunito", sans-serif !important;
  font-weight: 900; letter-spacing: 3px;
}
/* the O of "Out": a glass bubble caught while popping */
.oob-pop { width: 1.05em; height: 1.05em; overflow: visible; margin-right: 0.02em;
           transform: translateY(0.04em); }
.oob-pop .drops { transform-box: view-box; transform-origin: 76px 26px;
                  animation: oob-spray 3.4s ease-out infinite; }
@keyframes oob-spray {
  0% { transform: scale(0.85); opacity: 0.3; }
  30% { opacity: 1; }
  100% { transform: scale(1.15); opacity: 0; }
}
/* "Bubble": inflated glass letters */
.oob-word { display: block; width: min(100%, 600px); height: auto; margin: -0.2rem auto 0;
            overflow: visible; animation: oob-float 7s ease-in-out infinite; }
@keyframes oob-float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-5px); }
}
@media (prefers-reduced-motion: reduce) {
  .oob-word, .oob-pop .drops { animation: none; }
}
.oob-tagline { color: var(--oob-muted); font-size: 1.05rem; text-align: center;
               margin: 1.2rem 0 0; }

/* ---------------------------------------------------------------- steps */
.oob-step { display: flex; align-items: baseline; gap: 0.6rem; margin: 2.2rem 0 0.8rem;
            font-size: clamp(1.55rem, 6vw, 2.4rem); line-height: 1.05; }
.oob-step-num {
  font-family: var(--oob-display); font-weight: 900; font-size: 1em; flex: 0 0 auto;
  letter-spacing: -0.05em; background: var(--oob-gradient);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.oob-step-title { font-family: var(--oob-display); font-weight: 800; font-size: 1em;
                  letter-spacing: -0.035em; }

/* ---------------------------------------------------------------- inputs */
[data-testid="stTextInput"] input {
  background: var(--oob-glass-strong); border-radius: 14px; padding: 0.8rem 1rem;
  font-size: 1.02rem; color: var(--oob-text);
}
[data-testid="stTextInput"] div[data-baseweb="input"] {
  border-radius: 14px; border: 1px solid var(--oob-line); background: transparent;
}

/* radio groups as glass cards (Streamlit 1.67 DOM: group > option wrapper > label + caption) */
[data-testid="stRadioGroup"] {
  display: grid !important; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px;
}
[data-testid="stRadioGroup"] > div {
  position: relative; margin: 0; padding: 0.85rem 1rem 0.9rem; border-radius: 18px;
  background: var(--oob-glass); border: 1px solid var(--oob-line);
  backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
  transition: transform 0.15s ease, border-color 0.15s ease, background 0.15s ease;
}
[data-testid="stRadioGroup"] > div:hover { transform: translateY(-2px);
                                           border-color: rgba(255, 255, 255, 0.3); }
[data-testid="stRadioGroup"] > div[data-selected="true"] {
  background: linear-gradient(140deg, rgba(255,45,85,0.32), rgba(123,92,255,0.32));
  border-color: rgba(255, 255, 255, 0.5);
  box-shadow: 0 10px 30px rgba(255, 45, 85, 0.18);
}
/* the whole card is clickable: stretch the label over it, hide the round dot */
[data-testid="stRadioOption"]::after { content: ""; position: absolute; inset: 0; }
[data-testid="stRadioOption"] > div > div:first-child { display: none; }
[data-testid="stRadioOption"] p { font-weight: 800; font-size: 1.05rem;
                                  font-family: var(--oob-display); letter-spacing: -0.02em; }
[data-testid="stRadioCaption"] { margin: 0.15rem 0 0 !important; padding: 0 !important; }
[data-testid="stRadioCaption"] p { color: var(--oob-muted); font-size: 0.85rem; }
.stElementContainer:has([data-testid="stRadio"]), [data-testid="stRadio"],
[data-testid="stRadioGroup"] { width: 100% !important; }
@media (max-width: 560px) {
  [data-testid="stRadioGroup"] { grid-template-columns: 1fr; gap: 8px; }
  [data-testid="stRadioGroup"] > div { padding: 0.7rem 0.95rem; }
}

/* ---------------------------------------------------------------- buttons */
.stButton button, .stLinkButton a {
  border-radius: 999px; border: 1px solid var(--oob-line); background: var(--oob-glass);
  color: var(--oob-text); font-weight: 600; transition: transform 0.12s ease;
}
.stButton button:hover, .stLinkButton a:hover {
  border-color: rgba(255, 255, 255, 0.4); color: #fff; transform: translateY(-1px);
}
.stButton button[kind="primary"], [data-testid="stBaseButton-primary"] {
  background: var(--oob-gradient); border: none; color: #fff; font-weight: 800;
  box-shadow: 0 10px 30px rgba(255, 45, 85, 0.35);
}
.stButton button:disabled { opacity: 0.45; box-shadow: none; }
.st-key-go { width: 100% !important; }
.st-key-go button { width: 100%; padding: 0.95rem 1rem; }
.st-key-go button p { font-size: 1.1rem; font-weight: 800; }

/* search results: a list of rows */
[class*="st-key-add"] { width: 100% !important; }
[class*="st-key-add"] button {
  width: 100%; justify-content: flex-start; text-align: left; border-radius: 14px;
  padding: 0.55rem 0.9rem; background: transparent; border-color: transparent;
  border-bottom: 1px solid var(--oob-line); border-radius: 0;
}
[class*="st-key-add"] button:hover { background: var(--oob-glass); border-radius: 14px; }
[class*="st-key-add"] button > div { justify-content: flex-start; width: 100%; }
[class*="st-key-add"] button p { text-align: left; }

/* chosen artists: gradient pills */
[class*="st-key-rm"] button {
  background: linear-gradient(120deg, rgba(255,45,85,0.35), rgba(123,92,255,0.35));
  border-color: rgba(255, 255, 255, 0.25);
}

/* ---------------------------------------------------------------- results */
.oob-results-title {
  font-family: var(--oob-display); font-weight: 900; letter-spacing: -0.05em;
  font-size: clamp(2.3rem, 9vw, 3.6rem); line-height: 1; margin: 0.6rem 0 0.8rem;
  background: var(--oob-gradient); -webkit-background-clip: text; background-clip: text;
  color: transparent;
}
.oob-chip {
  display: inline-block; padding: 0.25rem 0.75rem; margin: 0 0.35rem 0.4rem 0;
  border-radius: 999px; background: var(--oob-glass-strong); border: 1px solid var(--oob-line);
  font-size: 0.88rem; font-weight: 600;
}
.oob-muted { color: var(--oob-muted); font-size: 0.92rem; }
[data-testid="stVerticalBlockBorderWrapper"]:has(.oob-card-head) {
  border-radius: 24px; border: 1px solid var(--oob-line) !important;
  background: var(--oob-glass); backdrop-filter: blur(22px); -webkit-backdrop-filter: blur(22px);
  padding: 0.35rem 0.4rem; margin-bottom: 0.4rem;
}
.oob-card-head { display: flex; align-items: center; gap: 0.95rem; }
.oob-rank {
  font-family: var(--oob-display); font-weight: 900; font-size: 1.9rem; letter-spacing: -0.05em;
  min-width: 2.4rem; color: rgba(255, 255, 255, 0.35); flex: 0 0 auto; white-space: nowrap;
}
.oob-cover {
  flex: 0 0 auto; width: 64px; height: 64px; border-radius: 14px;
  display: flex; align-items: center; justify-content: center;
  font-family: var(--oob-display); font-weight: 900; font-size: 1.45rem; color: #fff;
  letter-spacing: -0.03em; box-shadow: 0 10px 24px rgba(0, 0, 0, 0.35);
}
.oob-name { font-family: var(--oob-display); font-weight: 800; font-size: 1.3rem;
            letter-spacing: -0.02em; line-height: 1.15; }
.oob-path { display: flex; flex-wrap: wrap; align-items: center; gap: 0.35rem;
            margin: 0.9rem 0 0.2rem; font-size: 0.9rem; }
.oob-path .oob-chip { margin: 0; }
.oob-path .oob-arrow { color: var(--oob-muted); }
.oob-path .oob-chip.oob-here { background: var(--oob-gradient); border: none; color: #fff; }
.oob-why { color: var(--oob-muted); font-size: 0.9rem; margin: 0.35rem 0 0.6rem; }
.oob-footer { color: var(--oob-muted); font-size: 0.8rem; margin-top: 2rem; }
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
  .oob-rank { min-width: 1.8rem; font-size: 1.5rem; }
  .oob-cover { width: 52px; height: 52px; font-size: 1.2rem; }
}
</style>
"""


# Glass material shared by the title's bubble letters and the popping O:
# a light iridescent tint, a white sheen fading downwards, and a filter that adds the
# specular highlight of a curved surface lit from the upper left plus a thin bright rim.
GLASS_DEFS = (
    "<linearGradient id='oob-tint' x1='0' y1='0' x2='1' y2='0'>"
    "<stop offset='0%' stop-color='#FF2D55' stop-opacity='0.42'/>"
    "<stop offset='35%' stop-color='#FF9F0A' stop-opacity='0.32'/>"
    "<stop offset='65%' stop-color='#BF5AF2' stop-opacity='0.40'/>"
    "<stop offset='100%' stop-color='#0A84FF' stop-opacity='0.45'/></linearGradient>"
    "<linearGradient id='oob-sheen' x1='0' y1='0' x2='0' y2='1'>"
    "<stop offset='0%' stop-color='#fff' stop-opacity='0.35'/>"
    "<stop offset='50%' stop-color='#fff' stop-opacity='0.04'/>"
    "<stop offset='100%' stop-color='#fff' stop-opacity='0.14'/></linearGradient>"
    "<filter id='oob-glass' x='-10%' y='-25%' width='120%' height='150%' "
    "color-interpolation-filters='sRGB'>"
    # the glass is translucent, so first rebuild a solid silhouette to model the surface
    "<feComponentTransfer in='SourceAlpha' result='solid'>"
    "<feFuncA type='discrete' tableValues='0 1 1 1 1 1 1 1'/></feComponentTransfer>"
    "<feGaussianBlur in='solid' stdDeviation='7' result='bump'/>"
    "<feSpecularLighting in='bump' surfaceScale='6' specularConstant='1.0' "
    "specularExponent='45' lighting-color='#ffffff' result='spec'>"
    "<feDistantLight azimuth='235' elevation='55'/></feSpecularLighting>"
    "<feComposite in='spec' in2='solid' operator='in' result='gloss'/>"
    # refraction: a bright band just inside the edge, the middle stays clear
    "<feMorphology in='solid' operator='erode' radius='6' result='core'/>"
    "<feComposite in='solid' in2='core' operator='out' result='band'/>"
    "<feGaussianBlur in='band' stdDeviation='3' result='bandSoft'/>"
    "<feComposite in='bandSoft' in2='solid' operator='in' result='bandIn'/>"
    "<feFlood flood-color='#ffffff' flood-opacity='0.28'/>"
    "<feComposite in2='bandIn' operator='in' result='refraction'/>"
    "<feMorphology in='solid' operator='erode' radius='1.6' result='inner'/>"
    "<feComposite in='solid' in2='inner' operator='out' result='edge'/>"
    "<feGaussianBlur in='edge' stdDeviation='0.5' result='edgeSoft'/>"
    "<feFlood flood-color='#ffffff' flood-opacity='0.55'/>"
    "<feComposite in2='edgeSoft' operator='in' result='rim'/>"
    # glare: a soft white lip along the upper inner edge of each shape
    "<feOffset in='solid' dx='2' dy='7' result='down'/>"
    "<feComposite in='solid' in2='down' operator='out' result='lip'/>"
    "<feGaussianBlur in='lip' stdDeviation='2.2' result='lipSoft'/>"
    "<feComposite in='lipSoft' in2='solid' operator='in' result='lipIn'/>"
    "<feFlood flood-color='#ffffff' flood-opacity='0.55'/>"
    "<feComposite in2='lipIn' operator='in' result='glare'/>"
    "<feMerge><feMergeNode in='SourceGraphic'/><feMergeNode in='refraction'/>"
    "<feMergeNode in='gloss'/>"
    "<feMergeNode in='glare'/><feMergeNode in='rim'/></feMerge></filter>"
    "<linearGradient id='oob-glow' x1='0' y1='0' x2='1' y2='0'>"
    "<stop offset='0%' stop-color='#FF2D55'/><stop offset='50%' stop-color='#BF5AF2'/>"
    "<stop offset='100%' stop-color='#0A84FF'/></linearGradient>"
    "<filter id='oob-glass-shadow' x='-10%' y='-25%' width='120%' height='160%'>"
    "<feGaussianBlur stdDeviation='14'/></filter>"
)


def _glass_text(word: str, x: float, y: float, size: float, puff: float) -> str:
    """``word`` as inflated glass.

    The letters (with a round-joined stroke that puffs them) are used as a mask, and the glass
    is painted once inside it: overlapping translucent fill and stroke would otherwise show a
    second outline inside every letter.
    """
    w = escape(word)
    shape = (
        f"<text x='{x}' y='{y}' text-anchor='middle' font-size='{size}' "
        f"class='oob-glass-text' fill='#fff' stroke='#fff' stroke-width='{puff}' "
        f"stroke-linejoin='round'>{w}</text>"
    )
    area = "x='0' y='0' width='640' height='190'"
    return (
        f"<mask id='oob-letters' maskUnits='userSpaceOnUse' {area}>{shape}</mask>"
        # a soft colored glow under the glass instead of a dark shadow
        f"<g transform='translate(0 12)' filter='url(#oob-glass-shadow)' opacity='0.45'>"
        f"<rect {area} fill='url(#oob-glow)' mask='url(#oob-letters)'/></g>"
        f"<g filter='url(#oob-glass)'>"
        f"<rect {area} fill='url(#oob-tint)' mask='url(#oob-letters)'/>"
        f"<rect x='0' y='20' width='640' height='160' fill='url(#oob-sheen)' "
        f"mask='url(#oob-letters)'/></g>"
    )


def bubble_word(word: str = "Bubble") -> str:
    """SVG of ``word`` as glass bubble letters (inflated, translucent, glossy)."""
    return (
        "<svg class='oob-word' viewBox='0 0 640 190' aria-hidden='true' focusable='false'>"
        f"<defs>{GLASS_DEFS}</defs>{_glass_text(word, 320, 146, 144, 9)}</svg>"
    )


def popping_o() -> str:
    """The O of "Out" as a glass bubble that is popping: a ring torn at the upper right,
    with a few glass droplets flying out of the tear."""
    drops = "".join(
        f"<circle cx='{x}' cy='{y}' r='{r}' fill='url(#oob-tint)' stroke='#fff' "
        f"stroke-opacity='0.6' stroke-width='0.8'/>"
        for x, y, r in ((86, 16, 4.5), (97, 34, 3.2), (74, 4, 2.6), (99, 12, 2.0))
    )
    ring = (
        "<circle cx='48' cy='54' r='34' fill='none' stroke='{paint}' stroke-width='17' "
        "stroke-linecap='round' stroke-dasharray='176 38' transform='rotate(-14 48 54)'/>"
    )
    return (
        "<svg class='oob-pop' viewBox='0 0 100 100' aria-hidden='true' focusable='false'>"
        f"<defs>{GLASS_DEFS.replace('oob-', 'oob-o-')}</defs>"
        "<g filter='url(#oob-o-glass)'>"
        + ring.format(paint="url(#oob-o-tint)")
        + ring.format(paint="url(#oob-o-sheen)")
        + "</g><g class='drops' filter='url(#oob-o-glass)'>"
        + drops.replace("oob-tint", "oob-o-tint")
        + "</g></svg>"
    )


def bubble_title(kicker_rest: str = "ut of the", word: str = "Bubble") -> str:
    """Hero: a popping-bubble O + ``kicker_rest``, then ``word`` drawn with bubbles."""
    return (
        f"<div class='oob-hero' role='heading' aria-level='1' "
        f"aria-label='O{escape(kicker_rest)} {escape(word)}'>"
        f"<div class='oob-kicker' aria-hidden='true'>{popping_o()}"
        f"<span>{escape(kicker_rest)}</span></div>{bubble_word(word)}</div>"
    )


def step_header(number: int, title: str) -> str:
    return (
        f"<div class='oob-step'><span class='oob-step-num'>{number:02d}</span>"
        f"<span class='oob-step-title'>{escape(title)}</span></div>"
    )


def initials(name: str) -> str:
    """Up to two letters for a cover: "Lucio Dalla" -> "LD", "MØ" -> "M", "宇多田" -> "宇"."""
    words = [w for w in name.replace("-", " ").split() if w[:1].isalnum()]
    if not words:
        return name[:1] or "?"
    letters = [words[0][0]] + ([words[1][0]] if len(words) > 1 else [])
    return "".join(letters).upper()


def cover(artist_id: int, name: str) -> str:
    start, end = COVER_GRADIENTS[artist_id % len(COVER_GRADIENTS)]
    return (
        f"<div class='oob-cover' aria-hidden='true' "
        f"style='background: linear-gradient(135deg, {start}, {end})'>"
        f"{escape(initials(name))}</div>"
    )


def card_head(rank: int, artist_id: int, name: str, meta: str) -> str:
    return (
        f"<div class='oob-card-head'><div class='oob-rank'>{rank:02d}</div>"
        f"{cover(artist_id, name)}<div><div class='oob-name'>{escape(name)}</div>"
        f"<div class='oob-muted'>{escape(meta)}</div></div></div>"
    )


def bridge_path(names: list[str]) -> str:
    """Seed -> intermediate(s) -> suggestion as chips; the last one is highlighted."""
    chips = [
        f"<span class='oob-chip{' oob-here' if i == len(names) - 1 else ''}'>{escape(n)}</span>"
        for i, n in enumerate(names)
    ]
    return "<div class='oob-path'>" + "<span class='oob-arrow'>→</span>".join(chips) + "</div>"


def chips(names: list[str]) -> str:
    return "".join(f"<span class='oob-chip'>{escape(n)}</span>" for n in names)
