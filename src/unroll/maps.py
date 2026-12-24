"""The flat map and the measures of how good it is.

A map made from shortest ways is known as Isomap, one kind of manifold embedding.
"""

import numpy as np
from scipy.linalg import eigh
from scipy.spatial.distance import pdist, squareform


def flat_map(W, dims=2):
    """Points (n, dims) whose straight distances come close to the ways W (classical scaling)."""
    n = len(W)
    squared = W**2
    B = -0.5 * (squared - squared.mean(axis=0) - squared.mean(axis=1)[:, None] + squared.mean())
    values, vectors = eigh(B, subset_by_index=(n - dims, n - 1))  # only the largest ones
    if len(values) < dims:  # it can come back empty when many values are equal: take them all
        values, vectors = eigh(B)
    values, vectors = values[::-1][:dims], vectors[:, ::-1][:, :dims]
    M = vectors * np.sqrt(np.maximum(values, 0))
    # An eigenvector has no natural sign. Fix it, so that the same data give the same map.
    largest = M[np.argmax(np.abs(M), axis=0), np.arange(dims)]
    return M * np.where(largest < 0, -1.0, 1.0)


def misfit(W, M):
    """1 - r^2 between the ways and the distances on the map, over all pairs. Needs no truth.

    Tenenbaum and others call this the residual variance.
    """
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.corrcoef(squareform(W, checks=False), pdist(M))[0, 1]
    if not np.isfinite(r):  # all distances are equal, so there is nothing to compare
        return 1.0
    return max(0.0, float(1 - r**2))


def map_error(M, flat):
    """How far the map is from the true flat sheet, after the best change of scale."""
    on_map, true = pdist(M), pdist(flat)
    scale = (on_map @ true) / (on_map @ on_map)
    return float(np.linalg.norm(scale * on_map - true) / np.linalg.norm(true))


def way_error(W, T):
    """How far the ways in the graph are from the true ways. No scaling: both are lengths."""
    found, true = squareform(W, checks=False), squareform(T, checks=False)
    return float(np.linalg.norm(found - true) / np.linalg.norm(true))


def _ranks(D):
    """rank[i, j] = 1 if j is the nearest other point of i, 2 for the second, and so on."""
    D = D.copy()
    np.fill_diagonal(D, -np.inf)  # the point itself gets rank 0
    return np.argsort(np.argsort(D, axis=1, kind="stable"), axis=1)


def _false_neighbours(seen, real, k):
    """1 when every k-neighbour in `seen` is a k-neighbour in `real`; less otherwise."""
    n = len(real)
    rank_seen, rank_real = _ranks(seen), _ranks(real)
    intruder = (rank_seen >= 1) & (rank_seen <= k) & (rank_real > k)
    penalty = np.sum(rank_real[intruder] - k)
    return float(1 - 2 * penalty / (n * k * (2 * n - 3 * k - 1)))


def trustworthiness(D, M, k=10):
    """Are neighbours on the map also neighbours in the data? (Venna and Kaski 2001)"""
    return _false_neighbours(squareform(pdist(M)), D, k)


def continuity(D, M, k=10):
    """Are neighbours in the data still neighbours on the map? (Venna and Kaski 2001)"""
    return _false_neighbours(D, squareform(pdist(M)), k)
