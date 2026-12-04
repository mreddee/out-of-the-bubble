"""The HTML fragments of the UI: escaping (names come from MusicBrainz) and small helpers."""

from app.theme import bridge_path, bubble_title, card_head, chips, cover, initials, step_header


def test_artist_names_are_escaped() -> None:
    evil = "<img src=x onerror=alert(1)>"
    for html in (card_head(1, 7, evil, evil), bridge_path(["A", evil]), chips([evil])):
        assert "<img" not in html and "&lt;img" in html
    assert "<img" not in cover(7, evil)


def test_bubble_title_has_one_bubble_per_letter_and_an_accessible_name() -> None:
    html = bubble_title()
    assert html.count("class='oob-bubble'") == len("Bubble")
    assert "aria-label='Out of the Bubble'" in html


def test_initials() -> None:
    assert initials("Lucio Dalla") == "LD"
    assert initials("MØ") == "M"
    assert initials("alt‐J") == "A"
    assert initials("宇多田ヒカル") == "宇"
    assert initials("!!!") == "!"


def test_cover_color_is_stable_per_artist() -> None:
    assert cover(3, "X") == cover(3, "X") and cover(3, "X") != cover(4, "X")
    assert step_header(2, "Far").startswith("<div class='oob-step'><span class='oob-step-num'>02")
