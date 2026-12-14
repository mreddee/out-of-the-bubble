"""Out of the Bubble — Streamlit UI (screens 1 and 2 of the MVP).

All logic lives in ``app.core`` (pure, tested); this file only renders and keeps session state.
Data: the public Hugging Face dataset (``HF_DATASET_REPO``), or a local folder in
``OOB_DATA_DIR``. Feedback: Neon Postgres (``DATABASE_URL``), tied to a random session id.

Run locally::

    uv run --env-file .env --extra app streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import gc
import logging
import os
import sys
import threading
from html import escape
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # `app` importable on the Cloud

# Our modules, dependencies first (data imports ArtistInfo from recommend).
APP_MODULES = ("app.core.recommend", "app.core.bridges", "app.core.data", "app.theme", "app.db")


def _reload_changed_modules(record_only: bool = False) -> None:
    """After a code update Streamlit Cloud re-runs this script but keeps the modules it
    imported before: the new script called ``theme.genre_label`` on the old ``theme``
    (AttributeError, 12/12/2026). If any of our files changed since it was imported, reload
    them all, in dependency order, so classes and functions match the files again."""
    import importlib

    loaded = [sys.modules[name] for name in APP_MODULES if name in sys.modules]

    def changed(module) -> bool:
        path = getattr(module, "__file__", None)
        return bool(path) and os.path.getmtime(path) != getattr(module, "_oob_mtime", None)

    # before the imports, a module already loaded comes from an earlier run: reload it if its
    # file changed, or if it carries no mark (loaded by code older than this function)
    if not record_only and any(changed(m) for m in loaded):
        for module in loaded:
            importlib.reload(module)
    for module in loaded:
        module._oob_mtime = os.path.getmtime(module.__file__)


_reload_changed_modules()

from app import theme  # noqa: E402
from app.core.data import ServingData  # noqa: E402
from app.core.recommend import (  # noqa: E402
    TIERS,
    ArtistInfo,
    Suggestion,
    alternatives,
    explain,
    near_reason,
    recommend,
    refill,
    stepping_stones,
)
from app.db import Feedback, new_session_id, save_feedback  # noqa: E402

_reload_changed_modules(record_only=True)  # marks when each module was loaded

DEFAULT_REPO = "Eddeee/out-of-the-bubble-data"
# The model only measures shared audiences (NPMI of co-listening), not sound or genre: the
# captions say so, they never promise a "similar sound".
DISTANCES = {
    "near": ("Near", "played by the same fans"),
    "sideways": ("Sideways", "via an artist their fans love"),
    "far": ("Far", "a longer chain of fans"),
}
TIER_LABELS = {
    # no listener counts: ours come from ListenBrainz users and would not match any
    # streaming service, so the tiers are described in words
    "less_known": ("Less obvious", "not the usual suspects"),
    "niche": ("Niche", "a small, devoted following"),
    "hidden_gems": ("Hidden gems", "barely discovered yet"),
}
MIN_SEEDS, MAX_SEEDS = 3, 5


def secret(name: str) -> str | None:
    """Streamlit secrets on the Cloud, environment variables locally."""
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except FileNotFoundError:
        pass
    return os.environ.get(name)


DATA_CHECK_SECONDS = 6 * 3600  # how often the app looks for a newly published dataset


@st.cache_data(ttl=DATA_CHECK_SECONDS, show_spinner=False)
def latest_revision(repo: str) -> str | None:
    """Commit of the dataset on Hugging Face (None if the Hub cannot be reached)."""
    from huggingface_hub import HfApi

    try:
        return HfApi().dataset_info(repo).sha
    except Exception:  # noqa: BLE001 - keep serving the loaded data
        return None


@st.cache_resource
def _holder() -> dict:
    """One shared slot for the loaded data, so a new version replaces it instead of piling up."""
    return {"revision": None, "data": None, "lock": threading.Lock(), "code": None}


def _code_version() -> float:
    """Latest change of the app's code: a deploy changes it."""
    files = [__file__] + [sys.modules[m].__file__ for m in APP_MODULES if m in sys.modules]
    return max(os.path.getmtime(f) for f in files if f)


def _built_by_older_code(data: ServingData | None) -> bool:
    """True if the data was loaded before a code update. ``_holder`` survives a redeploy, but
    Streamlit reloads the changed modules: objects made by the old ``ArtistInfo`` lack the new
    fields (an AttributeError on 11/12/2026, when ``latin_name`` was added)."""
    if data is None:
        return False
    sample = next(iter(data.artists.values()), None)
    return type(data) is not ServingData or (sample is not None and type(sample) is not ArtistInfo)


def load_data() -> ServingData:
    """The serving data, reloaded when a new dataset version is published (checked every 6 h).

    The old data is dropped *before* the new one is loaded: two copies would not fit in the
    memory of Streamlit Community Cloud.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", force=True)
    holder = _holder()
    local = os.environ.get("OOB_DATA_DIR")
    repo = secret("HF_DATASET_REPO") or DEFAULT_REPO
    if holder.get("code") != _code_version():  # after a deploy, ask the Hub now, not within 6 h
        latest_revision.clear()
        holder["code"] = _code_version()
    wanted = "local" if local else latest_revision(repo)
    with holder["lock"]:
        stale = (
            holder["data"] is None
            or (wanted is not None and wanted != holder["revision"])
            or _built_by_older_code(holder["data"])
        )
        if stale:
            holder["data"] = None
            gc.collect()
            with st.spinner("Loading the artist map (first visit after an update only)…"):
                if local:
                    data = ServingData.from_folder(
                        Path(local), snapshot=f"local:{Path(local).name}"
                    )
                else:
                    data = ServingData.from_hub(repo, revision=wanted or "main")
            holder["data"], holder["revision"] = data, wanted
        return holder["data"]


def shown_name(a: ArtistInfo) -> str:
    """The name as shown in chips, trails and notes: "青葉市子 (Ichiko Aoba)" when the
    MusicBrainz name is in another script, so a reader of Latin script recognizes it."""
    return f"{a.name} ({a.latin_name})" if a.latin_name else a.name


def label(a: ArtistInfo) -> str:
    """A search result: "高田みどり (Midori Takada, percussionist)", "Nirvana (60s band)"."""
    extra = ", ".join(p for p in (a.latin_name, a.disambiguation) if p)
    return f"{a.name} ({extra})" if extra else a.name


def meta_line(a: ArtistInfo) -> str:
    parts = [theme.genre_label(a.top_genre) if a.top_genre else None, a.country]
    if not any(parts):  # no genre nor country on MusicBrainz: describe the tier instead
        parts = [TIER_LABELS.get(a.tier, (None, None))[1]]
    # the card title keeps the MusicBrainz name; its Latin form leads the line below it
    return " · ".join(p for p in [a.latin_name, *parts] if p)


def listen_links(a: ArtistInfo) -> dict[str, str]:
    q = quote_plus(a.name)
    # Spotify and Bandcamp list most artists under a Latin name (Ichiko Aoba, Molchat Doma),
    # YouTube channels often carry both: it gets the MusicBrainz name.
    latin = quote_plus(a.latin_name or a.name)
    return {
        "Spotify": f"https://open.spotify.com/search/{latin}",
        "YouTube": f"https://www.youtube.com/results?search_query={q}",
        "Bandcamp": f"https://bandcamp.com/search?q={latin}&item_type=b",
        "MusicBrainz": f"https://musicbrainz.org/artist/{a.mbid}",
    }


def init_state() -> None:
    st.session_state.setdefault("session_id", new_session_id())
    st.session_state.setdefault("seeds", [])
    st.session_state.setdefault("results", None)  # dict: title, seeds, distance, tier, items
    st.session_state.setdefault("feedback", {})  # artist_id -> value
    st.session_state.setdefault("shown", set())
    st.session_state.setdefault("round", 0)  # reshuffles repeated searches
    # Streamlit forgets a widget's value while the widget is not on screen (the results page),
    # so the answers are kept here and handed back to the radios on the way back.
    st.session_state.setdefault("answers", {"distance": "near", "tier": TIERS[0]})


# --------------------------------------------------------------------------- screen 1


def add_seed(artist_id: int) -> None:
    """Button callback: add the artist and clear the search box (allowed only in callbacks)."""
    if artist_id not in st.session_state.seeds:
        st.session_state.seeds.append(artist_id)
    st.session_state.query = ""


def screen_questions(data: ServingData) -> None:
    for key, value in st.session_state.answers.items():
        st.session_state.setdefault(key, value)
    st.markdown(theme.bubble_title(), unsafe_allow_html=True)

    st.markdown(
        theme.step_header(1, f"Pick {MIN_SEEDS}–{MAX_SEEDS} artists you love"),
        unsafe_allow_html=True,
    )
    seeds: list[int] = st.session_state.seeds
    if seeds:
        cols = st.columns(len(seeds))
        for col, a in zip(cols, list(seeds), strict=True):
            if col.button(
                f"✕ {shown_name(data.artists[a])}", key=f"rm{a}", use_container_width=True
            ):
                seeds.remove(a)
                st.rerun()
    if len(seeds) < MAX_SEEDS:
        query = st.text_input(
            "Search an artist",
            placeholder="Search an artist, e.g. Bob Dylan, Queen, Lucio Dalla",
            key="query",
            label_visibility="collapsed",
        )
        for a in data.search(query, limit=6):
            if a.artist_id in seeds:
                continue
            genre = theme.genre_label(a.top_genre, capitalize=False) if a.top_genre else None
            hint = " · ".join(p for p in (genre, a.country) if p)
            st.button(
                f"＋ {label(a)}" + (f" — {hint}" if hint else ""),
                key=f"add{a.artist_id}",
                on_click=add_seed,
                args=(a.artist_id,),
            )

    st.markdown(theme.step_header(2, "How far do you want to go?"), unsafe_allow_html=True)
    distance = st.radio(
        "Distance",
        list(DISTANCES),
        format_func=lambda d: DISTANCES[d][0],
        captions=[DISTANCES[d][1] for d in DISTANCES],
        label_visibility="collapsed",
        key="distance",
    )
    st.markdown(theme.step_header(3, "How unknown should they be?"), unsafe_allow_html=True)
    ready = MIN_SEEDS <= len(seeds) <= MAX_SEEDS
    # artists per tier at this distance, so a tier with none says so before it is picked: three
    # searches per change of picks or distance, cached in the session (see ``available``)
    counts = {t: available(data, list(seeds), distance, t) if ready else None for t in TIERS}
    tier = st.radio(
        "Popularity",
        list(TIERS),
        format_func=lambda t: TIER_LABELS[t][0],
        captions=[theme.tier_caption(TIER_LABELS[t][1], counts[t], distance) for t in TIERS],
        label_visibility="collapsed",
        key="tier",
    )

    st.write("")
    n = counts[tier]
    if st.button(theme.show_label(n), type="primary", disabled=not ready, key="go"):
        run(data, list(seeds), distance, tier, title="Your {n} artists")
        st.rerun()
    if not ready:
        st.caption(f"Pick at least {MIN_SEEDS} artists to continue.")


# --------------------------------------------------------------------------- screen 2


def available(data: ServingData, seeds: list[int], distance: str, tier: str) -> int:
    """How many artists (at most 8) these answers give: the number on the "Show me" button.
    The same count as ``run``, which tops a repeated search up with artists already shown.
    Cached per answers, so ticking a radio does not search twice."""
    key = (data.snapshot, tuple(sorted(seeds)), distance, tier)
    counts = st.session_state.setdefault("counts", {})
    if key not in counts:
        known = set(st.session_state.seeds) | set(seeds)
        found = recommend(
            seeds,
            distance,
            tier,
            data.neighbors_of,
            data.artists,
            exclude=known,
            related=data.related,
            reverse_of=data.reverse_neighbors_of,
        )
        counts[key] = len(found)
    return counts[key]


def run(data: ServingData, seeds: list[int], distance: str, tier: str, title: str) -> None:
    def suggest(exclude: set[int]) -> list[Suggestion]:
        return recommend(
            seeds,
            distance,
            tier,
            data.neighbors_of,
            data.artists,
            exclude=exclude,
            related=data.related,
            reverse_of=data.reverse_neighbors_of,
        )

    known = set(st.session_state.seeds) | set(seeds)
    everyone = suggest(known)  # the first page ignoring repeats: same distance and tier
    shown = set(st.session_state.shown) - known
    items = suggest(shown | known) if shown else everyone
    short = len(everyone) < 8  # this distance and tier have fewer than 8 artists at all
    if len(items) < 8:  # the same search again: top up with earlier ones, reshuffled
        items = refill(items, everyone, round_=st.session_state.round)
    # picks with no artist at all at this distance and tier (with quotas, every pick that has
    # one gets a slot on the first page)
    missing = [sd for sd in seeds if sd not in {s.seed for s in everyone}] if everyone else []
    # ...split into picks with nothing at all and picks whose artists all share more fans with
    # another pick (so they are listed under that one): "nothing" would be wrong for these
    blocked = known | {r for sd in seeds for r in data.related.get(sd, ())}
    shared = [
        sd
        for sd in missing
        if recommend(
            [sd],
            distance,
            tier,
            data.neighbors_of,
            data.artists,
            exclude=blocked,
            k=1,
            related=data.related,
            reverse_of=data.reverse_neighbors_of,
        )
    ]
    st.session_state.round += 1
    st.session_state.answers = {"distance": distance, "tier": tier}
    st.session_state.shown |= {s.artist_id for s in items}
    st.session_state.results = {
        "title": title,
        "seeds": seeds,
        "distance": distance,
        "tier": tier,
        "items": items,
        "exhausted": True,  # set by prepare_next
        "short": short,
        "missing": [sd for sd in missing if sd not in shared],
        "shared": shared,
        "contributors": [sd for sd in seeds if sd not in missing],
        "alternatives": [],
        # a full list from only some picks: alternatives that include the others
        "missing_alternatives": full_alternatives(data, seeds, distance, tier, known, missing)
        if missing and not short
        else [],
        "offset": st.session_state.round * 3,  # a different first sentence on every search
    }
    prepare_next(data)


def full_alternatives(
    data: ServingData,
    seeds: list[int],
    distance: str,
    tier: str,
    known: set[int],
    include: list[int] | None = None,
    shown: int = 0,
) -> list[tuple[str, str]]:
    """The alternatives (see ``alternatives``) worth a button: a full list of 8 for these
    picks or, with ``include``, a list with artists from those picks. If none gives 8, the
    ones that give the most, provided it is more than the ``shown`` artists."""
    out = []
    partial = []  # (artists, rank, option): used when no alternative gives a full list
    for rank, (d, t) in enumerate(alternatives(distance, tier)):
        got = recommend(
            seeds,
            d,
            t,
            data.neighbors_of,
            data.artists,
            exclude=known,
            related=data.related,
            reverse_of=data.reverse_neighbors_of,
        )
        if (include and {s.seed for s in got} & set(include)) or (not include and len(got) == 8):
            out.append((d, t))
            if len(out) == 2:  # two buttons at most, the closest to the request
                break
        elif not include and len(got) > shown:
            partial.append((-len(got), rank, (d, t)))
    if not out and not include and not partial:  # then any other distance and tier
        near = set(alternatives(distance, tier)) | {(distance, tier)}
        others = [(d, t) for d in DISTANCES for t in TIERS if (d, t) not in near]
        for rank, (d, t) in enumerate(others, start=len(near)):
            got = recommend(
                seeds,
                d,
                t,
                data.neighbors_of,
                data.artists,
                exclude=known,
                related=data.related,
                reverse_of=data.reverse_neighbors_of,
            )
            if len(got) > shown:
                partial.append((-len(got), rank, (d, t)))
    if not out and partial:  # never a dead end: the alternatives that give the most artists
        out = [option for *_, option in sorted(partial)[:2]]
    return out


def try_buttons(data: ServingData, where: str, options: list[tuple[str, str]]) -> None:
    """One button per alternative: the same picks with another distance or tier."""
    r = st.session_state.results
    if not options:
        return
    cols = st.columns(len(options))
    for col, (d, t) in zip(cols, options, strict=True):
        label = f"Try {DISTANCES[d][0]} · {TIER_LABELS[t][0]}"
        if col.button(
            label,
            key=f"try_{where}_{d}_{t}",
            icon=":material/arrow_forward:",
            icon_position="right",
            use_container_width=True,
        ):
            run(data, r["seeds"], d, t, title=r["title"])  # also updates the saved answers
            st.rerun()


def prepare_next(data: ServingData) -> None:
    """Compute the next page ahead, so its button shows the real number ("Show 3 more
    artists"), and no button at all once the answers are used up."""
    r = st.session_state.results
    r["next"] = next_batch(data)
    r["exhausted"] = not r["next"]
    if r["exhausted"]:
        known = set(st.session_state.seeds) | set(r["seeds"])
        r["alternatives"] = full_alternatives(
            data, r["seeds"], r["distance"], r["tier"], known, shown=len(r["items"])
        )
        # nothing here and no button: maybe nothing anywhere (picks with too few shared fans)
        r["isolated"] = (
            not r["items"]
            and not r["alternatives"]
            and not any(
                recommend(
                    r["seeds"],
                    d,
                    t,
                    data.neighbors_of,
                    data.artists,
                    exclude=known,
                    k=1,
                    related=data.related,
                    reverse_of=data.reverse_neighbors_of,
                )
                for d in DISTANCES
                for t in TIERS
            )
        )


def show_more(data: ServingData) -> None:
    """Append the next page (computed ahead by ``prepare_next``)."""
    r = st.session_state.results
    batch = r["next"]
    r["items"] = r["items"] + batch
    st.session_state.shown |= {s.artist_id for s in batch}
    prepare_next(data)


def next_batch(data: ServingData) -> list[Suggestion]:
    """The next 8 artists (or fewer) for the same answers, never one already shown in this
    session (nor a stepping stone listed below the results)."""
    r = st.session_state.results
    stones = stepping_stones(r["items"], r["tier"], data.artists, exclude=r["seeds"])
    exclude = (
        set(st.session_state.shown)
        | {s.artist_id for s in r["items"]}
        | set(st.session_state.seeds)
        | set(r["seeds"])
        | set(stones)
    )
    return recommend(
        r["seeds"],
        r["distance"],
        r["tier"],
        data.neighbors_of,
        data.artists,
        exclude=exclude,
        related=data.related,
        reverse_of=data.reverse_neighbors_of,
    )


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


def feedback_row(data: ServingData, s: Suggestion, position: int, a: ArtistInfo) -> None:
    """Bottom band of a card: 👍 and 👎 as square icon buttons, "Already knew it", and
    "More like this →" on the right. The chosen feedback is filled black."""
    r = st.session_state.results
    chosen = st.session_state.feedback.get(s.artist_id)
    up, down, knew, _, more = st.columns([0.6, 0.6, 1.9, 1.2, 2.0], vertical_alignment="center")
    buttons = (
        (up, "like", "fbup", dict(label="", icon=":material/thumb_up:", help="Like")),
        (
            down,
            "not_for_me",
            "fbdown",
            dict(label="", icon=":material/thumb_down:", help="Not for me"),
        ),
        (knew, "already_knew", "fbknew", dict(label="Already knew it")),
    )
    for col, value, key, kwargs in buttons:
        if col.button(
            key=f"{key}{s.artist_id}",
            type="primary" if chosen == value else "secondary",
            **kwargs,
        ):
            record(data, s, position, value)
            st.rerun()
    if more.button(
        "More like this",
        key=f"more{s.artist_id}",
        type="tertiary",
        icon=":material/arrow_forward:",
        icon_position="right",
    ):
        run(data, [s.artist_id], r["distance"], r["tier"], title=f"More like {shown_name(a)}")
        st.rerun()


def screen_results(data: ServingData) -> None:
    r = st.session_state.results
    if st.button("← Change my answers"):
        st.session_state.results = None
        st.rerun()
    d_label = DISTANCES[r["distance"]][0]
    t_label = TIER_LABELS[r["tier"]][0]
    title = theme.results_title(r["title"], len(r["items"]), r.get("isolated", False))
    st.markdown(
        f"<div class='oob-results-title'>{escape(title)}</div>"
        f"{theme.chips([shown_name(data.artists[a]) for a in r['seeds']])}"
        f"<div class='oob-muted'>{d_label} · {t_label}</div>",
        unsafe_allow_html=True,
    )
    # what each distance means comes first, then what is missing and the Try buttons
    stones = stepping_stones(r["items"], r["tier"], data.artists, exclude=r["seeds"])
    if r["distance"] == "near" and r["items"]:
        st.markdown(
            "<div class='oob-why'>Each artist shares fans directly with one of yours: "
            "no step in between.</div>",
            unsafe_allow_html=True,
        )
    elif r["items"]:
        where = "one step closer to your artists, so they show up under Near"
        if r["distance"] == "far":
            where = "closer to your artists, so they show up under Near or Sideways"
        st.markdown(
            f"<div class='oob-why'>The shared audiences on each trail are {where} rather than "
            "here"
            + ("; the ones in your tier are listed at the end." if stones else ".")
            + "</div>",
            unsafe_allow_html=True,
        )
    if r.get("short"):  # fewer than 8 artists at this distance and tier, maybe none
        names = [shown_name(data.artists[sd]) for sd in r["missing"]]
        st.markdown(
            theme.shortfall_note(
                len(r["items"]),
                r["distance"],
                r["tier"],
                names,
                bool(r["alternatives"]),
                [shown_name(data.artists[sd]) for sd in r.get("shared", [])],
                shown_name(data.artists[r["seeds"][0]]) if len(r["seeds"]) == 1 else None,
                r.get("isolated", False),
                near_reason(r["seeds"], r["tier"], data.neighbors_of, data.artists),
            ),
            unsafe_allow_html=True,
        )
        try_buttons(data, "top", r["alternatives"])
    st.write("")

    for position, s in enumerate(r["items"], 1):
        a = data.artists[s.artist_id]
        path, _ = explain(s, data.artists)
        with st.container(border=True):
            st.markdown(
                theme.artist_card(
                    position,
                    a.name,
                    meta_line(a),
                    listen_links(a),
                    [shown_name(data.artists[x]) for x in path],
                    [listen_links(data.artists[x]) for x in path],
                ),
                unsafe_allow_html=True,
            )
            feedback_row(data, s, position, a)

    if not r.get("exhausted"):
        label = theme.show_label(len(r["next"]), more=True)
        if st.button(label, key="nextbatch", use_container_width=True):
            show_more(data)
            st.rerun()
    elif not r.get("short"):  # a short list already says so above the cards
        st.markdown(
            "<div class='oob-why'>That's every artist we can link to "
            + escape(
                shown_name(data.artists[r["seeds"][0]]) if len(r["seeds"]) == 1 else "your picks"
            )
            + " for these answers."
            + (" Try another distance or tier for more:" if r["alternatives"] else "")
            + "</div>",
            unsafe_allow_html=True,
        )
        try_buttons(data, "end", r["alternatives"])

    # a full list, but not from every pick: said after the cards, before the stepping stones
    if not r.get("short") and (r.get("missing") or r.get("shared")):
        st.markdown(
            theme.missing_note(
                [shown_name(data.artists[sd]) for sd in r["contributors"]],
                [shown_name(data.artists[sd]) for sd in r["missing"]],
                r["distance"],
                r["tier"],
                bool(r["missing_alternatives"]),
                [shown_name(data.artists[sd]) for sd in r.get("shared", [])],
            ),
            unsafe_allow_html=True,
        )
        try_buttons(data, "missing", r["missing_alternatives"])

    if stones:
        steps = "a step or two" if r["distance"] == "far" else "one step"
        st.markdown(
            theme.step_header(None, "Stepping stones in your tier")
            + "<div class='oob-why'>They connect your artists to the suggestions above and are "
            f"{escape(TIER_LABELS[r['tier']][0].lower())} too, just {steps} closer to what "
            "you already know.</div>",
            unsafe_allow_html=True,
        )
        st.write("")  # the same gap as between the note and the first card above
        for a_id in stones:
            a = data.artists[a_id]
            with st.container(border=True):
                st.markdown(
                    theme.artist_card(None, a.name, meta_line(a), listen_links(a)),
                    unsafe_allow_html=True,
                )

    st.markdown(
        "<div class='oob-footer'>Listening data: ListenBrainz (CC0). Artist data: MusicBrainz "
        "(CC0); genres from MusicBrainz tags (CC BY-NC-SA 3.0). We store only anonymous "
        "feedback tied to a random session id — no account, no IP address.</div>",
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Out of the Bubble",
        page_icon=str(Path(__file__).parent / "assets" / "favicon.png"),  # the symbol
        layout="centered",
    )
    st.markdown(theme.CSS, unsafe_allow_html=True)
    init_state()
    data = load_data()
    if st.session_state.results is None:
        screen_questions(data)
    else:
        screen_results(data)


main()
