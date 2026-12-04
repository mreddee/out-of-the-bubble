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
.oob-blobs span:nth-child(1) { left: 8%; top: 10%; width: 30%; --c: #9DD27A;
  animation-delay: 0s; }
.oob-blobs span:nth-child(2) { left: 30%; top: 40%; width: 26%; --c: #6E8BFF;
  animation-delay: -3s; }
.oob-blobs span:nth-child(3) { left: 52%; top: -6%; width: 30%; --c: #FFC27A;
  animation-delay: -6s; }
.oob-blobs span:nth-child(4) { left: 70%; top: 34%; width: 28%; --c: #5A3FD6;
  animation-delay: -2s; }
.oob-blobs span:nth-child(5) { left: 84%; top: -2%; width: 20%; --c: #9DD27A;
  animation-delay: -5s; }
.oob-blobs span:nth-child(6) { left: 20%; top: -14%; width: 18%; --c: #E8F5C8;
  animation-delay: -7s; }
.oob-blobs span:nth-child(7) { left: 58%; top: 52%; width: 20%; --c: #4C5FE8;
  animation-delay: -4s; }
.oob-blobs span:nth-child(8) { left: -2%; top: 52%; width: 22%; --c: #FFB870;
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
.oob-title-big { font-size: clamp(4.4rem, 22vw, 8.6rem); margin-top: -0.04em; }
/* the O of "Out": a black bubble, same outline and glow, caught while popping */
.oob-pop { height: 0.78em; width: 0.62em; overflow: visible; margin-right: 0.03em;
           transform: skewX(-9deg); flex: 0 0 auto;
           filter: drop-shadow(0 0 2px #E4E8FF)
                   drop-shadow(0 0 5px rgba(200, 190, 255, 0.95))
                   drop-shadow(0 0 12px rgba(140, 110, 255, 0.9))
                   drop-shadow(0 0 26px rgba(90, 110, 255, 0.6)); }
.oob-pop .ring { transform-box: view-box; transform-origin: 40px 52px;
                 animation: oob-burst-ring 2.8s ease-in-out infinite; }
.oob-pop .drops { transform-box: view-box; transform-origin: 40px 52px;
                  animation: oob-burst 2.8s ease-out infinite; }
@keyframes oob-burst-ring {
  0%, 100% { transform: scale(1); }
  12% { transform: scale(1.07); }
  30% { transform: scale(0.98); }
}
@keyframes oob-burst {
  0% { transform: scale(0.7); opacity: 0; }
  10% { opacity: 1; }
  100% { transform: scale(1.35); opacity: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .oob-pop .drops, .oob-pop .ring, .oob-blobs span { animation: none; }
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
    """The O of "Out": a black bubble bursting in every direction. The oval ring (as tall as
    the condensed capitals) is torn into uneven fragments pushed outwards, while droplets and
    short streaks fly out radially; outline and glow come from CSS, as for the letters."""
    drops = "".join(
        f"<circle cx='{x}' cy='{y}' r='{r}' fill='#0B0B10'/>"
        for x, y, r in (
            (84.3, 64.1, 4.6),
            (73.4, 99.6, 3.2),
            (45.7, 121.6, 2.4),
            (17.4, 102.2, 4.6),
            (-5.6, 78.0, 3.2),
            (-13.4, 37.4, 2.4),
            (9.7, 8.9, 4.6),
            (34.8, -11.6, 3.2),
            (67.3, -8.6, 2.4),
            (81.3, 28.4, 4.6),
        )
    )
    streaks = "".join(
        f"<line x1='{a}' y1='{b}' x2='{c}' y2='{d}' stroke='#0B0B10' stroke-width='4' "
        f"stroke-linecap='round'/>"
        for a, b, c, d in (
            (71.7, 75.5, 77.8, 80.0),
            (49.5, 97.4, 51.3, 106.1),
            (21.7, 92.7, 18.2, 100.5),
            (4.6, 64.2, -2.2, 66.5),
            (8.3, 28.5, 2.2, 24.0),
            (30.5, 6.6, 28.7, -2.1),
            (58.3, 11.3, 61.8, 3.5),
            (75.4, 39.8, 82.2, 37.5),
        )
    )
    return (
        "<svg class='oob-pop' viewBox='0 0 80 100' aria-hidden='true' focusable='false'>"
        # six fragments of different lengths, each pushed outwards by a different amount
        "<g class='ring' fill='none' stroke='#0B0B10' stroke-width='17' stroke-linecap='butt'>"
        + "".join(
            f"<path d='M {x1} {y1} A 27 38 0 0 1 {x2} {y2}' transform='translate({dx} {dy})'/>"
            for x1, y1, x2, y2, dx, dy in (
                (42.82, 14.21, 64.67, 36.54, 2.35, -4.55),
                (66.41, 44.1, 60.68, 76.43, 6.79, 2.38),
                (56.62, 81.94, 36.24, 89.63, 0.78, 4.08),
                (30.77, 87.71, 13.8, 61.19, -5.95, 7.53),
                (13.02, 53.33, 21.24, 24.67, -4.64, -2.64),
                (25.69, 19.77, 39.06, 14.02, -1.75, -8.08),
            )
        )
        + "</g>"
        f"<g class='drops'>{streaks}{drops}</g></svg>"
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
