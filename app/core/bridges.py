"""Bridges: explain a suggestion with an intermediate artist.

For a seed artist S (one the user loves) and a suggested artist C, the bridge is the artist B that
maximizes sim(S, B) * sim(B, C) among the neighbors of S that are also linked to C. The product
rewards paths where *both* hops are strong, so a bridge is never one great link plus a weak one.

Pure Python, no I/O: ``neighbors`` maps an artist id to ``{neighbor id: similarity}`` (the
exported top-k neighbor table). Similarity is looked up in both directions because top-k lists
are not symmetric (B can be in C's list without C being in B's).
"""

from __future__ import annotations

from collections.abc import Container, Iterable, Mapping
from dataclasses import dataclass

Neighbors = Mapping[str, Mapping[str, float]]


@dataclass(frozen=True)
class Bridge:
    seed: str
    via: str
    candidate: str
    seed_via: float
    via_candidate: float

    @property
    def strength(self) -> float:
        return self.seed_via * self.via_candidate


def similarity(neighbors: Neighbors, a: str, b: str) -> float | None:
    """sim(a, b) from either top-k list, or None if neither list links them."""
    forward = neighbors.get(a, {}).get(b)
    backward = neighbors.get(b, {}).get(a)
    if forward is None:
        return backward
    if backward is None:
        return forward
    return max(forward, backward)


def best_bridge(
    seed: str,
    candidate: str,
    neighbors: Neighbors,
    min_similarity: float = 0.0,
    exclude: Container[str] = (),
) -> Bridge | None:
    """The strongest seed -> via -> candidate path, or None if there is none.

    Both hops must be above ``min_similarity``; ``via`` is never in ``exclude`` (e.g. the other
    seeds: "You picked A, shared audience B" reads wrong when B was picked too). Ties are
    broken by the via id, so the result is deterministic.
    """
    best: Bridge | None = None
    for via, seed_via in neighbors.get(seed, {}).items():
        if via in (seed, candidate) or via in exclude or seed_via <= min_similarity:
            continue
        via_candidate = similarity(neighbors, via, candidate)
        if via_candidate is None or via_candidate <= min_similarity:
            continue
        bridge = Bridge(seed, via, candidate, seed_via, via_candidate)
        if (
            best is None
            or bridge.strength > best.strength
            or (bridge.strength == best.strength and via < best.via)
        ):
            best = bridge
    return best


def best_bridge_from_seeds(
    seeds: Iterable[str],
    candidate: str,
    neighbors: Neighbors,
    min_similarity: float = 0.0,
    exclude: Container[str] | None = None,
) -> Bridge | None:
    """The strongest bridge to ``candidate`` from any of the user's seed artists, never through
    another seed (or what ``exclude`` lists instead)."""
    seeds = list(seeds)
    blocked = set(seeds) if exclude is None else exclude
    bridges = [
        b
        for seed in seeds
        if (b := best_bridge(seed, candidate, neighbors, min_similarity, blocked)) is not None
    ]
    return max(bridges, key=lambda b: (b.strength, b.seed, b.via), default=None)
