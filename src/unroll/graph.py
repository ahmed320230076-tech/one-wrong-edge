"""The neighbour graph and the shortest ways along its edges.

A graph is a symmetric boolean matrix (n, n) "edges" with a False diagonal; the length of an
edge is the distance between its two points, D[i, j]. The literature calls a shortest way
along the edges a geodesic distance.
"""

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, shortest_path
from scipy.spatial.distance import pdist, squareform


def distances(X):
    return squareform(pdist(X))


def nearest(D, k):
    """Row i marks the k points nearest to point i (ties by index, never i itself)."""
    D = D.copy()
    np.fill_diagonal(D, np.inf)  # an equal point must not be mistaken for the point itself
    order = np.argsort(D, axis=1, kind="stable")[:, :k]
    marks = np.zeros(D.shape, dtype=bool)
    np.put_along_axis(marks, order, True, axis=1)
    np.fill_diagonal(marks, False)
    return marks


def plain(D, k):
    """The usual graph: an edge when either end is among the k nearest of the other."""
    marks = nearest(D, k)
    return marks | marks.T


def mutual(D, k):
    """A stricter graph: both ends must have chosen each other."""
    marks = nearest(D, k)
    return marks & marks.T


def count(edges):
    return int(edges.sum()) // 2


def pieces(edges):
    """For each point the number of the connected piece it belongs to."""
    return connected_components(csr_matrix(edges), directed=False)[1]


def join(D, edges, order=None):
    """Add single edges until the graph is in one piece.

    order: pairs (m, 2), best first; by default all pairs, shortest first. An edge is added
    only if it links two pieces.
    """
    edges = edges.copy()
    label = pieces(edges)
    if label.max() == 0:
        return edges
    if order is None:
        i, j = np.triu_indices(len(D), 1)
        best = np.argsort(D[i, j], kind="stable")
        order = np.column_stack([i[best], j[best]])
    while True:
        # Pairs inside one piece can never be needed again.
        order = order[label[order[:, 0]] != label[order[:, 1]]]
        if len(order) == 0:
            return edges
        i, j = order[0]
        edges[i, j] = edges[j, i] = True
        label[label == label[j]] = label[i]


def ways(D, edges, via=False):
    """Lengths of the shortest ways along the edges; infinity between separate pieces.

    With via=True also the predecessors: via[a, b] is the point before b on the way from a.
    """
    i, j = np.nonzero(edges)  # every edge in both directions
    # Built from index lists, so that edges of length 0 (equal points) stay in the matrix.
    graph = csr_matrix((D[i, j], (i, j)), shape=D.shape)
    return shortest_path(graph, method="D", return_predecessors=via)


def traffic(W, via):
    """For every edge the share of all pairs of points whose shortest way uses it."""
    n = len(W)
    start, here = np.nonzero(np.triu(np.isfinite(W), 1))
    pairs = n * (n - 1) / 2
    uses = np.zeros(n * n)
    # Walk all ways backwards at once, one edge per turn. An edge from b to h is counted in
    # cell b * n + h: with n = 10, the edge from 3 to 7 in cell 37.
    while len(start):
        before = via[start, here]
        uses += np.bincount(before * n + here, minlength=n * n)
        walking = before != start
        start, here = start[walking], before[walking]
    uses = uses.reshape(n, n)
    return (uses + uses.T) / pairs


def wrong_edges(edges, D, T):
    """Edges that jump: judged with the true ways T, so only for test data.

    Wrong: the true way is more than twice the length, and longer than it by more than the
    median edge length. The second part spares short edges between two noisy points.
    """
    if not edges.any():
        return edges.copy()
    usual = np.median(D[edges])
    return edges & (T > 2 * D) & (T - D > usual)
