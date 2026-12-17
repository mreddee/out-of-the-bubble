"""The HTML fragments of the UI: escaping (names come from MusicBrainz) and small helpers."""

from app.theme import (
    CSS,
    artist_card,
    bubble_title,
    chips,
    cover,
    distance_note,
    initials,
    missing_note,
    results_title,
    shortfall_note,
    show_label,
    step_header,
    tier_caption,
    trail,
)


def test_artist_names_are_escaped() -> None:
    evil = "<img src=x onerror=alert(1)>"
    links = {"Spotify": "https://x/?q=<b>", "YouTube": "https://y"}
    for html in (artist_card(1, evil, evil, links, ["A", evil]), trail([evil, "B"]), chips([evil])):
        assert "<img" not in html and "&lt;img" in html
    assert "<img" not in cover(7, evil) and "?q=<b>" not in artist_card(1, "A", "", links)


def test_artist_card_follows_the_m5_layout() -> None:
    links = {"Spotify": "s", "YouTube": "y", "Bandcamp": "b", "MusicBrainz": "m"}
    html = artist_card(
        1, "Amen Dunes", "Lo-fi · US", links, ["Karl Blau", "Kevin Morby", "Amen Dunes"]
    )
    assert "<span class='oob-rank'>01</span>" in html and "Listen on Spotify" in html
    assert html.count("<a href=") == 3  # the other services, under the main button
    assert html.count("oob-node-dot") == 3 and html.count("oob-here") == 1
    assert "You picked" in html and "Shared audience" in html and "Suggested" in html
    assert "repeat(3, 1fr)" in html and "--oob-nodes: 3" in html
    assert "oob-why-band" not in artist_card(None, "X", "", links)  # stepping stones: no trail


def test_logo_is_an_accessible_heading_with_the_ring_the_staff_and_the_note() -> None:
    html = bubble_title()
    assert "role='heading'" in html and "aria-label='Out of the bubble'" in html
    assert "class='oob-tagline'" in html
    assert "one shared audience at a time.<br>Choose how far to go" in html
    assert ">Out of the bubble</text>" in html
    assert "fill='none' stroke='#111111'" in html  # the ring
    assert html.count("stroke='#E8361F'") == 5  # the five lines of the staff
    assert "<ellipse" in html and html.count("fill='#E8361F'") == 1  # one red note


def test_initials() -> None:
    assert initials("Lucio Dalla") == "LD"
    assert initials("MØ") == "M"
    assert initials("alt‐J") == "A"
    assert initials("宇多田ヒカル") == "宇"
    assert initials("!!!") == "!"


def test_cover_is_a_black_square_with_initials() -> None:
    assert cover(3, "Lucio Dalla") == "<div class='oob-cover' aria-hidden='true'>LD</div>"
    assert step_header(2, "Far").startswith("<div class='oob-step'><span class='oob-step-num'>2<")
    assert "oob-step-num" not in step_header(None, "Far")


def test_shared_audiences_open_their_listen_links() -> None:
    links = [None, {"Spotify": "https://s/?q=B", "YouTube": "https://y/?q=B"}, None]
    html = trail(["A", "B<i>", "C"], links)
    assert html.count("<details class='oob-node-more'>") == 1  # only the shared audience
    assert "B&lt;i&gt;" in html and "<i>" not in html
    two_words = trail(["A", "Massive Attack", "C"], links)
    # the caret is tied to the last letter only, so a long word can still wrap
    assert "Massive Attac<span class='oob-nowrap'>k<span class='oob-caret'" in two_words
    assert "href='https://s/?q=B'" in html and "href='https://y/?q=B'" in html
    assert "<details" not in trail(["A", "B", "C"])  # no links: plain names
    assert "<details" not in trail(["A", "C"], [{"Spotify": "x"}, {"Spotify": "y"}])


def test_short_and_empty_lists_say_why() -> None:
    note = shortfall_note(5, "near", "niche", ["SOPHIE"])
    assert "Only 5 niche artists are one step from your picks" in note
    assert "Nothing one step from SOPHIE." in note and "Try another distance or tier" in note
    assert "Only one hidden gem is two steps" in shortfall_note(1, "sideways", "hidden_gems", [])
    empty = shortfall_note(0, "near", "less_known", ["A", "B"])
    assert "No less obvious artist is one step" in empty and "Nothing" not in empty
    assert "A, B or C" in shortfall_note(2, "far", "niche", ["A", "B", "C"])
    assert "&lt;i&gt;" in shortfall_note(2, "near", "niche", ["<i>"])  # names are escaped
    assert "better-known names" in note and "better-known" not in shortfall_note(
        2, "near", "niche", [], reason="few"
    )
    assert "only a few artists share enough fans" in shortfall_note(
        2, "near", "niche", [], reason="few"
    )
    assert "lesser-known names" in shortfall_note(2, "near", "niche", [], reason="lesser_known")
    assert "few chains" in shortfall_note(2, "far", "niche", [], reason="few")  # near only
    assert results_title("Your {n} artists", 5) == "Your 5 artists"
    assert results_title("Your {n} artists", 1) == "Your 1 artist"
    assert results_title("More like X", 3) == "More like X"
    assert results_title("Your {n} artists", 0) == "No artists at this distance"


def test_buttons_show_the_real_number_of_artists() -> None:
    assert show_label(8) == "Show me 8 artists" and show_label(1) == "Show me 1 artist"
    assert show_label(3, more=True) == "Show 3 more artists"
    assert show_label(1, more=True) == "Show 1 more artist"
    assert show_label(None) == "Show me artists"  # fewer than 3 picks: not counted yet
    assert show_label(0) == "No artists here: see why"


def test_the_trail_line_ends_on_the_suggestion() -> None:
    # the CSS stops the line at 100% / n - 9px from the right: n must be the number of nodes
    assert "--oob-nodes: 2;" in trail(["SOPHIE", "Life Sim"])
    assert "--oob-nodes: 4;" in trail(["A", "B", "C", "D"])
    # phones: four nodes become a vertical trail (no caret alone in a ~77px column)
    phone = CSS[CSS.index("@media (max-width: 640px)") :]
    assert '.oob-trail[style*="--oob-nodes: 4"] { grid-template-columns: 1fr !important;' in phone
    assert '.oob-trail[style*="--oob-nodes: 4"]::before { display: none; }' in phone
    assert "right: calc(100% / var(--oob-nodes, 1) - 9px)" in CSS


def test_a_full_list_names_the_picks_that_gave_nothing() -> None:
    note = missing_note(["SOPHIE"], ["Charli xcx", "Caroline Polachek"], "near", "niche", True)
    assert (
        "All from SOPHIE: no niche artist is one step from Charli xcx or Caroline Polachek." in note
    )
    assert "To include Charli xcx and Caroline Polachek, try:" in note
    one = missing_note(["A", "B"], ["Radiohead"], "sideways", "niche", True)
    assert one.endswith(
        "No niche artist is two steps from Radiohead. To include Radiohead, try:</div>"
    )
    two = missing_note(["A", "B"], ["C"], "sideways", "hidden_gems", False)
    assert "No hidden gem is two steps from C." in two and "try" not in two
    assert "Try another" not in shortfall_note(3, "near", "niche", [], offer=False)


def test_a_pick_whose_artists_went_to_another_pick_is_not_said_to_have_nothing() -> None:
    # Metallica has niche artists two steps away, but they share more fans with Slayer & co.
    note = missing_note(["Slayer", "Megadeth"], [], "sideways", "niche", True, ["Metallica"])
    assert (
        "The niche artists two steps from Metallica share even more fans with your other picks."
        in note
    )
    assert "no niche artist" not in note.lower() and "To include Metallica, try:" in note
    both = missing_note(["SOPHIE"], ["A"], "near", "niche", False, ["B", "C"])
    assert (
        "All from SOPHIE: no niche artist is one step from A; the niche artists one step from "
        "B and C share even more fans with SOPHIE." in both
    )
    short = shortfall_note(3, "near", "hidden_gems", [], offer=False, shared=["X"])
    assert "Nothing" not in short
    assert "The hidden gems one step from X share even more fans with your other picks." in short


def test_more_like_this_names_its_artist_instead_of_your_picks() -> None:
    note = shortfall_note(3, "near", "niche", [], offer=False, source="Knowtoryus")
    assert "Only 3 niche artists are one step from Knowtoryus:" in note
    assert "your picks" not in note


def test_a_name_ending_with_a_full_stop_gets_no_second_one() -> None:
    note = shortfall_note(1, "near", "niche", ["Green Day", "Fred again.."], offer=False)
    assert "Nothing one step from Green Day or Fred again.. Only" not in note
    assert note.endswith("Fred again..</div>")
    assert "B.I.G.." not in missing_note(["A"], ["The Notorious B.I.G."], "near", "niche", False)


def test_genre_acronyms_keep_their_capitals() -> None:
    from app.theme import genre_label

    assert genre_label("contemporary r&b") == "Contemporary R&B"
    assert genre_label("hi-nrg") == "Hi-NRG" and genre_label("c86") == "C86"
    assert genre_label("j-pop") == "J-pop"
    assert genre_label("edm") == "EDM" and genre_label("uk garage") == "UK garage"
    assert genre_label("j-pop") == "J-pop" and genre_label("post-rock") == "Post-rock"
    assert genre_label("trap edm", capitalize=False) == "trap EDM"
    assert genre_label("music") == "Music"  # "us" is matched as a word, never inside one


def test_initials_skip_leading_punctuation() -> None:
    assert initials("[IVY]") == "I"
    assert initials("...And You Will Know Us by the Trail of Dead") == "AY"
    assert initials("(((O)))") == "O" and initials("!!!") == "!"
    assert initials("$uicideboy$") == "$" and initials("Lucio Dalla") == "LD"


def test_picks_with_no_artist_anywhere_get_their_own_reason():
    note = shortfall_note(0, "near", "niche", [], offer=False, isolated=True)
    assert "Your picks share too few fans" in note and "better-known" not in note
    one = shortfall_note(0, "far", "niche", [], offer=False, source="Kingsley", isolated=True)
    assert "Kingsley shares too few fans" in one and "another artist" in one
    assert results_title("Your {n} artists", 0, isolated=True) == "No artists to suggest yet"


def test_a_tier_with_no_artist_says_so_under_the_option() -> None:
    assert tier_caption("loved within their scene", 0, "near") == "none this close to your picks"
    assert tier_caption("loved within their scene", 0, "far") == "none at this distance"
    assert tier_caption("loved within their scene", 3, "near") == "loved within their scene"
    assert tier_caption("still waiting to be found", None, "near") == "still waiting to be found"


def test_the_names_to_include_escape_html() -> None:
    assert "To include &lt;b&gt;, try:" in missing_note(["A"], ["<b>"], "near", "niche", True)


def test_on_phones_the_other_listen_links_line_up_on_the_left():
    phone = CSS[CSS.index("@media (max-width: 640px)") :]
    assert ".oob-listen { width: 100%; text-align: left; }" in phone
    assert "text-align: right" in CSS[: CSS.index("@media (max-width: 640px)")]


def test_the_note_above_the_cards_says_how_and_what_tier_on_two_lines():
    note = distance_note("sideways", "niche")
    assert note == (
        "<div class='oob-why'>Each one comes through an artist your fans love."
        "<br>A small audience, mostly within their scene.</div>"
    )
    assert distance_note("near", "less_known").endswith(
        "fans.<br>A real audience, just not the usual picks."
        "<br>To dig deeper, try Niche or Hidden gems.</div>"
    )
    assert "two artists in between.<br>A tiny audience" in distance_note("far", "hidden_gems")


def test_on_phones_the_show_buttons_stay_taller_than_the_others():
    phone = CSS[CSS.rindex("@media (max-width: 640px)") :]
    generic = phone.index(".stButton button, .stLinkButton a { min-height: 2.5rem;")
    show = phone.index(".st-key-go button, .st-key-nextbatch button { min-height: 3.25rem;")
    assert show > generic  # same specificity: the later rule wins


def test_a_card_without_genre_or_country_has_no_meta_line():
    links = {"Spotify": "https://s", "YouTube": "https://y"}
    assert "oob-meta" not in artist_card(2, "Killen.", "", links)
    assert "<div class='oob-meta'>Indie pop · IT</div>" in artist_card(
        1, "X", "Indie pop · IT", links
    )


def test_the_end_of_the_list_and_the_missing_picks_make_one_note():
    note = missing_note(
        ["Lucio Dalla", "Francesco De Gregori"],
        ["Queen"],
        "near",
        "less_known",
        True,
        ended="your picks",
    )
    assert note == (
        "<div class='oob-why'>No less obvious artist is one step from Queen, and that&#x27;s "
        "every artist we can link to your picks for these answers. To include Queen or find "
        "more, try:</div>"
    )
    alone = missing_note(["A", "B"], ["Queen"], "near", "less_known", True)
    assert "That's every" not in alone and alone.endswith("To include Queen, try:</div>")
    other = missing_note(
        ["A", "B"], ["Queen"], "near", "less_known", False, ended="your picks", more=True
    )
    assert other.endswith(
        "from Queen, and that&#x27;s every artist we can link to your picks for these answers. "
        "Try another distance or tier for more:</div>"
    )
    dots = missing_note(["A", "B"], ["Fred again.."], "near", "niche", False, ended="your picks")
    assert "from Fred again.., and that&#x27;s every artist" in dots


def test_on_phones_the_search_placeholder_keeps_two_examples():
    phone = CSS[CSS.rindex("@media (max-width: 640px)") :]
    assert ".st-key-query input::placeholder { color: transparent; }" in phone
    assert 'content: "Search an artist, e.g. Bob Dylan, Fred again..";' in phone
    assert ":has(input:placeholder-shown)" in phone  # gone as soon as the user types
