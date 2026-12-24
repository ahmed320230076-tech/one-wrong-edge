"""Repair the neighbour graph, and say which map can be trusted.

None of the parts is new: the plane check follows Gashler and Martinez (2011), cutting the
busiest edges follows Cukierski and Foran (2008), the misfit is Tenenbaum's.
"""

from dataclasses import dataclass

import numpy as np

from .graph import count, distances, join, mutual, nearest, pieces, plain, traffic, ways
from .maps import flat_map, misfit

KS = (8, 12, 20)
LIMITS = (45, 30, 20)  # degrees
# The two limits were chosen on data that is not used for the results (experiments/limits.py).
FITS = 0.006  # a map fits when its misfit is at most this
THREAD = 0.25  # it hangs by a thread when one edge carries a larger share of all ways


@dataclass(frozen=True, eq=False)
class Candidate:
    k: int
    repair: str  # "plain", "mutual" or "plane 45", "plane 30", ...
    edges: np.ndarray
    W: np.ndarray
    map: np.ndarray
    misfit: float
    links: int  # edges added because the graph was in pieces
    busiest: float  # share of all ways that use the busiest edge

    @property
    def trusted(self):
        """The map fits, and no single edge decides what it looks like."""
        return self.misfit <= FITS and self.links == 0 and self.busiest <= THREAD


@dataclass(frozen=True, eq=False)
class Result:
    plain: Candidate  # the best usual graph
    chosen: Candidate
    before: Candidate  # the usual graph with the same k as the chosen one
    removed: np.ndarray  # edges of `before` that `chosen` does not have
    answer: str  # "fits", "repaired" or "no map" (none can be trusted)


def _planes(X, edges, dims):
    """For every point the flat direction of its neighbourhood, as columns (n, d, dims)."""
    planes = np.zeros((len(X), X.shape[1], dims))
    for a, point in enumerate(X):
        steps, length = _steps(X[edges[a]] - point)
        if len(steps) <= dims:  # too few to span a plane: take the nearest points instead
            steps, length = _steps(X - point)
            near = np.argsort(length, kind="stable")[: dims + 1]
            steps, length = steps[near], length[near]
        # Directions only: a long edge, the suspect, must not pull the plane towards itself.
        axes = np.linalg.svd(steps / length[:, None], full_matrices=False)[2][:dims]
        planes[a, :, : len(axes)] = axes.T
    return planes


def _steps(steps):
    """The steps to other places and their lengths; a step to an equal point has no direction."""
    length = np.linalg.norm(steps, axis=1)
    return steps[length > 0], length[length > 0]


def steepness(X, edges, i, j, dims=2):
    """Sine of the angle between the edges (i, j) and the local planes, the larger of both ends."""
    planes = _planes(X, edges, dims)
    step = X[j] - X[i]
    length = np.linalg.norm(step, axis=-1, keepdims=True)
    unit = step / np.where(length > 0, length, 1)

    def sine(end):
        inside = np.einsum("...d,...dk->...k", unit, planes[end])
        outside = unit - np.einsum("...k,...dk->...d", inside, planes[end])
        return np.linalg.norm(outside, axis=-1)

    return np.maximum(sine(i), sine(j))


def _graph_of(n, i, j):
    edges = np.zeros((n, n), dtype=bool)
    edges[i, j] = edges[j, i] = True
    return edges


def plane_check(X, D, edges, limit, dims=2, rounds=3, first=8):
    """Keep the edges that leave the local plane by at most `limit` degrees at both ends.

    The plane of a point is spanned by the directions (not the lengths) of its edges: at first of
    those among its `first` nearest, then of the edges kept in the round before. Every round tests
    all edges again. Returns the graph and the edges it lost, as pairs (m, 2), the least steep
    first.
    """
    i, j = np.nonzero(np.triu(edges))
    # The first planes come from the nearest edges only: they are the least often wrong.
    present = edges & nearest(np.where(edges, D, np.inf), first)
    present = present | present.T
    for _ in range(rounds):  # wrong edges bend the planes, so compute them again without
        steep = steepness(X, present, i, j, dims)
        keep = steep <= np.sin(np.radians(limit))
        present = _graph_of(len(X), i[keep], j[keep])
    # steep and keep are those of the last round.
    lost = np.argsort(steep, kind="stable")
    lost = lost[~keep[lost]]
    return present, np.column_stack([i[lost], j[lost]])


def _linked(D, edges, lost=None):
    """The graph in one piece, and how many links that took.

    lost: edges to try first. The only link between two pieces is no short cut inside one.
    """
    whole = edges if lost is None else join(D, edges, lost)
    whole = join(D, whole)
    return whole, count(whole) - count(edges)


def _map_and_misfit(W, dims):
    M = flat_map(W, dims)
    return M, misfit(W, M)


def _without_busiest(D, edges):
    """The graph without its busiest edge that can go; None when every edge is a single link."""
    load = np.triu(traffic(*ways(D, edges, via=True)))
    for place in np.argsort(-load, axis=None, kind="stable"):
        i, j = np.unravel_index(place, load.shape)
        if not edges[i, j]:
            return None  # all edges were tried: the others have load 0 and come last
        less = edges.copy()
        less[i, j] = less[j, i] = False
        if pieces(less).max() == pieces(edges).max():
            return less


def cut_busiest(D, edges, most=40):
    """Cut the busiest edge again and again; return the graph with the smallest misfit.

    An edge whose loss would make a new piece is never cut.
    """
    best, best_misfit = edges, _map_and_misfit(ways(D, edges), 2)[1]
    for _ in range(most):
        edges = _without_busiest(D, edges)
        if edges is None:
            break
        value = _map_and_misfit(ways(D, edges), 2)[1]
        if value < best_misfit:
            best, best_misfit = edges, value
    return best


def _candidate(D, k, repair, edges, links, dims):
    W, via = ways(D, edges, via=True)
    M, value = _map_and_misfit(W, dims)
    return Candidate(k, repair, edges, W, M, value, links, float(traffic(W, via).max()))


def candidates(X, D, ks=KS, limits=LIMITS, dims=2, extra=()):
    """Every graph to choose from, each with its map and misfit.

    extra: pairs (i, j) added to the usual graphs, to see what a given wrong edge does.
    """
    return list(_one_by_one(X, D, ks, limits, dims, extra))


def _one_by_one(X, D, ks, limits, dims, extra):
    for k in sorted({min(k, len(X) - 1) for k in ks}):
        usual = plain(D, k)
        for i, j in extra:
            usual[i, j] = usual[j, i] = True
        yield _candidate(D, k, "plain", *_linked(D, usual), dims)
        yield _candidate(D, k, "mutual", *_linked(D, mutual(D, k)), dims)
        for limit in limits:
            kept, lost = plane_check(X, D, usual, limit, dims)
            yield _candidate(D, k, f"plane {limit}", *_linked(D, kept, lost), dims)


def _order(candidate):
    """Maps that can be trusted come first, then the smaller misfit."""
    return not candidate.trusted, candidate.misfit


def unroll(X, dims=2, ks=KS, limits=LIMITS, extra=()):
    """Make the map of the data X (n, d).

    The usual graph stays when its map can be trusted. If not, the best repaired graph whose
    map can be trusted is taken. If there is none, nothing is changed, and the answer says so.
    """
    D = distances(X)
    plains, repaired = [], None
    # Keep only what is needed: every candidate holds two matrices of size n x n.
    for candidate in _one_by_one(X, D, ks, limits, dims, extra):
        if candidate.repair == "plain":
            plains.append(candidate)
        elif repaired is None or _order(candidate) < _order(repaired):
            repaired = candidate
    usual = min(plains, key=_order)
    if usual.trusted:
        chosen, answer = usual, "fits"
    elif repaired.trusted:
        chosen, answer = repaired, "repaired"
    else:
        chosen, answer = usual, "no map"
    before = next(c for c in plains if c.k == chosen.k)
    return Result(usual, chosen, before, before.edges & ~chosen.edges, answer)
