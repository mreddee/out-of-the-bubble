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
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Barlow+Condensed:ital,wght@1,900&display=swap');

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
/* Recap-style title on the page itself: black heavy condensed italic capitals, slightly
   out of focus, inside a soft lilac-to-violet halo. */
.oob-hero { position: relative; isolation: isolate; text-align: center;
             margin: 0.6rem 0 1.4rem; padding: 1.2rem 0; }
/* soft round color blobs behind the title, like out-of-focus bubbles; the group fades out
   towards its edges so there is no visible box */
.oob-blobs { position: absolute; inset: -12% -6%; z-index: -1; pointer-events: none;
  -webkit-mask-image: radial-gradient(ellipse 52% 56% at 50% 50%, #000 38%, transparent 100%);
          mask-image: radial-gradient(ellipse 52% 56% at 50% 50%, #000 38%, transparent 100%); }
.oob-blobs span { position: absolute; aspect-ratio: 1; border-radius: 50%; opacity: 0.9;
  filter: blur(5px); animation: oob-drift 14s ease-in-out infinite alternate;
  background: radial-gradient(circle at 36% 32%, #ffffffaa 0, var(--c) 38%, var(--c) 58%,
    transparent 70%); }
@keyframes oob-drift {
  0% { transform: translate(0, 0) scale(1); }
  50% { transform: translate(4%, -6%) scale(1.06); }
  100% { transform: translate(-3%, 4%) scale(0.97); }
}
.oob-blobs span:nth-child(1) { left: 8%; top: 10%; width: 30%; --c: var(--oob-pink);
  animation-delay: 0s; }
.oob-blobs span:nth-child(2) { left: 30%; top: 40%; width: 26%; --c: #BF5AF2;
  animation-delay: -3s; }
.oob-blobs span:nth-child(3) { left: 52%; top: -6%; width: 30%; --c: var(--oob-orange);
  animation-delay: -6s; }
.oob-blobs span:nth-child(4) { left: 70%; top: 34%; width: 28%; --c: #7B5CFF;
  animation-delay: -2s; }
.oob-blobs span:nth-child(5) { left: 84%; top: -2%; width: 20%; --c: var(--oob-pink);
  animation-delay: -5s; }
.oob-blobs span:nth-child(6) { left: 20%; top: -14%; width: 18%; --c: #FF6482;
  animation-delay: -7s; }
.oob-blobs span:nth-child(7) { left: 58%; top: 52%; width: 20%; --c: #5E5CE6;
  animation-delay: -4s; }
.oob-blobs span:nth-child(8) { left: -2%; top: 52%; width: 22%; --c: var(--oob-orange);
  animation-delay: -1s; }
.oob-title-line {
  display: flex; align-items: center; justify-content: center;
  font-family: "Barlow Condensed", "Arial Narrow", sans-serif !important;
  font-style: italic; font-weight: 900; text-transform: uppercase; line-height: 0.86;
  letter-spacing: -0.015em; color: #0B0B10;
  text-shadow: 0 0 2px #E4E8FF, 0 0 5px rgba(200, 190, 255, 0.95),
               0 0 12px rgba(140, 110, 255, 0.9), 0 0 26px rgba(90, 110, 255, 0.7),
               0 0 48px rgba(123, 92, 255, 0.45);
  filter: blur(0.6px);
}
.oob-title-line * { font-family: inherit !important; }
.oob-title-small { font-size: clamp(2.6rem, 11vw, 4.6rem); }
.oob-title-big { font-size: clamp(3.3rem, 16vw, 6.4rem); margin-top: -0.02em; }
/* the O of "Out": a black bubble, same outline and glow, caught while popping */
.oob-pop { height: 0.78em; width: 0.62em; overflow: visible; margin-right: 0.03em;
           transform: skewX(-9deg); flex: 0 0 auto;
           filter: drop-shadow(0 0 6px rgba(170, 150, 255, 0.45)); }
/* the life of a soap bubble, ~5 s loop: whole and wobbling, a hole opens at the lower right
   (spray of tiny bubbles and mist), the film collapses like a dome and vanishes, it forms
   again */
.oob-pop .bubble { transform-box: view-box; transform-origin: 40px 92px;
                   animation: oob-bubble 5s ease-in-out infinite; }
.oob-pop .splash { transform-box: view-box; transform-origin: 66px 78px; opacity: 0;
                   animation: oob-splash 5s ease-out infinite; }
.oob-pop .mist { opacity: 0; animation: oob-mist 5s ease-out infinite; }
@keyframes oob-bubble {
  0% { opacity: 0; transform: scale(0.55); }
  10% { opacity: 1; transform: scale(1); }
  30% { transform: scale(1.02, 0.98); }
  45% { transform: scale(0.98, 1.02); }
  56% { opacity: 1; transform: scale(1); }
  64% { opacity: 0.85; transform: translateY(4px) scale(1.04, 0.72); }
  74% { opacity: 0; transform: translateY(10px) scale(1.1, 0.35); }
  100% { opacity: 0; transform: scale(0.55); }
}
@keyframes oob-splash {
  0%, 55% { opacity: 0; transform: scale(0.25); }
  58% { opacity: 1; transform: scale(0.6); }
  70% { opacity: 0.9; }
  84% { opacity: 0; transform: scale(1.25); }
  100% { opacity: 0; transform: scale(1.25); }
}
@keyframes oob-mist {
  0%, 56% { opacity: 0; }
  64% { opacity: 0.75; }
  88%, 100% { opacity: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .oob-pop .bubble, .oob-pop .splash, .oob-pop .mist, .oob-blobs span { animation: none; }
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


def popping_o() -> str:
    """The O of "Out" as a soap bubble going through its life in a loop (CSS animates it):
    a clear film with iridescent rim and white crescent highlights, a hole opening at the
    lower right with a spray of tiny bubbles and mist, the film collapsing like a dome, and
    the bubble forming again. Without motion it stays whole."""
    tiny = "".join(
        f"<circle cx='{x}' cy='{y}' r='{r}' fill='rgba(255,255,255,0.18)' "
        f"stroke='#F4F0FF' stroke-opacity='1' stroke-width='0.8'/>"
        f"<circle cx='{x - r * 0.35:.2f}' cy='{y - r * 0.35:.2f}' r='{r * 0.3:.2f}' fill='#fff'/>"
        for x, y, r in (
            (76.0, 78.0, 2.6),
            (80.5, 86.0, 1.7),
            (83.0, 93.3, 1.1),
            (69.0, 89.4, 2.0),
            (66.0, 87.0, 2.6),
            (57.1, 91.0, 1.7),
            (49.0, 93.3, 1.1),
            (53.4, 80.7, 2.0),
            (56.0, 78.0, 2.6),
            (51.5, 70.0, 1.7),
            (49.0, 62.7, 1.1),
            (63.0, 66.6, 2.0),
            (66.0, 69.0, 2.6),
            (74.9, 65.0, 1.7),
            (83.0, 62.7, 1.1),
            (78.6, 75.3, 2.0),
        )
    )
    sparkles = "".join(
        f"<circle cx='{x}' cy='{y}' r='{r}' fill='#fff' opacity='0.8'/>"
        for x, y, r in (
            (82.0, 78.0, 3.4),
            (89.0, 88.4, 2.3),
            (93.6, 97.7, 1.5),
            (73.9, 94.6, 2.8),
            (71.4, 103.9, 1.9),
            (61.1, 90.9, 3.4),
            (53.0, 97.1, 2.3),
            (35.5, 94.2, 1.5),
            (46.3, 84.1, 2.8),
            (35.3, 74.3, 1.9),
            (51.0, 73.3, 3.4),
            (48.6, 61.6, 2.3),
            (48.0, 51.5, 1.5),
            (65.3, 60.2, 2.8),
            (71.4, 52.1, 1.9),
            (75.9, 67.3, 3.4),
            (85.9, 63.8, 2.3),
            (101.2, 71.6, 1.5),
        )
    )
    return (
        "<svg class='oob-pop' viewBox='0 0 80 100' aria-hidden='true' focusable='false'><defs>"
        "<radialGradient id='oob-o-film' cx='50%' cy='50%' r='50%'>"
        "<stop offset='0%' stop-color='#ffffff' stop-opacity='0.02'/>"
        "<stop offset='70%' stop-color='#C9B6FF' stop-opacity='0.08'/>"
        "<stop offset='92%' stop-color='#ffffff' stop-opacity='0.30'/>"
        "<stop offset='100%' stop-color='#ffffff' stop-opacity='0.55'/></radialGradient>"
        "<linearGradient id='oob-o-iris' x1='0' y1='0' x2='1' y2='1'>"
        "<stop offset='0%' stop-color='#FF7AC8'/><stop offset='22%' stop-color='#B36BFF'/>"
        "<stop offset='45%' stop-color='#5AA8FF'/><stop offset='62%' stop-color='#FFE27A'/>"
        "<stop offset='80%' stop-color='#FF6FA8'/><stop offset='100%' stop-color='#8F7BFF'/>"
        "</linearGradient>"
        "<filter id='oob-o-soft' x='-30%' y='-30%' width='160%' height='160%'>"
        "<feGaussianBlur stdDeviation='1.6'/></filter>"
        "<filter id='oob-o-mist' x='-50%' y='-50%' width='200%' height='200%'>"
        "<feGaussianBlur stdDeviation='5'/></filter></defs>"
        "<g class='bubble'>"
        "<ellipse cx='40' cy='52' rx='30' ry='40' fill='url(#oob-o-film)'/>"
        # iridescent bands along the rim, softly blurred
        "<ellipse cx='40' cy='52' rx='27.5' ry='37.5' fill='none' stroke='url(#oob-o-iris)' "
        "stroke-width='6' opacity='0.85' filter='url(#oob-o-soft)'/>"
        "<ellipse cx='40' cy='52' rx='30' ry='40' fill='none' stroke='#ffffff' "
        "stroke-opacity='0.55' stroke-width='1'/>"
        # white crescents of reflected light (upper left, lower right)
        "<g fill='none' stroke='#fff' stroke-linecap='round' filter='url(#oob-o-soft)'>"
        "<path d='M 17 40 A 25 34 0 0 1 36 18' stroke-width='4' opacity='0.85'/>"
        "<path d='M 62 66 A 25 34 0 0 1 44 87' stroke-width='3' opacity='0.55'/></g>"
        "<ellipse cx='26' cy='28' rx='3.2' ry='1.8' fill='#fff' transform='rotate(-40 26 28)'/>"
        f"{sparkles}</g>"
        "<ellipse class='mist' cx='70' cy='82' rx='16' ry='12' fill='#EDE6FF' "
        "filter='url(#oob-o-mist)'/>"
        f"<g class='splash'>{tiny}</g></svg>"
    )


def bubble_title(rest: str = "ut of the", word: str = "Bubble") -> str:
    """Hero banner: a popping-bubble O + ``rest`` on the first line, ``word`` big below."""
    return (
        f"<div class='oob-hero' role='heading' aria-level='1' "
        f"aria-label='O{escape(rest)} {escape(word)}'>"
        "<div class='oob-blobs' aria-hidden='true'>" + "<span></span>" * 8 + "</div>"
        f"<div class='oob-title-line oob-title-small' aria-hidden='true'>{popping_o()}"
        f"<span>{escape(rest)}</span></div>"
        f"<div class='oob-title-line oob-title-big' aria-hidden='true'>{escape(word)}</div>"
        "</div>"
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
