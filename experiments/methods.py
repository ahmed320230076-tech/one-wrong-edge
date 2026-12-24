"""The six methods of the lab, and unroll, on many rolls instead of one.

One job is one test roll at one noise level; every method sees the same points. UMAP is an
optional package: without it the file says so.
"""

import warnings

from sklearn.decomposition import PCA
from sklearn.manifold import TSNE, Isomap, LocallyLinearEmbedding

from common import N, make, table, test_seeds
from unroll.graph import distances
from unroll.maps import continuity, flat_map, map_error, trustworthiness
from unroll.repair import unroll

NAME = "methods"
FILES = {
    "methods.csv": "noise seed method setting map_error trust continuity answer status".split()
}
NOISES, QUICK_NOISES = (0.03, 0.3), (0.3,)
ROLLS, QUICK_N = 20, 200
SEED = 42  # the random_state of the notebook, for the methods that draw
# None: nothing to set. The first numbers of three methods are smaller than in the notebook. It
# began with 6, 6 and 5, and these were the best: nobody knew if a smaller one is better.
SETTINGS = {
    "PCA": (None,),
    "Classical MDS": (None,),
    "LLE": (3, 4, 5, 6, 8, 10, 15, 20, 30),  # neighbours
    "Isomap": (3, 4, 5, 6, 8, 10, 15, 20, 30),  # neighbours
    "t-SNE": (2, 3, 5, 30, 50),  # perplexity
    "UMAP": (5, 15, 30),  # neighbours
}
QUICK_SETTINGS = SETTINGS | {"LLE": (8,), "Isomap": (8,), "t-SNE": (30,), "UMAP": (15,)}
UMAP_MIN_DIST = 0.1


def jobs(quick):
    noises = QUICK_NOISES if quick else NOISES
    return [(noise, seed) for noise in noises for seed in test_seeds(ROLLS, quick)]


def installed_umap():
    """The UMAP package, or None."""
    try:
        import umap
    except ImportError:
        return None
    return umap


def embed(method, setting, X, D):
    """The 2-D map of one method, made as in the notebook."""
    if method == "PCA":
        return PCA(n_components=2, svd_solver="full", random_state=SEED).fit_transform(X)
    if method == "Classical MDS":
        return flat_map(D)  # classical scaling of the straight distances
    if method == "LLE":
        model = LocallyLinearEmbedding(
            n_neighbors=setting,
            n_components=2,
            method="standard",
            eigen_solver="dense",
            random_state=SEED,
        )
    elif method == "Isomap":
        model = Isomap(n_neighbors=setting, n_components=2)
    elif method == "t-SNE":
        model = TSNE(
            n_components=2,
            perplexity=setting,
            init="pca",
            learning_rate="auto",
            random_state=SEED,
        )
    else:
        model = installed_umap().UMAP(
            n_components=2, n_neighbors=setting, min_dist=UMAP_MIN_DIST, random_state=SEED
        )
    with warnings.catch_warnings():
        # With a fixed random_state UMAP says that it uses one thread only, which is wanted.
        warnings.filterwarnings("ignore", message="n_jobs value", category=UserWarning)
        # umap 0.6 announces other defaults; the old ones, which it still uses, are kept.
        warnings.filterwarnings("ignore", message="compatibility_layout", category=FutureWarning)
        # With 3 or 4 neighbours the graph can be in pieces. Isomap says so and joins them.
        warnings.filterwarnings("ignore", message="The number of connected components")
        return model.fit_transform(X)


def run(noise, seed, quick):
    shape = make("roll", QUICK_N if quick else N, noise, seed)
    X, D = shape.points, distances(shape.points)

    def row(method, setting, M, answer=None, status="ok"):
        measured = M is not None
        return {
            "noise": noise,
            "seed": seed,
            "method": method,
            "setting": setting,
            "map_error": map_error(M, shape.flat) if measured else None,
            "trust": trustworthiness(D, M, 10) if measured else None,
            "continuity": continuity(D, M, 10) if measured else None,
            "answer": answer,
            "status": status,
        }

    rows = []
    for method, settings in (QUICK_SETTINGS if quick else SETTINGS).items():
        if method == "UMAP" and installed_umap() is None:
            rows.append(row(method, None, None, status="not installed"))
            continue
        rows += [row(method, s, embed(method, s, X, D)) for s in settings]
    result = unroll(X)
    rows.append(row("unroll", None, result.chosen.map, answer=result.answer))
    return {"methods.csv": table(FILES["methods.csv"], rows)}
