import numpy as np
import pytest
from scipy.spatial.distance import pdist, squareform
from sklearn.manifold import Isomap, trustworthiness

from unroll import maps
from unroll.graph import distances, plain, ways
from unroll.shapes import roll


@pytest.fixture(scope="module")
def data():
    return roll(200, 0.1, np.random.RandomState(3))


@pytest.fixture(scope="module")
def made(data):
    D = distances(data.points)
    W = ways(D, plain(D, 8))
    return D, W, maps.flat_map(W)


def test_a_flat_sheet_comes_back(data):
    M = maps.flat_map(data.ways)
    assert maps.map_error(M, data.flat) < 1e-9
    assert maps.misfit(data.ways, M) < 1e-12


def test_same_map_as_isomap_of_scikit_learn(data, made):
    theirs = Isomap(n_neighbors=8, n_components=2).fit_transform(data.points)
    M = made[2]
    signs = np.sign(np.sum(M * theirs, axis=0))
    assert np.allclose(M, theirs * signs, atol=1e-6)


def test_points_that_are_all_equally_far_apart():
    # The fast search for the largest eigenvalues can find none here.
    D = distances(np.eye(40))
    W = ways(D, plain(D, 12))
    M = maps.flat_map(W)
    assert M.shape == (40, 2) and np.isfinite(M).all()
    assert maps.misfit(W, M) > 0.5


def test_a_map_without_distances_does_not_fit():
    D = distances(np.random.default_rng(0).uniform(size=(20, 2)))
    assert maps.misfit(D, np.zeros((20, 2))) == 1


def test_sign_of_each_column_is_fixed(made):
    M = made[2]
    assert np.all(M[np.abs(M).argmax(axis=0), [0, 1]] > 0)


def test_misfit_by_hand(made):
    _, W, M = made
    a, b = squareform(W, checks=False), pdist(M)
    a, b = a - a.mean(), b - b.mean()
    assert maps.misfit(W, M) == pytest.approx(1 - (a @ b) ** 2 / (a @ a * (b @ b)))


def test_map_error_ignores_the_scale_and_way_error_does_not(data, made):
    _, W, M = made
    assert maps.map_error(3 * M, data.flat) == pytest.approx(maps.map_error(M, data.flat))
    assert maps.way_error(2 * data.ways, data.ways) == pytest.approx(1)
    assert maps.way_error(data.ways, data.ways) == 0


@pytest.mark.parametrize("k", [5, 10])
def test_trustworthiness_and_continuity(data, made, k):
    D, _, M = made
    theirs = trustworthiness(data.points, M, n_neighbors=k)
    assert maps.trustworthiness(D, M, k) == pytest.approx(theirs)
    swapped = trustworthiness(M, data.points, n_neighbors=k)
    assert maps.continuity(D, M, k) == pytest.approx(swapped)
