"""Bridges: seed -> via -> candidate, maximizing sim(seed, via) * sim(via, candidate)."""

from app.core.bridges import Bridge, best_bridge, best_bridge_from_seeds, similarity

NEIGHBORS = {
    "radiohead": {"portishead": 0.8, "thom_yorke": 0.9, "muse": 0.5},
    "portishead": {"massive_attack": 0.9, "radiohead": 0.8},
    "thom_yorke": {"burial": 0.3},
    "muse": {"massive_attack": 0.2},
    "massive_attack": {"burial": 0.7},
}


def test_similarity_is_looked_up_in_both_directions() -> None:
    assert similarity(NEIGHBORS, "radiohead", "portishead") == 0.8
    assert similarity(NEIGHBORS, "burial", "massive_attack") == 0.7  # only in the other list
    assert similarity(NEIGHBORS, "radiohead", "burial") is None


def test_best_bridge_maximizes_the_product_of_both_hops() -> None:
    bridge = best_bridge("radiohead", "massive_attack", NEIGHBORS)
    # via portishead: 0.8 * 0.9 = 0.72; via muse: 0.5 * 0.2 = 0.10
    assert bridge == Bridge("radiohead", "portishead", "massive_attack", 0.8, 0.9)
    assert abs(bridge.strength - 0.72) < 1e-9


def test_strong_first_hop_does_not_win_with_a_weak_second_hop() -> None:
    # thom_yorke is the closest neighbor (0.9) but links to burial only at 0.3 -> 0.27
    bridge = best_bridge("radiohead", "burial", NEIGHBORS)
    assert bridge is not None and bridge.via == "thom_yorke"
    assert best_bridge("radiohead", "burial", NEIGHBORS, min_similarity=0.3) is None


def test_no_bridge_without_a_shared_neighbor() -> None:
    assert best_bridge("radiohead", "unknown", NEIGHBORS) is None
    assert best_bridge("unknown", "burial", NEIGHBORS) is None


def test_seed_and_candidate_are_never_the_bridge() -> None:
    neighbors = {"a": {"c": 0.9, "b": 0.5}, "b": {"c": 0.5}, "c": {"a": 0.9}}
    assert best_bridge("a", "c", neighbors).via == "b"


def test_ties_are_broken_deterministically() -> None:
    neighbors = {"s": {"y": 0.5, "x": 0.5}, "x": {"c": 0.5}, "y": {"c": 0.5}}
    assert best_bridge("s", "c", neighbors).via == "x"


def test_best_bridge_from_several_seeds() -> None:
    bridge = best_bridge_from_seeds(["muse", "radiohead"], "massive_attack", NEIGHBORS)
    assert bridge.seed == "radiohead" and bridge.via == "portishead"
    assert best_bridge_from_seeds([], "massive_attack", NEIGHBORS) is None
