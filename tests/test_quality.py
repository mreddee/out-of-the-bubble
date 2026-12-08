"""The refresh quality gate (pipelines/quality.py): pure checks, no Spark."""

from pipelines.quality import check

GOOD = {
    "share_with_artist_mbid": 0.851,
    "matrix_users": 87_373,
    "matrix_pairs": 43_500_000,
    "recommendable_artists": 177_230,
    "neighbor_rows": 11_331_648,
    "artists_with_neighbors": 157_912,
    "bot_share": 0.015,
}


def test_a_normal_snapshot_passes() -> None:
    assert check(GOOD, None) == []
    assert check({**GOOD, "matrix_users": 90_000}, GOOD) == []  # +3%: fine


def test_out_of_range_and_big_jumps_fail() -> None:
    assert check({**GOOD, "share_with_artist_mbid": 0.6}, None)  # mapping broke
    assert check({**GOOD, "bot_share": 0.2}, None)
    problems = check({**GOOD, "neighbor_rows": 6_000_000}, GOOD)  # -47% since last time
    assert len(problems) == 1 and "neighbor_rows changed -47%" in problems[0]
    assert check({k: v for k, v in GOOD.items() if k != "matrix_pairs"}, None) == [
        "matrix_pairs: missing"
    ]
