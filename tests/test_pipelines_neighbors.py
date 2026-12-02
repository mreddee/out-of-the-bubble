"""Blockwise cosine top-k used for the ALS neighbors (pure numpy, runs locally)."""

import pytest

np = pytest.importorskip("numpy")

import pipelines.train_als as train_als  # noqa: E402


def brute_force(ids, factors, k):
    unit = factors / np.linalg.norm(factors, axis=1, keepdims=True)
    sims = unit @ unit.T
    np.fill_diagonal(sims, -np.inf)
    order = np.argsort(-sims, axis=1, kind="stable")[:, :k]
    return {
        (int(ids[i]), int(ids[j])): (rank + 1, sims[i, j])
        for i in range(len(ids))
        for rank, j in enumerate(order[i])
    }


def test_top_k_cosine_matches_brute_force_across_blocks(monkeypatch) -> None:
    monkeypatch.setattr(train_als, "BLOCK", 7)  # several blocks, the last one partial
    rng = np.random.default_rng(0)
    ids = np.arange(100, 130, dtype=np.int32)
    factors = rng.normal(size=(30, 5)).astype(np.float32)
    got = {}
    for items, neighbors, ranks, sims in train_als.top_k_cosine(ids, factors, k=4):
        for i, j, r, s in zip(items, neighbors, ranks, sims, strict=True):
            got[(int(i), int(j))] = (int(r), float(s))
    expected = brute_force(ids, factors.astype(np.float64), 4)
    assert got.keys() == expected.keys()
    for key, (rank, sim) in expected.items():
        assert got[key][0] == rank and got[key][1] == pytest.approx(sim, abs=1e-5)


def test_an_item_is_never_its_own_neighbor() -> None:
    ids = np.arange(5, dtype=np.int32)
    factors = np.eye(5, dtype=np.float32) + 0.01
    for items, neighbors, _, _ in train_als.top_k_cosine(ids, factors, k=2):
        assert not (items == neighbors).any()
