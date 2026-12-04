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
    ("#36E9FF", "#7B4DFF"),
    ("#F05BE8", "#7B4DFF"),
    ("#13A7A3", "#36E9FF"),
    ("#3B47D6", "#F05BE8"),
    ("#B20FB6", "#3B47D6"),
    ("#7B4DFF", "#13A7A3"),
    ("#36E9FF", "#F05BE8"),
    ("#3B47D6", "#13A7A3"),
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Montserrat:wght@900&display=swap');

:root {
  --oob-bg: #0B0B10;
  --oob-text: #F5F5F7;
  --oob-muted: #A1A1AA;
  /* the logo's colors */
  --oob-cyan: #36E9FF;
  --oob-pink: #F05BE8;
  --oob-magenta: #B20FB6;
  --oob-violet: #7B4DFF;
  --oob-blue: #3B47D6;
  --oob-teal: #13A7A3;
  --oob-glass: rgba(255, 255, 255, 0.06);
  --oob-glass-strong: rgba(255, 255, 255, 0.10);
  --oob-line: rgba(255, 255, 255, 0.12);
  --oob-gradient: linear-gradient(120deg, #36E9FF 0%, #7B4DFF 50%, #F05BE8 100%);
  --oob-button: linear-gradient(120deg, #6A3DF5 0%, #C032D6 100%);
  --oob-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI", sans-serif;
  --oob-display: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
}

/* ---------------------------------------------------------------- page */
.stApp {
  background:
    radial-gradient(42rem 42rem at 100% -8%, rgba(178, 15, 182, 0.26), transparent 62%),
    radial-gradient(38rem 38rem at -12% 28%, rgba(59, 71, 214, 0.26), transparent 62%),
    radial-gradient(34rem 34rem at 90% 78%, rgba(19, 167, 163, 0.18), transparent 62%),
    var(--oob-bg);
  background-attachment: fixed;
  color: var(--oob-text);
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; padding-bottom: 4rem; max-width: 760px; }
.stApp *:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {
  font-family: var(--oob-font);
}
.stApp h1, .stApp h2, .stApp h3,
.stApp .oob-step-num, .stApp .oob-step-title, .stApp .oob-results-title, .stApp .oob-rank,
.stApp .oob-cover, .stApp .oob-name {
  font-family: var(--oob-display); letter-spacing: -0.03em;
}
p, li { line-height: 1.5; }

/* ---------------------------------------------------------------- hero: the logo */
.oob-hero { position: relative; text-align: center; margin: -0.6rem 0 0.4rem;
             container-type: inline-size; }
.oob-logo { display: block; width: 100%; max-width: 760px; height: auto; margin: 0 auto;
            overflow: visible; }
.stApp .oob-logo text { font-family: "Montserrat", "Arial Black", sans-serif !important;
                        font-weight: 900; }
/* the tagline crosses the bubble on one line, right under the words, in the logo's colors;
   on phones one line would need ~7 px text, so it wraps below the logo instead */
.stApp .oob-hero p.oob-tagline {
               position: absolute; left: 50%; top: 63%; margin: 0; white-space: nowrap;
               transform: translateX(-50%); text-align: center; line-height: 1.3;
               color: var(--oob-cyan); font-weight: 600;
               /* Streamlit sizes markdown paragraphs too: hence the specific selector */
               font-size: 0.8rem; font-size: 1.8cqi !important;  /* ~90% of the logo */
               text-shadow: 0 0 6px rgba(11, 11, 16, 0.9), 0 0 14px rgba(54, 233, 255, 0.25); }
.stApp .oob-hero p.oob-tagline b { color: var(--oob-pink); }
@media (max-width: 640px) {
  .stApp .oob-hero p.oob-tagline { position: static; transform: none; white-space: normal;
                                   margin: 0.4rem 0 0; font-size: 0.98rem !important; }
}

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
  align-items: stretch !important;  /* every card as tall as the tallest of its row */
}
[data-testid="stRadioGroup"] > div {
  /* no explicit height: a percentage height would switch off the grid's stretching */
  box-sizing: border-box; align-self: stretch !important; height: auto !important;
  min-height: 4.9rem;  /* the same size in both questions */
  position: relative; margin: 0; padding: 0.85rem 1rem 0.9rem; border-radius: 18px;
  background: var(--oob-glass); border: 1px solid var(--oob-line);
  backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
  transition: transform 0.15s ease, border-color 0.15s ease, background 0.15s ease;
}
[data-testid="stRadioGroup"] > div:hover { transform: translateY(-2px);
                                           border-color: rgba(255, 255, 255, 0.3); }
[data-testid="stRadioGroup"] > div[data-selected="true"] {
  background: linear-gradient(140deg, rgba(54,233,255,0.14), rgba(192,50,214,0.26));
  border-color: var(--oob-cyan);
  box-shadow: 0 0 24px rgba(54, 233, 255, 0.22);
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
  /* rounded rectangles, not pills: browsers ignore clicks on the corners a large radius
     cuts away, so the whole visible button stays clickable */
  border-radius: 14px; border: 1px solid var(--oob-line); background: var(--oob-glass);
  color: var(--oob-text); font-weight: 600; transition: transform 0.12s ease;
}
.stButton button:hover, .stLinkButton a:hover {
  border-color: rgba(255, 255, 255, 0.4); color: #fff; transform: translateY(-1px);
}
.stButton button[kind="primary"], [data-testid="stBaseButton-primary"] {
  background: var(--oob-button); border: none; color: #fff; font-weight: 800;
  box-shadow: 0 0 28px rgba(54, 233, 255, 0.30), 0 10px 30px rgba(192, 50, 214, 0.30);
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
  background: linear-gradient(120deg, rgba(123,77,255,0.35), rgba(240,91,232,0.30));
  border-color: rgba(255, 255, 255, 0.25);
}

/* every control is clickable over its whole surface, text included: a hand cursor and no
   text selection (dragging a little while clicking used to select words instead) */
.stButton button, .stButton button *, .stLinkButton a, .stLinkButton a *,
[data-testid="stRadioGroup"] > div, [data-testid="stRadioGroup"] > div * {
  cursor: pointer !important; -webkit-user-select: none; user-select: none;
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
.oob-card-head { display: flex; align-items: center; gap: 0.95rem; margin-bottom: 0.7rem; }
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
.oob-path .oob-chip.oob-here { background: var(--oob-cyan); border: none; color: #0B0B10; }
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


def logo() -> str:
    """The logo as inline SVG: a soap bubble (colored rim fading to a dark center, teal glow,
    white highlights) behind "Out of the bubble" in heavy geometric capitals. Outside the
    bubble the letters are cyan with a pink outline; inside it only the outline remains, as if
    the bubble were made of glass. ``textLength`` keeps the layout identical if the web font
    has not loaded yet."""
    cx, cy, r = 784, 368, 272
    text = (
        "<text x='190' y='410' textLength='1192' lengthAdjust='spacingAndGlyphs' "
        "font-size='122' stroke='#F05BE8' stroke-width='3' paint-order='stroke' {fill}>"
        "Out of the bubble</text>"
    )
    return (
        "<svg class='oob-logo' viewBox='150 78 1270 590' aria-hidden='true' focusable='false'>"
        "<defs>"
        "<linearGradient id='oob-rim' x1='0.1' y1='0.1' x2='0.55' y2='1'>"
        "<stop offset='0%' stop-color='#B20FB6'/><stop offset='45%' stop-color='#5B2FD8'/>"
        "<stop offset='70%' stop-color='#3B47D6'/><stop offset='100%' stop-color='#13A7A3'/>"
        "</linearGradient>"
        "<radialGradient id='oob-core' cx='50%' cy='52%' r='50%'>"
        "<stop offset='0%' stop-color='#12121C' stop-opacity='0.97'/>"
        "<stop offset='62%' stop-color='#14101E' stop-opacity='0.9'/>"
        "<stop offset='100%' stop-color='#14101E' stop-opacity='0'/></radialGradient>"
        "<filter id='oob-blur-l' x='-50%' y='-50%' width='200%' height='200%'>"
        "<feGaussianBlur stdDeviation='34'/></filter>"
        "<filter id='oob-blur-s' x='-50%' y='-50%' width='200%' height='200%'>"
        "<feGaussianBlur stdDeviation='9'/></filter>"
        f"<clipPath id='oob-inside'><circle cx='{cx}' cy='{cy}' r='{r}'/></clipPath>"
        "<mask id='oob-outside' maskUnits='userSpaceOnUse' x='0' y='0' width='1568' height='736'>"
        f"<rect x='0' y='0' width='1568' height='736' fill='#fff'/>"
        f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='#000'/></mask></defs>"
        # teal glow around the bubble
        f"<circle cx='{cx}' cy='{cy}' r='{r + 14}' fill='#13A7A3' opacity='0.30' "
        "filter='url(#oob-blur-l)'/>"
        # the film: colored rim fading to a dark center, thin bright edge
        f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='url(#oob-rim)'/>"
        f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='url(#oob-core)'/>"
        f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='none' stroke='#ffffff' "
        "stroke-opacity='0.25' stroke-width='2'/>"
        # highlights
        "<circle cx='680' cy='243' r='34' fill='#fff' opacity='0.95' filter='url(#oob-blur-s)'/>"
        "<circle cx='757' cy='216' r='11' fill='#fff' opacity='0.55' filter='url(#oob-blur-s)'/>"
        "<circle cx='900' cy='575' r='22' fill='#fff' opacity='0.35' filter='url(#oob-blur-s)'/>"
        # the words: solid outside the bubble, outline only inside it
        "<g mask='url(#oob-outside)'>" + text.format(fill="fill='#36E9FF'") + "</g>"
        "<g clip-path='url(#oob-inside)'>" + text.format(fill="fill='none'") + "</g>"
        "</svg>"
    )


TAGLINE = (
    "Lesser-known artists connected to what you love, and <b>why</b> each one is suggested. "
    "No account needed."
)


def bubble_title() -> str:
    """Hero: the logo (announced to screen readers as a heading) with the tagline inside the
    bubble."""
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
    start, end = COVER_GRADIENTS[artist_id % len(COVER_GRADIENTS)]
    return (
        f"<div class='oob-cover' aria-hidden='true' "
        f"style='background: linear-gradient(135deg, {start}, {end})'>"
        f"{escape(initials(name))}</div>"
    )


def card_head(rank: int | None, artist_id: int, name: str, meta: str) -> str:
    rank_html = f"<div class='oob-rank'>{rank}</div>" if rank is not None else ""
    return (
        f"<div class='oob-card-head'>{rank_html}{cover(artist_id, name)}"
        f"<div><div class='oob-name'>{escape(name)}</div>"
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
