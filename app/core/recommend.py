"""recommend(): from 3-5 seed artists to 8 explained suggestions in a chosen popularity tier.

Pure and deterministic: data comes in through ``neighbors_of`` (artist id -> {neighbor id:
similarity}) and ``artists`` (artist id -> ArtistInfo); ties are broken by artist id.

1. **Candidates by distance.** Paths start at each seed and follow the neighbor graph:
   ``near`` = direct neighbors (1 hop); ``sideways`` = 2 hops through one intermediate artist;
   ``far`` = 3 hops through two intermediates. For ``sideways`` / ``far`` every hop must be
   "solid" (similarity >= MIN_HOP_SIMILARITY) and the candidate must *not* be reachable in fewer
   hops, so it really is further away.
2. **Tier filter**: only artists of the chosen tier, and only at the chosen distance. A
   distance never borrows from another: when it has fewer than k artists in the tier (very
   popular seeds have almost only mainstream neighbors) the list is simply shorter, possibly
   empty, and the app suggests another distance or tier.
3. **Exclusions**: the seeds, any artist the user already knows, and artists linked to a seed by
   a "same project" relationship (band member, alias, collaboration): they are the seed under
   another name, not a discovery. The published neighbor tables already drop such pairs; this
   also catches them when they are reached through longer paths.
4. **Score**: for each seed, the strength of the best path (product of the similarities along
   it), summed over seeds — artists close to several seeds rank higher.
   **Every seed gets its share** of the k slots (3 + 3 + 2 for three seeds), filled with the
   candidates whose strongest path starts from it, so one seed cannot take every slot. Slots
   a seed cannot fill go to the other seeds, at the same distance.
5. **Diversification (MMR)**: greedily pick the best score, penalized by the similarity to the
   artists already picked, so the 8 suggestions are not 8 variations of one micro-genre.
6. **Explanation**: the best path from a seed, e.g. seed -> intermediate -> suggestion.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Container, Iterable, Mapping
from dataclasses import dataclass

NeighborsOf = Callable[[Iterable[int]], Mapping[int, Mapping[int, float]]]

HOPS = {"near": 1, "sideways": 2, "far": 3}
TIERS = ("less_known", "niche", "hidden_gems")
# ~25th percentile of the published top-100 NPMI similarities (0.366): every hop of a sideways /
# far chain must be in the top three quarters of all neighbor links.
MIN_HOP_SIMILARITY = 0.35
# a link that only the other artist keeps (it lists the seed among its top 100), used when near
# is short: below the hop threshold, since the seed's own 100th neighbor is often ~0.35
REVERSE_MIN_SIMILARITY = 0.25
# ...and at least this many shared listeners, by the tier of the artist that keeps the link
# (ServingData.reverse_neighbors_of): 8 shared fans made Ralph Molina (niche) "one step" from
# Bruce Springsteen. Proportional to the tier's typical audience: a hidden gem has 20-49
# listeners in all, so 10 would ask for 20-50% of them (famous picks, Near · Hidden gems: 141 ->
# 21 full lists out of 159, vs 86 with 7).
REVERSE_MIN_CO_LISTENERS = {"mainstream": 10, "less_known": 10, "niche": 10, "hidden_gems": 7}
BEAM = 30  # neighbors followed from each intermediate artist
MMR_LAMBDA = 0.7  # 1.0 = pure relevance, 0.0 = pure diversity
SAME_BRIDGE_REDUNDANCY = 0.5  # two suggestions reached through the same intermediate artist


@dataclass(frozen=True, slots=True)
class ArtistInfo:
    artist_id: int
    mbid: str
    name: str
    listeners: int
    tier: str
    top_genre: str | None = None
    country: str | None = None
    disambiguation: str | None = None
    latin_name: str | None = None  # "Ichiko Aoba" for 青葉市子: see data.latin_name


@dataclass(frozen=True)
class Suggestion:
    artist_id: int
    score: float
    path: tuple[int, ...]  # seed, intermediates..., suggestion
    similarities: tuple[float, ...]  # one per hop

    @property
    def seed(self) -> int:
        return self.path[0]

    @property
    def strength(self) -> float:
        out = 1.0
        for s in self.similarities:
            out *= s
        return out


def _top(neighbors: Mapping[int, float], n: int) -> list[tuple[int, float]]:
    return sorted(neighbors.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


class _Blocked:
    """The seeds, their namesakes and (``also``) their same-project artists: MusicBrainz has
    several artists with the same name (a second "Aphex Twin", a 60s "Nirvana"), and listens
    credited to the wrong one make them neighbors. A path through a namesake ("Aphex Twin >
    Aphex Twin") or a band member ("Pixies > Black Francis > ...") explains nothing, and the
    member would come back as a stepping stone although it is never suggested."""

    def __init__(
        self, seeds: Collection[int], artists: Mapping[int, ArtistInfo], also: Collection[int] = ()
    ) -> None:
        self.ids = set(seeds) | set(also)
        self.names = {artists[s].name.casefold() for s in seeds if s in artists}
        self.artists = artists

    def __contains__(self, artist_id: object) -> bool:
        if artist_id in self.ids:
            return True
        info = self.artists.get(artist_id)  # type: ignore[arg-type]
        return info is not None and info.name.casefold() in self.names


def _paths_from(
    seed: int, hops: int, neighbors_of: NeighborsOf, blocked: Container[int]
) -> dict[int, tuple[tuple[int, ...], tuple[float, ...]]]:
    """Best path (by product of similarities) from ``seed`` to every node at exactly ``hops``.

    Intermediate hops follow the top BEAM neighbors with similarity >= MIN_HOP_SIMILARITY; the
    last hop uses the full neighbor list (still above the threshold when hops > 1). Paths never
    revisit a node nor pass through ``blocked`` (the seeds and their namesakes).
    """
    frontier = {seed: ((seed,), ())}
    for hop in range(1, hops + 1):
        last = hop == hops
        table = neighbors_of(frontier.keys())
        best: dict[int, tuple[tuple[int, ...], tuple[float, ...]]] = {}
        for node in sorted(frontier):
            path, sims = frontier[node]
            items = _top(table.get(node, {}), 10**9 if last else BEAM)
            for nxt, sim in items:
                if hops > 1 and sim < MIN_HOP_SIMILARITY:
                    continue
                if nxt in path or (nxt in blocked and nxt != seed):
                    continue
                cand = (path + (nxt,), sims + (sim,))
                old = best.get(nxt)
                if old is None or _product(cand[1]) > _product(old[1]):
                    best[nxt] = cand
        frontier = best
    return frontier


def _product(values: Iterable[float]) -> float:
    out = 1.0
    for v in values:
        out *= v
    return out


def _closer_than(seeds: Iterable[int], hops: int, neighbors_of: NeighborsOf) -> set[int]:
    """Artists reachable from any seed in fewer than ``hops`` hops (full neighbor lists)."""
    reached, frontier = set(seeds), set(seeds)
    for _ in range(hops - 1):
        table = neighbors_of(frontier)
        frontier = {n for node in frontier for n in table.get(node, {})} - reached
        reached |= frontier
    return reached


def recommend(
    seeds: Iterable[int],
    distance: str,
    tier: str,
    neighbors_of: NeighborsOf,
    artists: Mapping[int, ArtistInfo],
    exclude: Collection[int] = (),
    k: int = 8,
    related: Mapping[int, Collection[int]] | None = None,
    reverse_of: NeighborsOf | None = None,
) -> list[Suggestion]:
    """``reverse_of`` (artists that list a seed among their own neighbors) widens ``near`` when
    the seeds' own neighbors give fewer than ``k`` (see ``_with_reverse``); ``sideways`` and
    ``far`` then never suggest those artists, since ``near`` shows them (on a later page if
    not on the first): one artist, one distance."""
    back: dict[int, dict[int, float]] = {}
    if reverse_of is not None and HOPS.get(distance) == 1:
        args = (distance, tier, neighbors_of, artists, exclude, k, related)
        got = recommend(seeds, *args)
        if len(got) >= k:
            # a full page without some seed: that seed's reverse links only (the others keep
            # their own neighbors), so it gets its share when it has any
            absent = set(seeds) - {s.seed for s in got}
            if not absent:
                return got
            widened = _with_reverse(absent, neighbors_of, reverse_of)
            again = recommend(seeds, distance, tier, widened, artists, exclude, k, related)
            still = set(seeds) - {s.seed for s in again}
            return again if len(again) >= k and len(still) < len(absent) else got
        widened = _with_reverse(set(seeds), neighbors_of, reverse_of)
        return recommend(seeds, distance, tier, widened, artists, exclude, k, related)
    if reverse_of is not None:
        back = _reverse_links(set(seeds), reverse_of)
    seeds = sorted(set(seeds))
    if not seeds:
        raise ValueError("at least one seed artist is needed")
    if distance not in HOPS:
        raise ValueError(f"distance must be one of {tuple(HOPS)}")
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}")
    same_project = {r for seed in seeds for r in (related or {}).get(seed, ())}
    excluded = set(exclude) | set(seeds) | same_project

    levels = (HOPS[distance],)  # exactly this many hops: never topped up from further away
    cache: dict[int, tuple[dict[int, float], dict[int, tuple], dict[int, dict[int, tuple]]]] = {}

    def level(hops: int) -> tuple[dict[int, float], dict[int, tuple], dict[int, dict[int, tuple]]]:
        if hops not in cache:
            cache[hops] = _candidates(
                seeds,
                hops,
                tier,
                neighbors_of,
                artists,
                excluded,
                same_project,
                {a for row in back.values() for a in row},
            )
        return cache[hops]

    # Every seed gets its share of the k slots (8 over 3 seeds: 3 + 3 + 2): without it the seed
    # with the most cohesive audience takes everything (Einaudi's neighbors outscore Morricone's
    # and Enya's). A candidate belongs to the seed of its strongest path. The extra slots go to
    # the seeds with the strongest candidates.
    first, best_first, per_seed = level(levels[0])
    owners = _owners(best_first)
    strength = {
        sd: max((first[c] for c, o in owners.items() if o == sd), default=0.0) for sd in seeds
    }
    order = sorted(seeds, key=lambda sd: (-strength[sd], sd))
    quota = {sd: k // len(seeds) + (1 if i < k % len(seeds) else 0) for i, sd in enumerate(order)}
    # A seed whose candidates all share more fans with another seed would own none and vanish
    # from the page (Metallica in Sideways · Niche: its 10 went to Slayer, Megadeth and Iron
    # Maiden). It claims its strongest ones, up to its quota, shown with its own path: every
    # seed that reaches an artist at this distance and tier is on the first page.
    claimed: set[int] = set()
    for sd in order:
        if any(o == sd for o in owners.values()):
            continue
        mine = sorted(
            (c for c in per_seed.get(sd, {}) if c not in claimed),
            key=lambda c: (-_product(per_seed[sd][c][1]), c),
        )[: quota[sd]]
        for c in mine:
            best_first[c] = per_seed[sd][c]
            owners[c] = sd
            claimed.add(c)

    # (level, seed, suggestion) in pick order
    picks: list[tuple[int, int, Suggestion]] = []

    def chosen() -> set[int]:
        return {s.artist_id for _, _, s in picks}

    def take(hops: int, pool_owner: int | None, n: int) -> int:
        scores, best, _ = level(hops)
        owner = _owners(best)
        taken = chosen()
        taken_names = {artists[c].name.casefold() for c in taken}
        pool: dict[int, float] = {}
        by_name: dict[str, int] = {}  # one artist per name on a page: the higher score
        for c, v in sorted(scores.items(), key=lambda cv: (-cv[1], cv[0])):
            name = artists[c].name.casefold()
            if c in taken or name in taken_names or name in by_name:
                continue
            if pool_owner is None or owner[c] == pool_owner:
                pool[c] = v
                by_name[name] = c
        via = {c: best[c][0][1] for c in pool if len(best[c][0]) > 2}
        got = _mmr(pool, neighbors_of, n, via, already=[s.artist_id for _, _, s in picks])
        picks.extend((hops, owner[c], Suggestion(c, scores[c], *best[c])) for c in got)
        return len(got)

    # 1. each seed fills its quota from its own candidates
    for sd in order:
        for hops in levels:
            if quota[sd] <= 0:
                break
            quota[sd] -= take(hops, sd, quota[sd])
    # 2. slots a seed could not fill go to the other seeds' candidates
    for hops in levels:
        if len(picks) >= k:
            break
        take(hops, None, k - len(picks))

    # Show them interleaved by seed (A, B, C, A, B, C...).
    rank_in_seed: dict[int, int] = {}
    keyed = []
    for lvl, sd, sug in picks:
        rank_in_seed[sd] = rank_in_seed.get(sd, 0) + 1
        keyed.append(((lvl, rank_in_seed[sd], order.index(sd)), sug))
    return [sug for _, sug in sorted(keyed, key=lambda kv: kv[0])][:k]


def _reverse_links(seeds: set[int], reverse_of: NeighborsOf) -> dict[int, dict[int, float]]:
    """Per seed, the artists that list it among their own top neighbors with similarity >=
    REVERSE_MIN_SIMILARITY (``reverse_of`` keeps those with enough co-listeners)."""
    return {
        s: {a: v for a, v in row.items() if v >= REVERSE_MIN_SIMILARITY}
        for s, row in reverse_of(seeds).items()
    }


def _with_reverse(
    seeds: set[int], neighbors_of: NeighborsOf, reverse_of: NeighborsOf
) -> NeighborsOf:
    """The seeds' neighbors plus their reverse links (``_reverse_links``). Each artist keeps
    only its top 100, so popular seeds keep only popular neighbors: Bob Dylan + Bruce
    Springsteen + Radiohead had no niche artist one step away, while many niche artists list
    Dylan or Springsteen. Their links are
    weaker than the seeds' own, so they score lower and come after them."""
    back = _reverse_links(seeds, reverse_of)

    def widened(ids: Iterable[int]) -> Mapping[int, Mapping[int, float]]:
        ids = list(ids)
        table = dict(neighbors_of(ids))
        for s in seeds.intersection(ids):
            table[s] = {**back.get(s, {}), **table.get(s, {})}  # the seed's own links win
        return table

    return widened


def _name(artists: Mapping[int, ArtistInfo], artist_id: int) -> str | None:
    info = artists.get(artist_id)
    return info.name.casefold() if info else None


def _owners(best_path: Mapping[int, tuple]) -> dict[int, int]:
    """The seed each candidate belongs to: the first artist of its strongest path."""
    return {c: path[0] for c, (path, _) in best_path.items()}


def _candidates(
    seeds: list[int],
    hops: int,
    tier: str,
    neighbors_of: NeighborsOf,
    artists: Mapping[int, ArtistInfo],
    excluded: set[int],
    same_project: Collection[int] = (),
    one_step_back: Collection[int] = (),
) -> tuple[
    dict[int, float],
    dict[int, tuple[tuple[int, ...], tuple[float, ...]]],
    dict[int, dict[int, tuple[tuple[int, ...], tuple[float, ...]]]],
]:
    """Scores and strongest path of the tier's artists exactly ``hops`` away (steps 1-4), and
    each seed's own path to the ones it reaches (see the claims in ``recommend``).
    ``one_step_back`` = the seeds' reverse links, one step away like their own neighbors."""
    too_close = _closer_than(seeds, hops, neighbors_of) if hops > 1 else set(seeds)
    if hops > 1:
        too_close |= set(one_step_back)
    blocked = _Blocked(seeds, artists, same_project)
    # A second artist with the name of one already shown (or known) reads as a repeat: two
    # "Trigga" cards in one session, "NAV > NAV" as a trail. Usually listens credited to the
    # wrong namesake, like the seeds' namesakes above.
    taken_names = {artists[x].name.casefold() for x in excluded if x in artists}
    scores: dict[int, float] = {}
    best_path: dict[int, tuple[tuple[int, ...], tuple[float, ...]]] = {}
    per_seed: dict[int, dict[int, tuple[tuple[int, ...], tuple[float, ...]]]] = {}
    for seed in seeds:
        own = per_seed.setdefault(seed, {})
        for node, (path, sims) in _paths_from(seed, hops, neighbors_of, blocked).items():
            info = artists.get(node)
            if (
                node in excluded
                or node in blocked
                or node in too_close
                or info is None
                or info.tier != tier
                or info.name.casefold() in taken_names
                or any(_name(artists, x) == info.name.casefold() for x in path[1:-1])
            ):
                continue
            strength = _product(sims)
            scores[node] = scores.get(node, 0.0) + strength
            own[node] = (path, sims)
            if node not in best_path or strength > _product(best_path[node][1]):
                best_path[node] = (path, sims)
    return scores, best_path, per_seed


def _mmr(
    scores: Mapping[int, float],
    neighbors_of: NeighborsOf,
    k: int,
    via: Mapping[int, int] | None = None,
    already: Iterable[int] = (),
) -> list[int]:
    """Maximal marginal relevance over the top candidates, deterministic. ``already`` are
    artists picked earlier (for other seeds): new picks must not repeat them either.

    Redundancy with an already picked artist = their similarity, or SAME_BRIDGE_REDUNDANCY if
    both are reached through the same first intermediate artist (whichever is larger), so the
    8 suggestions do not all hang off one bridge.
    """
    via = via or {}
    if not scores or k <= 0:
        return []
    pool = sorted(scores, key=lambda a: (-scores[a], a))[: max(k * 6, 50)]
    top = scores[pool[0]] or 1.0
    earlier = list(already)
    table = neighbors_of(pool + earlier)

    def sim(a: int, b: int) -> float:
        same_bridge = SAME_BRIDGE_REDUNDANCY if a in via and via.get(a) == via.get(b) else 0.0
        return max(table.get(a, {}).get(b, 0.0), table.get(b, {}).get(a, 0.0), same_bridge)

    picked: list[int] = []
    while pool and len(picked) < k:

        def gain(a: int) -> float:
            redundancy = max((sim(a, p) for p in picked + earlier), default=0.0)
            return MMR_LAMBDA * scores[a] / top - (1 - MMR_LAMBDA) * redundancy

        best = max(pool, key=lambda a: (gain(a), -a))
        picked.append(best)
        pool.remove(best)
    return picked


def explain(
    suggestion: Suggestion,
    artists: Mapping[int, ArtistInfo],
    variant: int | None = None,
) -> tuple[tuple[int, ...], str]:
    """The path to show and a one-line explanation in plain English.

    The path is the real one, from the seed that produced the suggestion: two nodes for
    ``near`` (You picked -> Suggested), three or four for ``sideways`` and ``far`` and for the
    artists one step further that top up a short list. A direct link is never replaced by a
    bridge, so the distance knob stays visible and every card keeps its seed (see the per-seed
    quotas in ``recommend``).

    ``variant`` picks the sentence template (default: the suggested artist's id); a results
    list passes its own numbering so that 8 suggestions get 8 different sentences.
    """
    path = suggestion.path
    names = [artists[a].name if a in artists else str(a) for a in path]
    return path, explanation(names, suggestion.artist_id if variant is None else variant)


# One-line explanations, at least 8 per path length, so a list of 8 suggestions can use 8
# different sentences (see ``variants``).
DIRECT_TEMPLATES = (
    "Listeners of {a} also play {c}.",
    "{c} shows up again and again in the playlists of {a} fans.",
    "People who love {a} keep coming back to {c}.",
    "{a} and {c} share a surprising number of listeners.",
    "Put {a} on and many listeners move straight on to {c}.",
    "{c} is a regular in the libraries of {a} fans.",
    "The crowd that plays {a} has quietly adopted {c} too.",
    "{a} fans who dig a little deeper tend to find {c}.",
)
BRIDGE_TEMPLATES = (
    "Fans of {a} often play {b}, whose listeners also love {c}.",
    "From {a} to {b}, and from {b} to {c}: one shared audience at a time.",
    "{b} is the bridge: loved by {a} fans, and a favourite among {c} listeners.",
    "Many {a} listeners have {b} in rotation, and the {b} crowd has found {c}.",
    "Follow the {a} crowd to {b}, then one more step to {c}.",
    "{c} sits right next to {b}, a regular in the libraries of {a} listeners.",
    "If {a} led you to {b}, {c} is where {b} listeners went next.",
    "The listeners {a} and {b} have in common point straight at {c}.",
    "{a} fans already know {b}; {b} fans are quietly playing {c}.",
    "Start at {a}, pass through {b}, land on {c}: each step is a shared audience.",
)
CHAIN_TEMPLATES = (
    "From {a} through {mid}: a longer chain of shared listeners leads to {c}.",
    "A few hops away: {a}, then {mid}, and finally {c}.",
    "Follow the trail from {a} via {mid} and you reach {c}.",
    "Start from {a}, cross {mid}, and the listeners lead you to {c}.",
    "{c} is further out, but the thread is clear: {a}, {mid}, then {c}.",
    "Each step shares an audience with the next: {a}, then {mid}, then {c}.",
    "A long but solid chain links {a} to {c}, through {mid}.",
    "Listeners carry you from {a} past {mid} all the way to {c}.",
)


def explanation(names: list[str], key: int) -> str:
    """Sentence for a path of artist names (seed, intermediates..., suggestion)."""
    a, c = names[0], names[-1]
    if len(names) == 2:
        return DIRECT_TEMPLATES[key % len(DIRECT_TEMPLATES)].format(a=a, c=c)
    if len(names) == 3:
        return BRIDGE_TEMPLATES[key % len(BRIDGE_TEMPLATES)].format(a=a, b=names[1], c=c)
    mid = " and ".join(names[1:-1])
    return CHAIN_TEMPLATES[key % len(CHAIN_TEMPLATES)].format(a=a, mid=mid, c=c)


def variants(path_lengths: Iterable[int], offset: int = 0) -> list[int]:
    """Template numbers for a list of explanations: consecutive per path length, starting at
    ``offset``, so up to 8 suggestions of the same kind never share a sentence."""
    counters: dict[int, int] = {}
    out = []
    for n in path_lengths:
        kind = min(n, 4)
        out.append(offset + counters.get(kind, 0))
        counters[kind] = counters.get(kind, 0) + 1
    return out


def alternatives(distance: str, tier: str) -> list[tuple[str, str]]:
    """What to offer when a list is short or empty, most similar to the request first: the
    same tier one distance further, the same distance one tier better known (popular seeds
    have more of those close by), then the same tier two distances further and one distance
    further one tier better known. "More like Rihanna" in Near · Hidden gems has nothing at
    the first two, but 8 at Far · Hidden gems.

    ``far`` has nothing further, so it looks closer instead: a closed circle of fans (artists
    whose strong links all stay within two steps) has nothing three steps away.
    The app shows the first two that have a full list, which it checks with ``recommend``."""
    names, i = list(HOPS), TIERS.index(tier)
    d = names.index(distance)
    step = 1 if d + 1 < len(names) else -1  # further, or closer from far
    out = [(names[d + step], tier)]
    if i > 0:
        out.append((distance, TIERS[i - 1]))
    if 0 <= d + 2 * step < len(names):
        out.append((names[d + 2 * step], tier))
    if i > 0:
        out.append((names[d + step], TIERS[i - 1]))
    return out


FEW_NEIGHBORS = 25  # fewer neighbors per pick on average: "few artists share their fans"
TIER_RANK = {"mainstream": 0, "less_known": 1, "niche": 2, "hidden_gems": 3}


def near_reason(
    seeds: Collection[int], tier: str, neighbors_of: NeighborsOf, artists: Mapping[int, ArtistInfo]
) -> str:
    """Why ``near`` has fewer than 8 artists in ``tier``: ``"few"`` if the picks share enough
    fans with only a few artists at all (under FEW_NEIGHBORS each, on average), otherwise
    ``"better_known"`` or ``"lesser_known"``, where most of their neighbors are. In the short
    lists measured, even hidden gems have mostly better-known neighbors, so "better-known" is
    wrong only for picks with few neighbors."""
    table = neighbors_of(seeds)
    seeds = set(seeds)
    found = [x for s in seeds for x in table.get(s, {}) if x in artists and x not in seeds]
    if len(found) < FEW_NEIGHBORS * len(seeds):
        return "few"
    rank = TIER_RANK[tier]
    more = sum(TIER_RANK.get(artists[x].tier, 0) < rank for x in found)
    less = sum(TIER_RANK.get(artists[x].tier, 0) > rank for x in found)
    return "lesser_known" if less > more else "better_known"


def refill(
    fresh: list[Suggestion], previous: list[Suggestion], k: int = 8, round_: int = 0
) -> list[Suggestion]:
    """Top up ``fresh`` suggestions with ones already shown, so a repeated search is never
    empty: new artists first, then earlier ones in a different (deterministic) order each round.
    """
    seen = {s.artist_id for s in fresh}
    older = [s for s in previous if s.artist_id not in seen]
    if older:
        shift = round_ % len(older)
        older = older[shift:] + older[:shift]
    return (fresh + older)[:k]


def stepping_stones(
    suggestions: Iterable[Suggestion],
    tier: str,
    artists: Mapping[int, ArtistInfo],
    exclude: Collection[int] = (),
) -> list[int]:
    """Intermediate artists of the chosen tier that are not suggested themselves.

    In ``sideways`` / ``far`` they are excluded on purpose (they are fewer hops away, so they
    belong to ``near``), but they are still worth showing as the bridges they are.
    """
    shown = {s.artist_id for s in suggestions} | set(exclude)
    out: list[int] = []
    for s in suggestions:
        for a in s.path[1:-1]:
            info = artists.get(a)
            if info is not None and info.tier == tier and a not in shown and a not in out:
                out.append(a)
    return out
