"""Out of the Bubble — Streamlit UI (screens 1 and 2 of the MVP).

All logic lives in ``app.core`` (pure, tested); this file only renders and keeps session state.
Data: the public Hugging Face dataset (``HF_DATASET_REPO``), or a local folder in
``OOB_DATA_DIR``. Feedback: Neon Postgres (``DATABASE_URL``), tied to a random session id.

Run locally::

    uv run --env-file .env --extra app streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # `app` importable on the Cloud

from app.core.data import ServingData  # noqa: E402
from app.core.recommend import TIERS, ArtistInfo, Suggestion, explain, recommend  # noqa: E402
from app.db import Feedback, new_session_id, save_feedback  # noqa: E402

DEFAULT_REPO = "Eddeee/out-of-the-bubble-data"
DISTANCES = {
    "near": ("Near", "same sound world"),
    "sideways": ("Sideways", "neighbouring genres"),
    "far": ("Far", "surprise me, with a thread"),
}
TIER_LABELS = {
    "less_known": ("Less known", "200–999 listeners"),
    "niche": ("Niche", "50–199 listeners"),
    "hidden_gems": ("Hidden gems", "20–49 listeners"),
}
FEEDBACK = {"like": "👍 Like", "not_for_me": "👎 Not for me", "already_knew": "🙃 Already knew it"}
MIN_SEEDS, MAX_SEEDS = 3, 5

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stButton button { font-family: 'Inter', sans-serif; }
h1, h2, h3, .oob-title { font-family: 'Space Grotesk', sans-serif !important;
                          letter-spacing: -0.01em; }
.oob-accent { color: #F2B04A; }
.oob-muted { color: #9a9a9a; font-size: 0.9rem; }
.oob-path { font-size: 0.92rem; margin: 0.2rem 0 0.1rem 0; }
.oob-path b { color: #F2B04A; font-weight: 600; }
.oob-chip { display: inline-block; padding: 0.1rem 0.55rem; margin: 0 0.3rem 0.3rem 0;
            border: 1px solid #F2B04A55; border-radius: 999px; font-size: 0.85rem; }
</style>
"""


def secret(name: str) -> str | None:
    """Streamlit secrets on the Cloud, environment variables locally."""
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except FileNotFoundError:
        pass
    return os.environ.get(name)


@st.cache_resource(show_spinner="Loading the artist map (first visit only)…")
def load_data() -> ServingData:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", force=True)
    local = os.environ.get("OOB_DATA_DIR")
    if local:
        return ServingData.from_folder(Path(local), snapshot=f"local:{Path(local).name}")
    return ServingData.from_hub(secret("HF_DATASET_REPO") or DEFAULT_REPO)


def label(a: ArtistInfo) -> str:
    extra = f" ({a.disambiguation})" if a.disambiguation else ""
    return f"{a.name}{extra}"


def meta_line(a: ArtistInfo) -> str:
    parts = [a.top_genre, a.country, f"~{a.listeners:,} listeners on ListenBrainz"]
    return " · ".join(p for p in parts if p)


def listen_links(a: ArtistInfo) -> dict[str, str]:
    q = quote_plus(a.name)
    return {
        "Spotify": f"https://open.spotify.com/search/{quote_plus(a.name)}",
        "YouTube": f"https://www.youtube.com/results?search_query={q}",
        "Bandcamp": f"https://bandcamp.com/search?q={q}&item_type=b",
        "MusicBrainz": f"https://musicbrainz.org/artist/{a.mbid}",
    }


def init_state() -> None:
    st.session_state.setdefault("session_id", new_session_id())
    st.session_state.setdefault("seeds", [])
    st.session_state.setdefault("results", None)  # dict: title, seeds, distance, tier, items
    st.session_state.setdefault("feedback", {})  # artist_id -> value
    st.session_state.setdefault("shown", set())


# --------------------------------------------------------------------------- screen 1


def screen_questions(data: ServingData) -> None:
    st.markdown(
        "<h1 class='oob-title'>Out of the <span class='oob-accent'>Bubble</span></h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "Find lesser-known artists connected to what you love — and see *why* each one is "
        "suggested. No account needed."
    )

    st.subheader(f"1. Pick {MIN_SEEDS}–{MAX_SEEDS} artists you love")
    seeds: list[int] = st.session_state.seeds
    if seeds:
        cols = st.columns(len(seeds))
        for col, a in zip(cols, list(seeds), strict=True):
            if col.button(f"✕ {data.artists[a].name}", key=f"rm{a}", use_container_width=True):
                seeds.remove(a)
                st.rerun()
    if len(seeds) < MAX_SEEDS:
        query = st.text_input(
            "Search an artist", placeholder="e.g. Bob Dylan, Queen, Lucio Dalla", key="query"
        )
        for a in data.search(query, limit=6):
            if a.artist_id in seeds:
                continue
            hint = " · ".join(p for p in (a.top_genre, a.country) if p)
            if st.button(
                f"＋ {label(a)}" + (f" — {hint}" if hint else ""), key=f"add{a.artist_id}"
            ):
                seeds.append(a.artist_id)
                st.rerun()

    st.subheader("2. How far do you want to go?")
    distance = st.radio(
        "Distance",
        list(DISTANCES),
        format_func=lambda d: f"{DISTANCES[d][0]} — {DISTANCES[d][1]}",
        label_visibility="collapsed",
        key="distance",
    )
    st.subheader("3. How unknown should they be?")
    tier = st.radio(
        "Popularity",
        list(TIERS),
        format_func=lambda t: f"{TIER_LABELS[t][0]} — {TIER_LABELS[t][1]}",
        label_visibility="collapsed",
        key="tier",
    )

    ready = MIN_SEEDS <= len(seeds) <= MAX_SEEDS
    if st.button("Show me 8 artists", type="primary", disabled=not ready):
        run(data, list(seeds), distance, tier, title="Your 8 artists")
        st.rerun()
    if not ready:
        st.caption(f"Pick at least {MIN_SEEDS} artists to continue.")


# --------------------------------------------------------------------------- screen 2


def run(data: ServingData, seeds: list[int], distance: str, tier: str, title: str) -> None:
    exclude = set(st.session_state.shown) | set(st.session_state.seeds)
    items = recommend(
        seeds,
        distance,
        tier,
        data.neighbors_of,
        data.artists,
        exclude=exclude,
        related=data.related,
    )
    st.session_state.shown |= {s.artist_id for s in items}
    st.session_state.results = {
        "title": title,
        "seeds": seeds,
        "distance": distance,
        "tier": tier,
        "items": items,
    }


def record(data: ServingData, s: Suggestion, position: int, value: str) -> None:
    st.session_state.feedback[s.artist_id] = value
    url = secret("DATABASE_URL")
    if not url:
        st.toast("Feedback noted (not stored: no database configured).")
        return
    r = st.session_state.results
    try:
        save_feedback(
            url,
            Feedback(
                session_id=st.session_state.session_id,
                artist_mbid=data.artists[s.artist_id].mbid,
                feedback=value,
                distance=r["distance"],
                tier=r["tier"],
                position=position,
                data_snapshot=data.snapshot,
            ),
        )
        st.toast("Thanks — feedback saved.")
    except Exception:  # noqa: BLE001 - feedback must never break the page
        st.toast("Could not save the feedback right now.")


def screen_results(data: ServingData) -> None:
    r = st.session_state.results
    if st.button("← Change my answers"):
        st.session_state.results = None
        st.rerun()
    d_label = DISTANCES[r["distance"]][0]
    t_label = TIER_LABELS[r["tier"]][0]
    st.markdown(f"<h2 class='oob-title'>{r['title']}</h2>", unsafe_allow_html=True)
    seeds_html = "".join(
        f"<span class='oob-chip'>{data.artists[a].name}</span>" for a in r["seeds"]
    )
    st.markdown(
        f"{seeds_html}<br><span class='oob-muted'>{d_label} · {t_label}</span>",
        unsafe_allow_html=True,
    )
    if not r["items"]:
        st.info(
            "No artist matches these answers. Try another distance or tier, or different seeds."
        )
        return

    for position, s in enumerate(r["items"], start=1):
        a = data.artists[s.artist_id]
        path, text = explain(s, r["seeds"], data.artists, data.neighbors_of)
        with st.container(border=True):
            st.markdown(f"### {a.name}")
            st.markdown(f"<div class='oob-muted'>{meta_line(a)}</div>", unsafe_allow_html=True)
            chain = " → ".join(
                f"<b>{data.artists[x].name}</b>" if x == s.artist_id else data.artists[x].name
                for x in path
            )
            st.markdown(f"<div class='oob-path'>{chain}</div>", unsafe_allow_html=True)
            st.caption(text)
            link_cols = st.columns(4)
            for col, (name, url) in zip(link_cols, listen_links(a).items(), strict=True):
                col.link_button(name, url, use_container_width=True)
            chosen = st.session_state.feedback.get(s.artist_id)
            fb_cols = st.columns([1, 1, 1.3, 1.3])
            for col, (value, text_label) in zip(fb_cols, FEEDBACK.items(), strict=False):
                if col.button(
                    text_label,
                    key=f"fb{value}{s.artist_id}",
                    type="primary" if chosen == value else "secondary",
                    use_container_width=True,
                ):
                    record(data, s, position, value)
                    st.rerun()
            if fb_cols[3].button(
                "More like this", key=f"more{s.artist_id}", use_container_width=True
            ):
                run(data, [s.artist_id], r["distance"], r["tier"], title=f"More like {a.name}")
                st.rerun()

    st.divider()
    st.caption(
        "Listening data: ListenBrainz (CC0). Artist data: MusicBrainz (CC0); genres from "
        "MusicBrainz tags (CC BY-NC-SA 3.0). We store only anonymous feedback tied to a random "
        "session id — no account, no IP address."
    )


def main() -> None:
    st.set_page_config(page_title="Out of the Bubble", page_icon="🫧", layout="centered")
    st.markdown(CSS, unsafe_allow_html=True)
    init_state()
    data = load_data()
    if st.session_state.results is None:
        screen_questions(data)
    else:
        screen_results(data)


main()
