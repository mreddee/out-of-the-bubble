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
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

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
/* the O of "Out": a bubble caught while popping */
.oob-pop { width: 1.02em; height: 1.02em; overflow: visible; margin-right: 0.01em;
           transform: translateY(0.02em); }
.oob-pop .ring { transform-box: fill-box; transform-origin: center;
                 animation: oob-ring 3.2s ease-in-out infinite; }
.oob-pop .spray { transform-box: view-box; transform-origin: 72px 30px;
                  animation: oob-spray 3.2s ease-out infinite; }
@keyframes oob-ring {
  0%, 100% { transform: scale(1) rotate(0deg); }
  50% { transform: scale(1.04) rotate(8deg); }
}
@keyframes oob-spray {
  0% { transform: scale(0.82); opacity: 0.2; }
  35% { opacity: 1; }
  100% { transform: scale(1.18); opacity: 0; }
}
/* "Bubble" drawn by bubbles: one SVG, one small soap bubble per dot of each letter */
.oob-word { display: block; width: min(100%, 560px); height: auto; margin: 0 auto;
            overflow: visible; }
.oob-dot { transform-box: fill-box; transform-origin: center;
           animation: oob-breathe 3.6s ease-in-out infinite; }
@keyframes oob-breathe {
  0%, 100% { transform: translateY(0) scale(1); }
  50% { transform: translateY(-1.6px) scale(1.12); }
}
@media (prefers-reduced-motion: reduce) {
  .oob-dot, .oob-pop .ring, .oob-pop .spray { animation: none; }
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


# 5x7 dot-matrix glyphs ("#" = a bubble); lowercase letters sit on the same baseline.
GLYPHS = {
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "u": (".....", ".....", "#...#", "#...#", "#...#", "#..##", ".##.#"),
    "b": ("#....", "#....", "#.##.", "##..#", "#...#", "#...#", "####."),
    "l": ("##.", ".#.", ".#.", ".#.", ".#.", ".#.", "###"),
    "e": (".....", ".....", ".###.", "#...#", "#####", "#....", ".###."),
}
# Rim colors of the bubbles, left to right (pink -> orange -> violet -> blue).
BUBBLE_HUES = ("#FF2D55", "#FF6B3D", "#FF9F0A", "#BF5AF2", "#7B5CFF", "#0A84FF", "#64D2FF")
CELL = 10  # SVG units between two dots


def _jitter(*key: int) -> float:
    """Deterministic pseudo-random number in [-1, 1] (same title on every render)."""
    h = 2166136261
    for k in key:
        h = ((h ^ (k & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    return (h % 2001) / 1000 - 1


def bubble_dots(word: str = "Bubble") -> list[tuple[float, float, float, int]]:
    """Centers, radius and hue index of the bubbles that draw ``word`` (letters in GLYPHS)."""
    dots, x0 = [], 0
    total = sum(len(GLYPHS[ch][0]) + 1 for ch in word) - 1
    for i, ch in enumerate(word):
        glyph = GLYPHS[ch]
        for row, line in enumerate(glyph):
            for col, cell in enumerate(line):
                if cell != "#":
                    continue
                x, y = x0 + col, row
                cx = (x + 0.5) * CELL + 0.6 * _jitter(i, row, col, 1)
                cy = (y + 0.5) * CELL + 0.6 * _jitter(i, row, col, 2)
                r = CELL * (0.56 + 0.07 * _jitter(i, row, col, 3))
                hue = min(len(BUBBLE_HUES) - 1, x * len(BUBBLE_HUES) // total)
                dots.append((round(cx, 2), round(cy, 2), round(r, 2), hue))
        x0 += len(glyph[0]) + 1
    return dots


def bubble_word(word: str = "Bubble") -> str:
    """SVG of ``word`` written with small soap bubbles that breathe in a left-to-right wave."""
    dots = bubble_dots(word)
    width = max(cx + r for cx, _, r, _ in dots) + 4
    height = 7 * CELL + 4
    defs = "".join(
        f"<radialGradient id='oob-film{i}' cx='50%' cy='50%' r='50%'>"
        f"<stop offset='0%' stop-color='{c}' stop-opacity='0.05'/>"
        f"<stop offset='62%' stop-color='{c}' stop-opacity='0.30'/>"
        f"<stop offset='88%' stop-color='{c}' stop-opacity='0.95'/>"
        f"<stop offset='100%' stop-color='#ffffff' stop-opacity='0.9'/></radialGradient>"
        for i, c in enumerate(BUBBLE_HUES)
    )
    bubbles = "".join(
        f"<g class='oob-dot' style='animation-delay:{-3.6 + cx / width * 1.8:.2f}s'>"
        f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='url(#oob-film{hue})' "
        f"stroke='rgba(255,255,255,0.35)' stroke-width='0.5'/>"
        f"<circle cx='{cx - r * 0.38:.2f}' cy='{cy - r * 0.38:.2f}' r='{r * 0.24:.2f}' "
        f"fill='#fff' opacity='0.85'/></g>"
        for cx, cy, r, hue in dots
    )
    return (
        f"<svg class='oob-word' viewBox='-2 -2 {width:.0f} {height}' aria-hidden='true' "
        f"focusable='false'><defs>{defs}</defs>{bubbles}</svg>"
    )


def popping_o() -> str:
    """The O of "Out" as a soap bubble that is popping.

    A translucent film with a thin iridescent rim, torn open at the upper right (a
    56-degree gap), with streaks and droplets flying out of the tear.
    """
    streaks = "".join(
        f"<line x1='{a}' y1='{b}' x2='{c}' y2='{d}' stroke='#fff' stroke-width='3.2' "
        f"stroke-linecap='round' opacity='0.9'/>"
        for a, b, c, d in (
            (78.9, 15.0, 85.1, 7.1),
            (89.4, 21.2, 99.6, 13.2),
            (92.9, 32.9, 103.0, 28.4),
        )
    )
    droplets = "".join(
        f"<circle cx='{x}' cy='{y}' r='{r}' fill='{c}'/>"
        for x, y, r, c in (
            (75.4, 4.3, 3.0, "#FF9F0A"),
            (100.4, 3.4, 3.6, "#FF2D55"),
            (111.5, 16.5, 2.4, "#FFD60A"),
            (106.3, 38.0, 3.2, "#BF5AF2"),
            (118.0, 6.1, 2.0, "#64D2FF"),
        )
    )
    return (
        "<svg class='oob-pop' viewBox='0 0 100 100' aria-hidden='true' focusable='false'>"
        "<defs><linearGradient id='oob-pop-rim' x1='0' y1='1' x2='1' y2='0'>"
        "<stop offset='0%' stop-color='#0A84FF'/><stop offset='35%' stop-color='#BF5AF2'/>"
        "<stop offset='70%' stop-color='#FF2D55'/><stop offset='100%' stop-color='#FF9F0A'/>"
        "</linearGradient><radialGradient id='oob-pop-film' cx='50%' cy='50%' r='50%'>"
        "<stop offset='55%' stop-color='#BF5AF2' stop-opacity='0.04'/>"
        "<stop offset='100%' stop-color='#FF2D55' stop-opacity='0.38'/></radialGradient></defs>"
        "<g class='ring'>"
        "<circle cx='50' cy='52' r='38' fill='url(#oob-pop-film)'/>"
        "<circle cx='50' cy='52' r='38' fill='none' stroke='url(#oob-pop-rim)' "
        "stroke-width='8' stroke-linecap='round' stroke-dasharray='201.6 37.1' "
        "transform='rotate(-10.0 50 52)'/>"
        "<ellipse cx='35' cy='37' rx='8' ry='5' fill='#fff' opacity='0.85' "
        "transform='rotate(-35 35 37)'/></g>"
        f"<g class='spray'>{streaks}{droplets}</g></svg>"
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
