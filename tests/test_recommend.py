"""recommend(): distances, tier filter, exclusions, MMR, determinism and explanations."""

from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from app.core.data import SearchKey, ServingData, fold, latin_name, normalize
from app.core.recommend import (
    BRIDGE_TEMPLATES,
    CHAIN_TEMPLATES,
    DIRECT_TEMPLATES,
    ArtistInfo,
    Suggestion,
    alternatives,
    explain,
    explanation,
    near_reason,
    recommend,
    refill,
    stepping_stones,
    variants,
)

# Graph: seed 0 -> {1, 2} (direct), 1 -> {3, 4}, 2 -> {5}, 3 -> {6}, 4 -> {7}.
# Ids 10/11 are direct neighbors of the seed, very similar to each other (MMR test).
EDGES = {
    0: {1: 0.9, 2: 0.8, 10: 0.7, 11: 0.69, 12: 0.45},
    1: {0: 0.9, 3: 0.8, 4: 0.6},
    2: {0: 0.8, 5: 0.7},
    3: {1: 0.8, 6: 0.9},
    4: {1: 0.6, 7: 0.5},
    10: {11: 0.95},
    11: {10: 0.95},
}
TIER = {1: "mainstream", 2: "mainstream", 0: "mainstream"}
ARTISTS = {
    a: ArtistInfo(a, f"00000000-0000-0000-0000-{a:012d}", f"A{a}", 100, TIER.get(a, "niche"))
    for a in range(13)
}


def neighbors_of(ids):
    return {a: EDGES[a] for a in ids if a in EDGES}


def ids(suggestions):
    return [s.artist_id for s in suggestions]


def at(suggestions, hops):
    """The suggestions, after checking that every one is exactly ``hops`` away: a distance
    never borrows artists from another."""
    assert all(len(s.path) == hops + 1 for s in suggestions)
    return suggestions


def test_near_returns_direct_neighbors_in_the_tier() -> None:
    got = at(recommend([0], "near", "niche", neighbors_of, ARTISTS), 1)
    assert set(ids(got)) == {10, 11, 12}  # 1 and 2 are mainstream


def test_sideways_goes_two_hops_and_skips_direct_neighbors() -> None:
    got = at(recommend([0], "sideways", "niche", neighbors_of, ARTISTS), 2)
    # 3 (0.9*0.8), 4 (0.9*0.6), 5 (0.8*0.7); never 10/11/12 (direct) nor 0
    assert ids(got)[0] == 3 and set(ids(got)) == {3, 4, 5}
    assert got[0].path == (0, 1, 3) and got[0].similarities == (0.9, 0.8)


def test_far_needs_three_solid_hops() -> None:
    got = recommend([0], "far", "niche", neighbors_of, ARTISTS)
    # 6: 0->1->3->6 all >= 0.35. 7: 0->1->4->7 ok (0.9, 0.6, 0.5).
    assert set(ids(got)) == {6, 7}
    assert dict((s.artist_id, s.path) for s in got)[6] == (0, 1, 3, 6)


def test_weak_hops_break_the_chain() -> None:
    edges = {0: {1: 0.9}, 1: {2: 0.2}}  # 0.2 < MIN_HOP_SIMILARITY
    got = recommend(
        [0], "sideways", "niche", lambda xs: {a: edges[a] for a in xs if a in edges}, ARTISTS
    )
    assert got == []


def test_exclusions_and_seeds_are_never_suggested() -> None:
    got = recommend([0], "sideways", "niche", neighbors_of, ARTISTS, exclude={3})
    assert 3 not in ids(got) and 0 not in ids(got)


def test_artists_related_to_a_seed_are_never_suggested() -> None:
    # 3 is a side project of the seed (e.g. a band member's project), reachable in two hops
    got = recommend([0], "sideways", "niche", neighbors_of, ARTISTS, related={0: {3}, 3: {0}})
    assert 3 not in ids(got) and set(ids(at(got, 2))) == {4, 5}


def test_a_member_of_a_seed_is_never_a_step() -> None:
    # 1 is the seed's band member (Pixies > Black Francis): no trail passes through it, so
    # 3 and 4 (only reachable through 1) go, and 5 (through 2) stays
    got = recommend([0], "sideways", "niche", neighbors_of, ARTISTS, related={0: {1}, 1: {0}})
    assert set(ids(at(got, 2))) == {5} and all(1 not in s.path for s in got)


def test_namesakes_of_a_seed_are_neither_steps_nor_suggestions() -> None:
    # 1 is another artist called like the seed ("Aphex Twin" twice in MusicBrainz): sideways
    # must not explain 3 and 4 as "A0 > A0 > ...", and 12 (also a namesake) is never suggested
    artists = dict(ARTISTS)
    artists[1] = ArtistInfo(1, "x", "a0", 100, "mainstream")
    artists[12] = ArtistInfo(12, "y", "A0", 100, "niche")
    got = recommend([0], "sideways", "niche", neighbors_of, artists)
    assert all(1 not in s.path for s in got) and 12 not in ids(got)
    assert set(ids(at(got, 2))) == {5}
    assert 12 not in ids(recommend([0], "near", "niche", neighbors_of, artists))


def test_show_more_pages_never_repeat_until_the_answers_run_out() -> None:
    # "Show 8 more" = recommend() again, excluding everything shown so far
    shown: list[int] = []
    pages = []
    while True:
        page = ids(recommend([0], "near", "niche", neighbors_of, ARTISTS, exclude=set(shown), k=3))
        pages.append(page)
        shown += page
        if len(page) < 3:  # fewer than a page: the app hides the button
            break
    assert len(shown) == len(set(shown))  # never twice
    # every niche artist one hop away, once; never those two or three hops away
    assert set(shown) == {10, 11, 12} and pages[-1] == []
    assert recommend([0], "near", "niche", neighbors_of, ARTISTS, exclude=set(shown)) == []


def test_mmr_avoids_near_duplicates() -> None:
    got = recommend([0], "near", "niche", neighbors_of, ARTISTS, k=2)
    # 10 and 11 have the best scores but are 0.95 similar: 11 gains 0.69 - 0.3 * 0.95 = 0.405,
    # 12 gains 0.45 with no redundancy, so the second pick is 12
    assert ids(got) == [10, 12]


def test_mmr_spreads_suggestions_over_different_bridges() -> None:
    # 1 leads to 2, 3, 4 (strong); 5 leads to 6 (weaker). Without the same-bridge penalty the
    # top 2 would both hang off 1; with it, the second pick goes through 5.
    edges = {0: {1: 0.9, 5: 0.8}, 1: {2: 0.9, 3: 0.89, 4: 0.88}, 5: {6: 0.8}}
    artists = {
        a: ArtistInfo(a, "x", f"A{a}", 1, "mainstream" if a in (1, 5) else "niche")
        for a in range(7)
    }
    nbrs = lambda xs: {a: edges[a] for a in xs if a in edges}  # noqa: E731
    got = recommend([0], "sideways", "niche", nbrs, artists, k=2)
    assert ids(got) == [2, 6]
    assert [s.path[1] for s in got] == [1, 5]


def test_scores_add_up_over_several_seeds() -> None:
    got = at(recommend([1, 2], "near", "niche", neighbors_of, ARTISTS), 1)
    assert set(ids(got)) == {3, 4, 5}


def test_deterministic_and_validated() -> None:
    a = recommend([0], "far", "niche", neighbors_of, ARTISTS)
    b = recommend([0], "far", "niche", neighbors_of, ARTISTS)
    assert a == b
    with pytest.raises(ValueError):
        recommend([], "near", "niche", neighbors_of, ARTISTS)
    with pytest.raises(ValueError):
        recommend([0], "nearby", "niche", neighbors_of, ARTISTS)
    with pytest.raises(ValueError):
        recommend([0], "near", "mainstream", neighbors_of, ARTISTS)


def test_explain_shows_the_real_path_from_the_seed_that_produced_it() -> None:
    # 9 is a direct neighbor of seed 0 and also reachable through 1: near shows 0 -> 9, never
    # a bridge (it would make near look like sideways), and never another seed's path
    edges = {0: {1: 0.9, 9: 0.3}, 1: {9: 0.8}, 2: {1: 0.9}, 9: {}}
    artists = {a: ArtistInfo(a, "x", f"A{a}", 1, "niche") for a in (0, 1, 2, 9)}
    artists[1] = ArtistInfo(1, "x", "A1", 1, "mainstream")
    nbrs = lambda xs: {a: edges[a] for a in xs if a in edges}  # noqa: E731
    [s] = [s for s in recommend([0, 2], "near", "niche", nbrs, artists) if s.artist_id == 9]
    path, text = explain(s, artists)
    assert path == (0, 9) and "A0" in text and "A9" in text and "A1" not in text
    assert text in [t.format(a="A0", c="A9") for t in DIRECT_TEMPLATES]


def test_serving_data_from_folder(tmp_path: Path) -> None:
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([0, 1, 2, 3], pa.int32()),
                "artist_mbid": ["m0", "m1", "m2", "9be7f096-97ec-4615-8957-8d40b5dcbc41"],
                "name": ["Björk", "Bjorn", "Sigur Rós", "[traditional]"],
                "sort_name": ["Björk", "Bjorn", "Sigur Rós", "[traditional]"],
                "disambiguation": [None, None, "SIGUR RÓS", None],
                "listeners": pa.array([900, 30, 500, 1094], pa.int32()),
            }
        ),
        tmp_path / "artist_index.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([0, 1, 2, 3], pa.int32()),
                "tier": ["less_known", "hidden_gems", "less_known", "less_known"],
                "top_genre": ["art pop", None, "post-rock", None],
                "country": ["IS", None, "IS", None],
            }
        ),
        tmp_path / "artist_popularity.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([2, 0, 0, 0, 1], pa.int32()),
                "neighbor_id": pa.array([0, 1, 2, 3, 2], pa.int32()),
                "similarity": pa.array([0.6, 0.3, 0.6, 0.9, 0.4], pa.float32()),
                "co_listeners": pa.array([12, 5, 30, 40, 8], pa.int32()),
            }
        ),
        tmp_path / "artist_neighbors.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([0, 2], pa.int32()),
                "related_id": pa.array([2, 0], pa.int32()),
                "relation_types": ["member of band", "member of band"],
            }
        ),
        tmp_path / "artist_relations.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([0, 0, 1, 7], pa.int32()),
                "alias": ["Björk Guðmundsdóttir", "Bjork", "Bjørn", "Unknown artist"],
            }
        ),
        tmp_path / "artist_aliases.parquet",
    )
    data = ServingData.from_folder(tmp_path, "test")
    assert [a.name for a in data.search("gudmundsdottir")] == ["Björk"]  # alias match
    assert [a.name for a in data.search("bjork")] == ["Björk"]  # once, not twice
    assert len(data.search_keys) == 4  # 3 names + 1 new alias form; artist 7 is unknown
    assert data.related == {0: frozenset({2}), 2: frozenset({0})}
    # a MusicBrainz placeholder is neither shown, searched nor a neighbor
    assert 3 not in data.artists and data.search("traditional") == []
    assert data.artists[0].latin_name is None  # Latin names need no second form
    assert data.artists[2].disambiguation is None  # "Sigur Rós (SIGUR RÓS)" says nothing
    assert data.neighbors_of([0, 1, 2, 99]) == {
        0: {2: pytest.approx(0.6), 1: pytest.approx(0.3)},
        1: {2: pytest.approx(0.4)},
        2: {0: pytest.approx(0.6)},
    }
    # who lists 0 / 1 / 2 among its own neighbors (the placeholder 3 is gone). Thresholds by the
    # tier of the artist keeping the link: 0 (less known) lists 1 from 5 shared listeners (< 10);
    # 1 (hidden gem) lists 2 from 8 (>= 7)
    assert data.reverse_neighbors_of([0, 1, 2]) == {
        0: {2: pytest.approx(0.6)},
        1: {},
        2: {0: pytest.approx(0.6), 1: pytest.approx(0.4)},
    }
    assert [a.name for a in data.search("bjo")] == ["Björk", "Bjorn"]  # accent-insensitive
    assert [a.name for a in data.search("ros")] == ["Sigur Rós"]  # inner match
    assert [a.name for a in data.search("bjorn")] == ["Bjorn"]  # exact match first
    assert data.search("b") == []
    assert fold("Sigur Rós") == "sigur ros"


def _search_data(names_listeners: list[tuple[str, int]]) -> ServingData:
    artists = {
        i: ArtistInfo(i, f"m{i}", name, listeners, "niche")
        for i, (name, listeners) in enumerate(names_listeners)
    }
    keys = [SearchKey.of(a.name, i, a.listeners) for i, a in artists.items()]
    return ServingData(artists, None, None, None, keys, "test", {})


def test_normalize_treats_punctuation_as_space() -> None:
    assert normalize("alt\u2010J") == "alt j"  # MusicBrainz uses the Unicode hyphen
    assert normalize("AC/DC") == "ac dc"
    assert normalize("Guns N\u2019 Roses") == "guns n roses"
    assert normalize("!!!") == ""
    assert normalize("MØ") == "mo"
    assert normalize("Dawid Podsiadło") == "dawid podsiadlo"
    assert normalize("A$AP Rocky") == "asap rocky"
    assert normalize("Mumford & Sons") == normalize("mumford and sons") == "mumford and sons"
    assert normalize("R.E.M.") == normalize("rem") == "rem"
    assert normalize("C.C.C.P. – Fedeli alla linea") == "cccp fedeli alla linea"
    assert normalize("will.i.am") == "will i am"  # a lone initial stays a word


def test_search_ignores_punctuation_and_spaces() -> None:
    data = _search_data([("alt\u2010J", 8626), ("AC/DC", 9000), ("Daniel Everidge", 900)])
    for q in ("alt-j", "alt j", "altj", "ALT\u2010J"):
        assert [a.name for a in data.search(q)] == ["alt\u2010J"], q
    assert [a.name for a in data.search("acdc")] == ["AC/DC"]
    assert data._scores("daniele") == {}  # no match across a word boundary (before typos)
    assert data.search("-") == []


def test_search_symbols_and_special_letters() -> None:
    data = _search_data([("MØ", 5902), ("!!!", 900), ("$uicideboy$", 5000), ("M.I.A.", 8182)])
    assert [a.name for a in data.search("mo")] == ["MØ"]
    assert [a.name for a in data.search("!!!")] == ["!!!"]
    assert [a.name for a in data.search("suicideboys")] == ["$uicideboy$"]
    assert [a.name for a in data.search("mia")] == ["M.I.A."]


def test_search_finds_surnames_and_inner_words() -> None:
    data = _search_data(
        [
            ("Radiohead", 25287),
            ("Headache", 1283),
            ("Head Automatica", 550),
            ("Lucio Dalla", 774),
            ("Dixon Dallas", 484),
            ("Pino Daniele", 536),
        ]
    )
    # A whole-word surname beats a more listened word prefix.
    assert [a.name for a in data.search("dalla")] == ["Lucio Dalla", "Dixon Dallas"]
    assert [a.name for a in data.search("daniele")] == ["Pino Daniele"]
    # An inner match on a much more listened artist beats obscure prefixes.
    assert [a.name for a in data.search("head", limit=2)] == ["Radiohead", "Headache"]


def test_search_tolerates_typos() -> None:
    data = _search_data(
        [
            ("Lucio Dalla", 774),
            ("Lucio Battisti", 900),
            ("Pino Daniele", 536),
            ("Danielle Ate the Sandwich", 300),
            ("Pink", 9000),
            ("Radiohead", 25287),
            ("Daya", 5000),
            ("Gala", 3000),
            ("Dala", 2000),
            ("Natalie Di Luccio", 100),
        ]
    )
    names = lambda q: [a.name for a in data.search(q, limit=3)]  # noqa: E731
    assert names("luccio dalla")[0] == "Lucio Dalla"  # extra letter
    assert names("radiohed") == ["Radiohead"]  # missing letter
    assert names("raidohead") == ["Radiohead"]  # swapped letters
    # "danielle" is a real word and "pink" a popular neighbor of "pino": still Pino Daniele.
    assert names("pino danielle")[0] == "Pino Daniele"
    # "dala" is closer to popular words (daya, gala): "lucio" anchors it to "dalla".
    assert names("lucio dala")[0] == "Lucio Dalla"
    # both words are real ones (Natalie Di Luccio, Dala): a respelling anchors the other
    assert names("luccio dala")[0] == "Lucio Dalla"
    # real matches first, respellings after them ("luccio")
    assert names("lucio")[:2] == ["Lucio Battisti", "Lucio Dalla"]
    assert names("zzzzzz") == []


def test_search_skips_corrections_after_an_exact_match() -> None:
    data = _search_data([("The Beatles", 20000), ("The Beaches", 5000)])
    assert [a.name for a in data.search("the beatles")] == ["The Beatles"]
    assert [a.name for a in data.search("the beatels")][0] == "The Beatles"


def test_explanations_vary_but_are_stable() -> None:
    names = ["Beirut", "Andrew Bird", "Rogue Wave"]
    texts = {explanation(names, key) for key in range(len(BRIDGE_TEMPLATES))}
    assert len(texts) == len(BRIDGE_TEMPLATES) == 10
    assert all(all(n in t for n in names) for t in texts)
    assert explanation(names, 3) == explanation(names, 3)
    assert "Beirut" in explanation(["Beirut", "X"], 1) and "X" in explanation(["Beirut", "X"], 1)
    assert "Y" in explanation(["A", "X", "Y", "Z"], 2)


def test_refill_never_leaves_a_repeated_search_empty() -> None:
    old = [Suggestion(i, 1.0, (0, i), (0.5,)) for i in range(1, 9)]
    new = [Suggestion(20, 1.0, (0, 20), (0.5,))]
    assert [s.artist_id for s in refill([], old, round_=0)] == list(range(1, 9))
    assert [s.artist_id for s in refill([], old, round_=3)] == [4, 5, 6, 7, 8, 1, 2, 3]
    assert [s.artist_id for s in refill(new, old)][:2] == [20, 1]
    assert len(refill(new, old)) == 8


def test_stepping_stones_are_intermediates_of_the_tier() -> None:
    artists = {
        i: ArtistInfo(i, f"m{i}", f"A{i}", 100, t)
        for i, t in [(0, "mainstream"), (1, "less_known"), (2, "mainstream"), (3, "less_known")]
    }
    sugg = [Suggestion(3, 1.0, (0, 1, 3), (0.5, 0.5)), Suggestion(1, 1.0, (0, 2, 1), (0.5, 0.5))]
    assert stepping_stones(sugg, "less_known", artists) == []  # 1 is already suggested
    assert stepping_stones(sugg[:1], "less_known", artists) == [1]
    assert stepping_stones(sugg[:1], "less_known", artists, exclude={1}) == []


def test_a_list_of_eight_gets_eight_different_sentences() -> None:
    assert min(len(DIRECT_TEMPLATES), len(BRIDGE_TEMPLATES), len(CHAIN_TEMPLATES)) >= 8
    for n in (2, 3, 4):
        names = [f"Artist{i}" for i in range(n)]
        for offset in (0, 5, 17):
            keys = variants([n] * 8, offset)
            assert len({explanation(names, k) for k in keys}) == 8
    assert variants([3, 2, 3, 2], 4) == [4, 4, 5, 5]


def test_a_distance_never_borrows_from_another() -> None:
    # seed 0 has only mainstream neighbors (1, 2); their neighbors 3, 4 are less known
    artists = {
        i: ArtistInfo(i, f"m{i}", f"A{i}", 100, t)
        for i, t in [
            (0, "mainstream"),
            (1, "mainstream"),
            (2, "mainstream"),
            (3, "less_known"),
            (4, "less_known"),
        ]
    }
    graph = {
        0: {1: 0.9, 2: 0.8},
        1: {0: 0.9, 3: 0.7},
        2: {0: 0.8, 4: 0.6},
        3: {1: 0.7},
        4: {2: 0.6},
    }

    def nbrs(ids):
        return {i: graph.get(i, {}) for i in ids}

    # near: no less known artist one hop away, and none borrowed from two hops: empty
    assert recommend([0], "near", "less_known", nbrs, artists, k=8) == []
    # sideways finds them, two hops away; far has nothing three hops away
    assert ids(at(recommend([0], "sideways", "less_known", nbrs, artists), 2)) == [3, 4]
    assert recommend([0], "far", "less_known", nbrs, artists) == []


def test_slots_of_a_seed_without_candidates_go_to_the_others_at_the_same_distance() -> None:
    # seed 1 has no niche neighbor one hop away (only two hops away, through 2): its slots go
    # to seed 0's direct neighbors, never to seed 1's artists two hops away
    artists = {i: ArtistInfo(i, f"m{i}", f"A{i}", 100, "niche") for i in range(10, 30)}
    artists |= {i: ArtistInfo(i, f"m{i}", f"A{i}", 100, "mainstream") for i in (0, 1, 2)}
    artists[50] = ArtistInfo(50, "m50", "A50", 100, "niche")
    graph = {0: {i: 0.9 for i in range(10, 30)}, 1: {2: 0.9}, 2: {1: 0.9, 50: 0.9}}

    def nbrs(ids):
        return {i: graph.get(i, {}) for i in ids}

    out = at(recommend([0, 1], "near", "niche", nbrs, artists), 1)
    assert len(out) == 8 and {s.seed for s in out} == {0} and 50 not in ids(out)


def test_every_seed_gets_its_share_of_the_suggestions() -> None:
    # seed 0 has many strong neighbors, seeds 1 and 2 only weak ones: without quotas all 8
    # slots would go to seed 0
    names = [(0, "mainstream"), (1, "mainstream"), (2, "mainstream")]
    names += [(i, "niche") for i in range(10, 40)]
    artists = {i: ArtistInfo(i, f"m{i}", f"A{i}", 100, t) for i, t in names}
    graph: dict[int, dict[int, float]] = {0: {}, 1: {}, 2: {}}
    for i in range(10, 30):  # 20 strong neighbors of seed 0
        graph[0][i] = 0.9
    for i in range(30, 35):  # 5 weak ones of seed 1
        graph[1][i] = 0.36
    for i in range(35, 40):  # 5 weak ones of seed 2
        graph[2][i] = 0.36

    def nbrs(ids):
        return {i: graph.get(i, {}) for i in ids}

    out = recommend([0, 1, 2], "near", "niche", nbrs, artists, k=8)
    by_seed = Counter(s.path[0] for s in out)
    assert len(out) == 8 and by_seed == {0: 3, 1: 3, 2: 2}
    assert [s.path[0] for s in out][:3] == [0, 1, 2]  # interleaved, strongest seed first


def test_alternatives_go_one_distance_further_or_one_tier_better_known() -> None:
    assert alternatives("near", "niche") == [
        ("sideways", "niche"),
        ("near", "less_known"),
        ("far", "niche"),  # More like Rihanna: nothing at the first two, 8 here
        ("sideways", "less_known"),
    ]
    assert alternatives("sideways", "less_known") == [("far", "less_known")]
    # nothing is further than far: closer instead, never a dead end
    assert alternatives("far", "hidden_gems") == [
        ("sideways", "hidden_gems"),
        ("far", "niche"),
        ("near", "hidden_gems"),
        ("sideways", "niche"),
    ]
    assert alternatives("far", "less_known") == [("sideways", "less_known"), ("near", "less_known")]


def test_names_in_another_script_get_their_latin_form_from_the_sort_name() -> None:
    assert latin_name("青葉市子", "Aoba, Ichiko") == "Ichiko Aoba"
    assert latin_name("シートベルツ", "Seatbelts, The") == "The Seatbelts"
    assert latin_name("Молчат Дома", "Molchat Doma") == "Molchat Doma"
    assert latin_name("登坂広臣", "Tosaka, Hiroomi,") == "Hiroomi Tosaka"  # stray comma
    assert latin_name("Björk", "Björk") is None  # already Latin
    assert latin_name("Israel Kamakawiwoʻole", "Kamakawiwoʻole, Israel") is None  # ʻ is Latin
    assert latin_name("Дурной Вкус", "Дурной Вкус") is None  # no Latin sort name
    assert (
        latin_name("上原ひろみ ザ・トリオ・プロジェクト", "Uehara, Hiromi, Trio Project, The")
        is None
    )
    assert latin_name("케빈", None) is None


def test_a_respelling_never_outranks_a_real_whole_word_match() -> None:
    # "molchat" is a whole word of Molchat Doma, and one respelling from "mocha" (an exact
    # name): the guess must not win just because it is exact
    data = _search_data([("Molchat Doma", 4629), ("Mocha", 82), ("Malcha", 20)])
    assert data.search("molchat")[0].name == "Molchat Doma"


def test_the_latin_form_of_a_name_is_searched_as_a_name(tmp_path) -> None:
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([0, 1], pa.int32()),
                "artist_mbid": ["m0", "m1"],
                "name": ["坂本龍一", "Alva Noto + Ryuichi Sakamoto"],
                "sort_name": ["Sakamoto, Ryuichi", "Alva Noto + Ryuichi Sakamoto"],
                "disambiguation": [None, None],
                "listeners": pa.array([4335, 900], pa.int32()),
            }
        ),
        tmp_path / "artist_index.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([0, 1], pa.int32()),
                "tier": ["less_known", "less_known"],
                "top_genre": [None, None],
                "country": ["JP", None],
            }
        ),
        tmp_path / "artist_popularity.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "artist_id": pa.array([0], pa.int32()),
                "neighbor_id": pa.array([1], pa.int32()),
                "similarity": pa.array([0.5], pa.float32()),
            }
        ),
        tmp_path / "artist_neighbors.parquet",
    )
    data = ServingData.from_folder(tmp_path, "test")
    assert data.artists[0].latin_name == "Ryuichi Sakamoto"
    assert [a.name for a in data.search("sakamoto")] == ["坂本龍一", "Alva Noto + Ryuichi Sakamoto"]


def test_look_alike_names_with_invisible_characters_are_spotted() -> None:
    from app.core.data import disguised

    assert disguised("Ca\U000e0031roline Po\U000e0031lachek")  # tag characters
    assert disguised("L\u202aord H\u202aoroz")  # a bidi embedding control
    assert not disguised("Caroline Polachek")
    assert not disguised("👁\u200d🗨📲")  # a zero-width joiner in an emoji is fine


def test_one_character_finds_only_names_of_one_character() -> None:
    data = _search_data([("X", 1370), ("XTC", 3000), ("+", 837), ("嵐", 203), ("Max", 900)])
    assert [a.name for a in data.search("x")] == ["X"]  # not inside XTC or Max
    assert [a.name for a in data.search("+")] == ["+"]
    assert [a.name for a in data.search("嵐")] == ["嵐"]
    assert data.search(" ") == []


def test_a_namesake_of_a_shown_artist_or_of_a_step_is_never_suggested() -> None:
    # 0 -> 1 "Trigga" and 0 -> 2 another "Trigga"; 0 -> 3 "NAV" -> 4 another "NAV"
    artists = {
        0: ArtistInfo(0, "m0", "Seed", 5000, "mainstream"),
        1: ArtistInfo(1, "m1", "Trigga", 300, "less_known"),
        2: ArtistInfo(2, "m2", "Trigga", 250, "less_known"),
        3: ArtistInfo(3, "m3", "NAV", 900, "less_known"),
        4: ArtistInfo(4, "m4", "NAV", 400, "less_known"),
        5: ArtistInfo(5, "m5", "Other", 400, "less_known"),
    }
    graph = {0: {1: 0.9, 2: 0.8, 3: 0.7}, 3: {4: 0.9, 5: 0.5}}

    def neighbors_of(ids):
        return {i: graph.get(i, {}) for i in ids}

    near = [s.artist_id for s in recommend([0], "near", "less_known", neighbors_of, artists)]
    assert near.count(1) + near.count(2) == 1  # one "Trigga" per page
    later = recommend([0], "near", "less_known", neighbors_of, artists, exclude={1})
    assert 2 not in [s.artist_id for s in later]  # nor on the next page
    side = [s.artist_id for s in recommend([0], "sideways", "less_known", neighbors_of, artists)]
    assert 4 not in side and 5 in side  # never "Seed > NAV > NAV"


def test_near_reason_tells_few_neighbors_from_better_or_lesser_known_ones() -> None:
    # seed 0 has 5 neighbors (under FEW_NEIGHBORS): the reason is how few, not their tier
    assert near_reason([0], "niche", neighbors_of, ARTISTS) == "few"
    tiers = {i: "mainstream" if i < 20 else "hidden_gems" for i in range(1, 40)}
    artists = {i: ArtistInfo(i, str(i), f"B{i}", 100, t) for i, t in tiers.items()}
    artists[0] = ArtistInfo(0, "0", "B0", 100, "niche")
    edges = {0: {i: 0.5 for i in range(1, 40)}}

    def nb(ids):
        return {a: edges[a] for a in ids if a in edges}

    assert near_reason([0], "niche", nb, artists) == "lesser_known"  # 20 hidden gems vs 19
    assert near_reason([0], "hidden_gems", nb, artists) == "better_known"


def test_near_uses_reverse_links_only_when_its_own_neighbors_are_short() -> None:
    # 20 and 21 list seed 0 among their own neighbors; 0 does not keep them (top-100 cut)
    back = {0: {20: 0.3, 21: 0.2, 1: 0.9}}

    def reverse_of(ids):
        return {a: back.get(a, {}) for a in ids}

    artists = {**ARTISTS, 20: ArtistInfo(20, "m20", "A20", 100, "niche")}
    artists[21] = ArtistInfo(21, "m21", "A21", 100, "niche")
    short = at(recommend([0], "near", "niche", neighbors_of, artists, reverse_of=reverse_of), 1)
    # 10, 11, 12 first (own links score higher), then 20; 21 is under REVERSE_MIN_SIMILARITY
    assert set(ids(short)) == {10, 11, 12, 20} and ids(short)[-1] == 20
    full = recommend([0], "near", "niche", neighbors_of, artists, k=3, reverse_of=reverse_of)
    assert set(ids(full)) == {10, 11, 12}  # 3 is enough for k=3: no reverse links
    side = recommend([0], "sideways", "niche", neighbors_of, artists, reverse_of=reverse_of)
    assert 20 not in ids(side)  # near only


def test_sideways_and_far_never_repeat_an_artist_that_near_reaches_backwards() -> None:
    # 20 is two steps away (0 -> 2 -> 20) and also lists seed 0 among its own neighbors: near
    # shows it (when short, or on a later page), so sideways must not show it again
    edges = {**EDGES, 2: {0: 0.8, 5: 0.7, 20: 0.6}}

    def nb(ids):
        return {a: edges[a] for a in ids if a in edges}

    def reverse_of(ids):
        return {a: {20: 0.3} if a == 0 else {} for a in ids}

    artists = {**ARTISTS, 20: ArtistInfo(20, "m20", "A20", 100, "niche")}
    assert 20 in ids(recommend([0], "sideways", "niche", nb, artists))
    near = recommend([0], "near", "niche", nb, artists, reverse_of=reverse_of)
    side = recommend([0], "sideways", "niche", nb, artists, reverse_of=reverse_of)
    assert 20 in ids(near) and 20 not in ids(side) and set(ids(side)) == {3, 4, 5}


def test_a_seed_whose_artists_share_more_fans_with_another_still_gets_its_share() -> None:
    # every neighbor of seed 1 is a stronger neighbor of seed 0: without claims seed 1 owned
    # nothing and vanished from the page (Metallica with Slayer and Megadeth)
    names = [(0, "mainstream"), (1, "mainstream")] + [(i, "niche") for i in range(10, 30)]
    artists = {i: ArtistInfo(i, f"m{i}", f"A{i}", 100, t) for i, t in names}
    graph = {0: {i: 0.9 for i in range(10, 30)}, 1: {i: 0.5 for i in range(10, 14)}}

    def nbrs(ids):
        return {i: graph.get(i, {}) for i in ids}

    out = recommend([0, 1], "near", "niche", nbrs, artists, k=8)
    by_seed = Counter(s.seed for s in out)
    assert len(out) == 8 and by_seed == {0: 4, 1: 4}
    # shown with seed 1's own path and similarity, not seed 0's
    assert all(s.similarities == (0.5,) for s in out if s.seed == 1)
    assert len({s.artist_id for s in out}) == 8


def test_near_borrows_the_reverse_links_of_a_seed_missing_from_a_full_page() -> None:
    # seed 0 fills the page with its own neighbors; seed 1 has none in the tier, but niche
    # artists 30 and 31 list it among theirs: it gets its share from them
    names = [(0, "mainstream"), (1, "mainstream")] + [(i, "niche") for i in range(10, 32)]
    artists = {i: ArtistInfo(i, f"m{i}", f"A{i}", 100, t) for i, t in names}
    graph = {0: {i: 0.9 for i in range(10, 30)}, 1: {}}
    back = {1: {30: 0.4, 31: 0.3}}

    def nbrs(ids):
        return {i: graph.get(i, {}) for i in ids}

    def reverse_of(ids):
        return {a: back.get(a, {}) for a in ids}

    out = recommend([0, 1], "near", "niche", nbrs, artists, k=8, reverse_of=reverse_of)
    assert len(out) == 8 and {s.artist_id for s in out if s.seed == 1} == {30, 31}
    assert all(s.seed == 0 for s in out if s.artist_id < 30)  # seed 0 keeps its own links
