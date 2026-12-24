import numpy as np
import pytest

from unroll.graph import distances
from unroll.shapes import roll


@pytest.fixture(scope="session")
def clean_roll():
    """A roll without noise whose 8-neighbour graph has no wrong edge."""
    return roll(400, 0.0, np.random.RandomState(4))


@pytest.fixture(scope="session")
def short_cut(clean_roll):
    """A pair of points that are near in space and far apart on the sheet: the next layer."""
    D = distances(clean_roll.points)
    i, j = np.nonzero(np.triu(clean_roll.ways > 5 * D))
    nearest_pair = np.argmin(D[i, j])
    return int(i[nearest_pair]), int(j[nearest_pair])
