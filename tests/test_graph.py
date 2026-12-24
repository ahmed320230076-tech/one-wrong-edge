import numpy as np

from unroll.graph import (
    count,
    distances,
    join,
    mutual,
    nearest,
    pieces,
    plain,
    traffic,
    ways,
    wrong_edges,
)

# Two groups of three points on a line.
X = np.array([[0.0, 0], [1, 0], [2.5, 0], [10, 0], [11, 0], [12.5, 0]])
D = distances(X)


def pairs(edges):
    return {(int(i), int(j)) for i, j in zip(*np.nonzero(np.triu(edges)))}


def test_nearest_plain_mutual():
    assert nearest(D, 1).nonzero()[1].tolist() == [1, 0, 1, 4, 3, 4]
    assert pairs(plain(D, 1)) == {(0, 1), (1, 2), (3, 4), (4, 5)}
    assert pairs(mutual(D, 1)) == {(0, 1), (3, 4)}
    assert count(plain(D, 1)) == 4


def test_pieces_and_join():
    assert pieces(plain(D, 1)).tolist() == [0, 0, 0, 1, 1, 1]
    assert pairs(join(D, plain(D, 1))) == {(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)}
    assert pairs(join(D, mutual(D, 1))) == {(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)}
    given = join(D, plain(D, 1), np.array([[0, 2], [0, 5], [2, 3]]))
    assert pairs(given) == pairs(plain(D, 1)) | {(0, 5)}  # (0, 2) links nothing new


def test_wrong_edges():
    edges = plain(D, 1)
    edges[0, 5] = edges[5, 0] = True
    T = D.copy()
    T[0, 5] = T[5, 0] = 40  # more than twice 12.5, and much longer
    T[0, 1] = T[1, 0] = 2.2  # more than twice 1, but only by a little
    assert pairs(wrong_edges(edges, D, T)) == {(0, 5)}


def test_equal_points_keep_their_edge():
    same = distances(np.array([[0.0, 0], [0, 0], [1, 0], [2, 0]]))
    assert not np.any(np.diag(nearest(same, 1)))
    assert nearest(same, 1)[1, 0]
    edges = plain(same, 1)
    assert edges[0, 1]
    W = ways(same, edges)
    assert W[0, 1] == 0 and W[1, 3] == 2


def test_ways_between_separate_pieces_are_infinite():
    W = ways(D, plain(D, 1))
    assert W[0, 2] == 2.5 and np.isinf(W[0, 3])


def test_traffic_against_a_slow_count():
    points = np.random.default_rng(0).uniform(size=(25, 2))
    d = distances(points)
    edges = join(d, plain(d, 3))
    W, via = ways(d, edges, via=True)
    share = traffic(W, via)
    for i, j in pairs(edges):
        # The edge is on the shortest way from a to b if the detour over it costs nothing.
        over = np.minimum(W[:, [i]] + W[j], W[:, [j]] + W[i]) + d[i, j]
        used = np.isclose(over, W, rtol=0, atol=1e-12)
        assert np.isclose(share[i, j], used[np.triu_indices(25, 1)].mean())
        assert share[i, j] == share[j, i]
    assert not share[~edges].any()
