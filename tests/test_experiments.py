"""The experiments: sizes, seeds, the quick run, and rows computed a second way.

Jobs run in this process with fewer points than in the full run, except where the numbers of the
lab notebook are checked.
"""

import json
import re
import sys

import numpy as np
import pytest
from scipy.sparse.csgraph import shortest_path
from scipy.spatial.distance import pdist, squareform
from sklearn.datasets import make_swiss_roll
from sklearn.decomposition import PCA
from sklearn.manifold import trustworthiness
from sklearn.neighbors import kneighbors_graph

import common
import digits
import limits
import luck
import methods
import one_edge
import repair
import run
import shapes
import simple
import size
import trust
from unroll.graph import mutual, pieces, plain
from unroll.maps import flat_map
from unroll.repair import FITS, THREAD, unroll
from unroll.shapes import Shape

MODULES = (one_edge, luck, repair, limits, trust, simple, shapes, methods, digits, size)


def lines(module, result):
    """The rows of the only file of an experiment, as dicts."""
    ((file, columns),) = module.FILES.items()
    return [dict(zip(columns, row)) for row in result[file]]


def smaller(monkeypatch, module, n):
    """Run full-size job code of an experiment on n points."""
    monkeypatch.setattr(module, "N", n)


# Sizes and seeds.


def test_the_sizes_of_the_full_and_of_the_quick_run():
    full = [100, 101, 500, 2625, 2625, 3050, 350, 40, 6, 140]
    assert [len(m.jobs(False)) for m in MODULES] == full
    assert [len(m.jobs(True)) for m in MODULES] == [2, 3, 4, 16, 16, 20, 14, 2, 3, 4]
    assert luck.KS == simple.KS == tuple(range(2, 25))
    assert simple.RADII == pytest.approx(np.arange(5, 21) / 10)
    assert repair.NOISES == (0.0, 0.1, 0.3, 0.5, 1.0)
    assert (repair.CUT_ROLLS, repair.CUT_KS, shapes.SEEDS) == (30, (8, 12), 50)
    assert size.SIZES == (250, 500, 1000, 2000) and size.NOISES == (0.3, 1.0)
    assert (methods.ROLLS, methods.NOISES, digits.N) == (20, (0.03, 0.3), 1000)
    assert one_edge.ADDED == (1, 2, 4, 8) and one_edge.K == 10
    assert limits.FITS_TRIED == pytest.approx(np.arange(2, 13) / 1000)
    assert limits.THREADS_TRIED == (0.2, 0.25, 0.3, 1 / 3, 0.4, 0.5, 1.0)


def test_tuning_and_test_seeds_never_mix():
    assert not set(common.TUNING_SEEDS) & set(common.TEST_SEEDS)
    assert common.NOTEBOOK_SEED not in [*common.TUNING_SEEDS, *common.TEST_SEEDS]
    for quick in (True, False):
        tuning = {seed for _, seed in limits.jobs(quick)}
        test = {seed for _, seed in trust.jobs(quick)}
        assert not tuning & test
        if not quick:
            assert tuning == set(range(2000, 2050)) and test == set(range(1000, 1050))
            large = {seed for (_, n, _), seed in limits.jobs(False) if n == 500}
            assert large == set(range(2000, 2025))
    for module in (one_edge, repair, simple, shapes, methods, size):
        assert {seed for _, seed in module.jobs(False)} <= set(common.TEST_SEEDS)
    assert luck.jobs(False) == [(0.03, 42), *((0.03, seed) for seed in range(1000, 1100))]
    # The simple ways get the very same data as the repair and as the test of trust.
    rolls = {(("roll", 500, noise), seed) for noise, seed in repair.jobs(False)}
    assert set(simple.jobs(False)) == rolls | set(trust.jobs(False))
    assert [seed for _, seed in digits.jobs(False)] == [42, *range(1000, 1005)]


# The command and its files.


def read(folder):
    """Every CSV file of a folder; of size.csv without the seconds, its last column."""
    files = {path.name: path.read_bytes() for path in sorted(folder.glob("*.csv"))}
    if "size.csv" in files:
        files["size.csv"] = [line.rsplit(b",", 1)[0] for line in files["size.csv"].splitlines()]
    return files


def test_quick_gives_the_same_files_with_1_and_2_processes(tmp_path, monkeypatch):
    # One real --quick job of each experiment (two where rows must stay in job order).
    some = {
        one_edge: [("roll", 3000)],
        luck: [(0.03, 3000), (0.03, 3001)],
        repair: [(0.5, 3000)],
        simple: [(("roll", 100, 0.5), 3000), (("bowl", 100, 0.1), 3001)],
        limits: [(("roll", 100, 0.5), 3000), (("bowl", 100, 0.1), 3001)],
        trust: [(("roll", 100, 0.5), 3002)],
        shapes: [(("s", 0.1), 3000)],
        methods: [(0.3, 3000)],
        digits: [("digits", 3000)],
        size: [((150, 0.3), 3000)],
    }
    for module, jobs in some.items():
        monkeypatch.setattr(module, "jobs", lambda quick, jobs=jobs: jobs)
    # UMAP takes half a minute to start in every process. Here a stand-in that cannot be
    # imported takes its place, in this process and in the workers.
    (tmp_path / "umap.py").write_text("raise ImportError('left out of this test')\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "umap", raising=False)
    for processes in (1, 2):
        out = tmp_path / str(processes)
        assert run.main(["--quick", "--out", str(out), "--processes", str(processes)]) == 0

    one = read(tmp_path / "1")
    assert one == read(tmp_path / "2")
    assert set(one) == {file for module in MODULES for file in module.FILES}
    for module in MODULES:
        for file, columns in module.FILES.items():
            text = (tmp_path / "1" / file).read_bytes()
            assert b"\r" not in text
            assert text.decode().splitlines()[0] == ",".join(columns)
    assert "UMAP,,,,,,not installed" in (tmp_path / "2" / "methods.csv").read_text()
    setup = json.loads((tmp_path / "2" / "setup.json").read_text(encoding="utf-8"))
    assert sorted(setup) == sorted(run.EXPERIMENTS)
    assert all(entry["quick"] and entry["seconds"] >= 0 for entry in setup.values())
    assert setup["size"]["processes"] == 1 and setup["repair"]["processes"] == 2


def test_a_failing_job_is_named_and_the_old_files_stay(tmp_path, monkeypatch, capsys):
    def broken(data, seed, quick):
        raise ZeroDivisionError("boom")

    monkeypatch.setattr(luck, "run", broken)
    (tmp_path / "luck.csv").write_text("old\n", encoding="utf-8")
    code = run.main(["--quick", "--only", "luck", "--processes", "1", "--out", str(tmp_path)])
    assert code == 1
    message = capsys.readouterr().err
    assert "luck failed for data 0.03, seed 42: ZeroDivisionError: boom" in message
    assert (tmp_path / "luck.csv").read_text(encoding="utf-8") == "old\n"
    assert not (tmp_path / "setup.json").exists()


def test_values_in_the_files_and_names_on_the_command_line():
    values = (np.float64(1 / 3), 7, None, "a b", 5.96e-5, 0.0)
    cells = [run.cell(v) for v in values]
    assert cells == ["0.333333", "7", "", "a b", "5.960000e-05", "0.000000"]
    with pytest.raises(SystemExit):
        run.parse(["--only", "luck,nothing"])
    assert run.parse(["--only", "size,luck"]).names == ["luck", "size"]
    assert run.parse([]).processes == 4 and run.parse([]).out.name == "results"
    assert run.parse(["--quick"]).out.name == "results_quick"
    assert run.EXPERIMENTS[-1] == "size"


# Rows computed a second way, without the helpers of the experiments.


def second_way(X, k):
    """Distances and the plain graph of scikit-learn, ways of scipy."""
    D = squareform(pdist(X))
    marks = kneighbors_graph(X, k).toarray() > 0
    edges = marks | marks.T
    return D, edges, shortest_path(np.where(edges, D, 0), directed=False)


def error_and_misfit(W, flat):
    M = flat_map(W)
    on_map, true = pdist(M), pdist(flat)
    scale = on_map @ true / (on_map @ on_map)
    r = np.corrcoef(W[np.triu_indices(len(W), 1)], on_map)[0, 1]
    return np.linalg.norm(scale * on_map - true) / np.linalg.norm(true), 1 - r**2


def lab_roll(n, noise, seed):
    """The roll as the notebook makes it, with its true flat sheet."""
    X, t = make_swiss_roll(n, noise=noise, random_state=seed)
    s = (t * np.sqrt(1 + t**2) + np.arcsinh(t)) / 2
    height = 21 * np.random.RandomState(seed).uniform(size=(2, n))[1]
    return X, np.column_stack([s, height])


def test_rows_of_repair_computed_a_second_way(monkeypatch):
    smaller(monkeypatch, repair, 300)
    rows = lines(repair, repair.run(0.1, 1000, False))
    X, flat = lab_roll(300, 0.1, 1000)
    D, edges, W = second_way(X, 8)
    T = squareform(pdist(flat))
    error, value = error_and_misfit(W, flat)
    (plain8,) = [row for row in rows if (row["k"], row["repair"]) == (8, "plain")]
    assert (plain8["map_error"], plain8["misfit"]) == pytest.approx((error, value))
    assert plain8["edges"] == edges.sum() // 2
    wrong = edges & (T > 2 * D) & (T - D > np.median(D[edges]))
    assert plain8["wrong_left"] == wrong.sum() // 2 and plain8["right_removed"] == 0
    true_way = np.linalg.norm((W - T)[np.triu_indices(300, 1)]) / np.linalg.norm(pdist(flat))
    assert plain8["way_error"] == pytest.approx(true_way)

    # Right edges removed are counted against the plain graph with the same k.
    (mutual20,) = [row for row in rows if (row["k"], row["repair"]) == (20, "mutual")]
    D20, edges20, _ = second_way(X, 20)
    marks = kneighbors_graph(X, 20).toarray() > 0
    right = edges20 & ~((T > 2 * D20) & (T - D20 > np.median(D20[edges20])))
    assert mutual20["links"] == 0
    assert mutual20["right_removed"] == (right & ~(marks & marks.T)).sum() // 2 > 0

    (truth8,) = [row for row in rows if (row["k"], row["repair"]) == (8, "truth")]
    assert truth8["wrong_left"] == 0 and truth8["right_removed"] == 0
    assert truth8["edges"] == plain8["edges"] - plain8["wrong_left"] + truth8["links"]
    assert [row["repair"] for row in rows[-5:]] == ["truth"] * 3 + ["cut"] * 2
    assert [row["k"] for row in rows[-2:]] == [8, 12]
    assert sum(row["chosen"] for row in rows) == 1 == sum(row["usual"] for row in rows)


def test_only_the_first_30_rolls_are_cut(monkeypatch):
    smaller(monkeypatch, repair, 100)
    monkeypatch.setattr(repair, "cut_busiest", lambda D, edges, most: edges)
    for seed, cuts in ((1029, 2), (1030, 0)):
        rows = lines(repair, repair.run(0.1, seed, False))
        assert sum(row["repair"] == "cut" for row in rows) == cuts
        assert len(rows) == 15 + 3 + cuts


def test_the_simple_graphs():
    D = squareform(pdist(common.make("roll", 200, 0.1, 1000).points))
    made = {(way, setting): edges for way, setting, edges in simple.graphs(D)}
    assert len(made) == 2 * 23 + 16
    for k in (2, 8, 20):
        np.testing.assert_array_equal(made["usual", k], plain(D, k))
        np.testing.assert_array_equal(made["both", k], mutual(D, k))
    # The radius 1 is the smallest one without separate pieces.
    longest = D[made["radius", 1.0]].max()
    assert pieces(made["radius", 1.0]).max() == 0
    assert pieces((D < longest) & (D > 0)).max() > 0
    np.testing.assert_array_equal(made["radius", 2.0], (D <= 2 * longest) & (D > 0))


def test_rows_of_simple_are_those_of_the_repair(monkeypatch):
    # With one setting for each way there is nothing to pick: both files measure the same graphs.
    monkeypatch.setattr(simple, "KS", (8,))
    monkeypatch.setattr(simple, "RADII", (1.5,))
    monkeypatch.setattr(repair, "CUT_ROLLS", 0)
    smaller(monkeypatch, repair, 300)
    same = ("links", "misfit", "map_error", "trusted")
    trusted = []
    for noise, seed in ((0.0, 1000), (0.5, 1001)):
        rows = lines(repair, repair.run(noise, seed, False))
        found = {r["way"]: r for r in lines(simple, simple.run(("roll", 300, noise), seed, False))}
        assert list(found) == ["usual", "both", "radius"]
        for way, name in (("usual", "plain"), ("both", "mutual")):
            (row,) = [r for r in rows if (r["k"], r["repair"]) == (8, name)]
            assert [found[way][key] for key in same] == [row[key] for key in same]
            assert found[way]["busiest"] == (row["busiest"] if row["misfit"] <= FITS else None)
            assert found[way]["smallest"] == found[way]["chosen"] == 1
            trusted.append(row["trusted"])
    assert set(trusted) == {0, 1}
    # Only a shape with a flat truth has a map error.
    assert all(r["map_error"] is None for r in lines(simple, simple.run(("bowl", 60, 0), 1, False)))


def test_of_each_simple_way_two_graphs_are_saved():
    def graph(misfit, trusted):
        return {"misfit": misfit, "trusted": trusted}

    # The smallest misfit hangs on one edge: the rule takes the best graph that can be trusted.
    small, kept, other = graph(0.001, 0), graph(0.003, 1), graph(0.004, 1)
    assert simple.picked([other, small, kept]) == [
        {"misfit": 0.001, "trusted": 0, "smallest": 1, "chosen": 0},
        {"misfit": 0.003, "trusted": 1, "smallest": 0, "chosen": 1},
    ]
    # Without a map to trust both are the same graph.
    assert [r["misfit"] for r in simple.picked([graph(0.3, 0), graph(0.2, 0)])] == [0.2]


def test_the_lab_numbers_of_seed_42_come_out_of_luck():
    rows = {row["k"]: row for row in lines(luck, luck.run(0.03, 42, False))}
    assert list(rows) == list(luck.KS) and rows[8]["noise"] == 0.03
    assert f"{rows[8]['map_error']:.4f}" == "0.0280"  # printed in the notebook
    assert f"{rows[10]['map_error']:.4f}" == "0.3661"
    assert rows[8]["wrong"] == 0 and rows[10]["wrong"] > 0
    assert rows[8]["pieces"] == 1 < rows[2]["pieces"]  # counted before they are joined
    D, edges, W = second_way(make_swiss_roll(500, noise=0.03, random_state=42)[0], 10)
    assert rows[10]["misfit"] == pytest.approx(error_and_misfit(W, lab_roll(500, 0.03, 42)[1])[1])


def ways_that_use(D, edges, chosen):
    """Share of the pairs whose shortest way passes one of the chosen edges, one way at a time."""
    via = shortest_path(np.where(edges, D, 0), directed=False, return_predecessors=True)[1]
    used = 0
    for start in range(len(D)):
        for here in range(start + 1, len(D)):
            while here != start:
                if frozenset((here, via[start, here])) in chosen:
                    used += 1
                    break
                here = via[start, here]
    return used / (len(D) * (len(D) - 1) / 2)


def test_one_edge_rows(monkeypatch):
    smaller(monkeypatch, one_edge, 200)
    rows = lines(one_edge, one_edge.run("roll", 1003, False))
    assert [row["added"] for row in rows] == [0, 1, 2, 4, 8]
    assert [row["wrong"] for row in rows] == [0, 1, 2, 4, 8]
    assert [row["edges"] - rows[0]["edges"] for row in rows] == [0, 1, 2, 4, 8]
    assert rows[0]["share_of_pairs"] == 0 and rows[0]["length"] is None
    assert rows[1]["true_way"] > 2 * rows[1]["length"]
    assert rows[1]["map_error"] > rows[0]["map_error"]

    shape = common.make("roll", 200, 0.03, 1003)
    D, T = squareform(pdist(shape.points)), shape.ways
    clean, _ = common.without_wrong(D, T, 10)
    pairs, from_k = one_edge.wrong_pairs(D, T, 8)
    pairs = np.random.default_rng([one_edge.TAG, 1003]).permutation(pairs)
    edges, chosen = clean.copy(), set()
    for a, b in pairs[:4]:
        edges[a, b] = edges[b, a] = True
        chosen.add(frozenset((a, b)))
    assert rows[3]["share_of_pairs"] == pytest.approx(ways_that_use(D, edges, chosen))
    assert rows[1]["from_k"] == from_k


def test_pieces_are_joined_with_right_edges_only():
    # Two groups on a line, far apart. The nearest pair between them (9, 10) is made a short
    # cut: its true way is long. So the link must be the next shortest pair.
    place = np.concatenate([np.arange(10.0), np.arange(100.0, 110.0)])
    D = np.abs(place[:, None] - place)
    T = D.copy()
    T[9, 10] = T[10, 9] = 1000
    edges, links = common.without_wrong(D, T, 3)
    across = np.argwhere(edges[:10, 10:])
    assert links == len(across) == 1
    assert across.tolist() in ([[8, 0]], [[9, 1]])


# The truth measures, it never chooses.


def with_other_truth(monkeypatch, module):
    """The same points, but the true places are swapped among them."""

    def other(*arguments):
        shape = common.make(*arguments)
        if shape.ways is None:
            return shape
        order = np.random.default_rng(0).permutation(len(shape.points))
        flat = None if shape.flat is None else shape.flat[order]
        return Shape(shape.points, shape.color, flat, shape.ways[np.ix_(order, order)])

    monkeypatch.setattr(module, "make", other)


@pytest.mark.parametrize(
    "module, data, same",
    [
        (repair, 0.5, ("k", "repair", "misfit", "busiest", "usual", "chosen", "answer")),
        (shapes, ("roll", 0.1), ("k", "repair", "misfit", "busiest", "usual", "chosen", "answer")),
        (limits, ("roll", 200, 0.5), ("k", "repair", "misfit", "busiest", "best_plain")),
        (size, (200, 1.0), ("graph", "k", "repair", "misfit", "answer")),
    ],
)
def test_the_truth_is_not_used_for_choosing(monkeypatch, module, data, same):
    if hasattr(module, "N"):
        smaller(monkeypatch, module, 200)
    before = lines(module, module.run(data, 1001, False))
    with_other_truth(monkeypatch, module)
    after = lines(module, module.run(data, 1001, False))

    def chosen(rows):
        # The graphs made with the truth are expected to change.
        own = [r for r in rows if r.get("repair") not in ("truth",) and r.get("graph") != "truth"]
        return [[row[column] for column in same] for row in own]

    assert chosen(before) == chosen(after)
    assert before[0]["map_error"] != after[0]["map_error"]


# The rule, and the choice of the limits.


@pytest.mark.parametrize(
    "name, noise, seed, answer",
    [("s", 0.1, 1000, "fits"), ("roll", 0.1, 1000, "repaired"), ("bowl", 0.1, 1000, "no map")],
)
def test_decide_with_the_limits_of_the_package_is_the_rule_of_unroll(name, noise, seed, answer):
    shape = common.make(name, 300, noise, seed)
    D = squareform(pdist(shape.points))
    rows = [common.line(c, shape) for c in common.each_candidate(shape.points, D)]
    assert len(rows) == 15
    result = unroll(shape.points)
    row, said = common.decide(rows)
    assert said == result.answer and (answer is None or said == answer)
    assert (row["k"], row["repair"]) == (result.chosen.k, result.chosen.repair)
    assert row["misfit"] == result.chosen.misfit
    common.mark_choice(rows)
    (usual,) = [r for r in rows if r["usual"]]
    assert (usual["k"], usual["repair"]) == (result.plain.k, "plain")
    # The same lines as text, as they come from a file, and only those that limits.py saves.
    saved = limits.lines_of_run((name, 300, noise), seed)
    text = [{key: str(value) for key, value in r.items()} for r in saved]
    again, said_again = common.decide(text, FITS, THREAD)
    assert said_again == said and again["misfit"] == str(row["misfit"])


def test_the_lines_of_a_tuning_run(monkeypatch):
    data, seed = ("window", 300, 0.1), 2000
    shape = common.make("window", 300, 0.1, seed)
    D = squareform(pdist(shape.points))
    every = [common.line(c, shape) for c in common.each_candidate(shape.points, D)]
    saved = limits.lines_of_run(data, seed)
    best = min((r for r in every if r["repair"] == "plain"), key=lambda r: r["misfit"])
    wanted = [r for r in every if r["misfit"] <= 0.012 or r is best]
    assert [(r["k"], r["repair"]) for r in saved] == [(r["k"], r["repair"]) for r in wanted]
    assert len(saved) < 15
    assert [r["misfit"] for r in saved if r["best_plain"]] == [best["misfit"]]
    assert {r["right_maps"] for r in saved} == {sum(r["map_error"] <= 0.1 for r in every)}
    assert (saved[0]["shape"], saved[0]["n"], saved[0]["noise"], saved[0]["seed"]) == (*data, seed)
    # Right maps are counted over all 15, also over those that are not saved.
    monkeypatch.setattr(limits, "FITS_TRIED", (0.0,))
    (only,) = limits.lines_of_run(data, seed)
    assert only["best_plain"] and only["right_maps"] == saved[0]["right_maps"] > 0


def made_run(seed, repair_, misfit, busiest, error):
    """One run by hand: a usual graph that never fits and one repaired graph."""
    same = {"shape": "roll", "n": "100", "noise": "0.1", "seed": str(seed), "k": "8", "links": "0"}
    bad = {"repair": "plain", "misfit": "0.5", "busiest": "0.1", "map_error": "0.6"}
    other = {"repair": repair_, "misfit": misfit, "busiest": busiest, "map_error": error}
    return [same | bad, same | other]


def test_choose_limits_on_a_table_made_by_hand():
    # Right maps at misfit 0.003 and 0.005 (thread 0.28); wrong maps at 0.007, and at 0.005
    # with a busiest edge of 0.45.
    rows = []
    for seed, misfit, busiest, error in (
        (2000, "0.003", "0.1", "0.05"),
        (2001, "0.005", "0.28", "0.1"),  # a map error of exactly 0.1 is still right
        (2002, "0.007", "0.1", "0.3"),
        (2003, "0.005", "0.45", ""),  # no flat map: never right
    ):
        rows += made_run(seed, "mutual", misfit, busiest, error)
    tried = {(f, t): (right, wrong) for f, t, right, wrong in limits.try_limits(rows)}
    assert len(tried) == 77
    assert tried[0.002, 1.0] == (0, 0) and tried[0.003, 0.2] == (1, 0)
    assert tried[0.005, 0.25] == (1, 0) and tried[0.005, 0.3] == (2, 0)
    assert tried[0.005, 0.5] == (2, 1) and tried[0.007, 0.3] == (2, 1)
    assert limits.choose_limits(rows) == (0.005, 0.3)
    # One wrong map among 200 trusted ones is allowed, one among 199 is not.
    wrong = made_run(2004, "mutual", "0.004", "0.1", "0.3")
    many = []
    for noise in range(199):
        run_ = made_run(2000, "mutual", "0.012", "0.1", "0.05")
        many += [row | {"noise": str(noise)} for row in run_]
    assert limits.choose_limits(many + wrong) == (0.012, 0.2)
    assert limits.choose_limits(many[2:] + wrong) != (0.012, 0.2)


def test_the_limits_are_never_chosen_on_test_rolls():
    for seed in (1000, 1049, 42):
        with pytest.raises(ValueError, match="tuning"):
            limits.choose_limits(made_run(seed, "mutual", "0.003", "0.1", "0.05"))


# The other experiments.


def test_shapes_rows(monkeypatch):
    smaller(monkeypatch, shapes, 200)
    rows = lines(shapes, shapes.run(("pictures", 0.05), 1000, False))
    assert len(rows) == 15 and sum(row["chosen"] for row in rows) == 1
    assert all(row["map_error"] is None and row["way_error"] is None for row in rows)
    assert all(row["edges_removed"] == 0 for row in rows if row["repair"] == "plain")
    assert any(row["edges_removed"] > 0 for row in rows)
    (chosen,) = [row for row in rows if row["chosen"]]
    assert 0.8 < chosen["r2_turn"] <= 1 and 0.5 < chosen["r2_tilt"] <= 1
    assert {(row["shape"], row["noise"]) for row in rows} == {("pictures", 0.05)}
    five = ("roll", "s", "bowl", "tube", "window")
    assert shapes.KINDS == (*((name, 0.1) for name in five), ("pictures", 0.0), ("pictures", 0.05))


def test_r_squared_is_1_for_a_straight_line_fit():
    M = np.random.default_rng(0).standard_normal((20, 2))
    assert shapes.r_squared(M, 3 + 2 * M[:, 0] - M[:, 1]) == pytest.approx(1)
    assert shapes.r_squared(M, np.random.default_rng(1).standard_normal(20)) < 0.5


def test_methods_see_the_same_points_and_every_setting_of_the_notebook(monkeypatch):
    seen, made = [], {}

    class StandIn:
        def __init__(self, **options):
            made.update(options)

        def fit_transform(self, X):
            seen.append(X)
            return X[:, :2]

    monkeypatch.setitem(sys.modules, "umap", type("Umap", (), {"UMAP": StandIn}))
    real_embed = methods.embed

    def spying(method, setting, X, D):
        seen.append(X)
        return real_embed(method, setting, X, D)

    monkeypatch.setattr(methods, "embed", spying)
    monkeypatch.setattr(methods, "QUICK_N", 100)
    monkeypatch.setattr(methods, "QUICK_SETTINGS", methods.SETTINGS | {"t-SNE": (2,)})
    rows = lines(methods, methods.run(0.3, 3000, True))
    assert all(X is seen[0] for X in seen)
    np.testing.assert_array_equal(seen[0], common.make("roll", 100, 0.3, 3000).points)
    assert made == {"n_components": 2, "n_neighbors": 30, "min_dist": 0.1, "random_state": 42}
    assert [r["method"] for r in rows].count("LLE") == 9 and rows[-1]["method"] == "unroll"
    assert rows[-1]["answer"] in ("fits", "repaired", "no map")
    pca = PCA(2, svd_solver="full").fit_transform(seen[0])
    kept = trustworthiness(seen[0], pca, n_neighbors=10)
    assert rows[0]["method"] == "PCA" and rows[0]["trust"] == pytest.approx(kept)

    notebook = methods.__file__.replace("experiments", "notebooks")
    notebook = notebook.replace("methods.py", "original_notebook.ipynb")
    with open(notebook, encoding="utf-8") as file:
        code = "".join("".join(cell["source"]) for cell in json.load(file)["cells"])
    grids = {"LLE_K": "LLE", "ISOMAP_K": "Isomap", "UMAP_K": "UMAP", "TSNE_PERP": "t-SNE"}
    for name, method in grids.items():
        given = re.search(rf"^{name}\s*=\s*\(([\d, ]+)\)", code, re.MULTILINE)[1]
        assert {int(number) for number in given.split(",")} <= set(methods.SETTINGS[method]), name


def test_without_umap_the_other_methods_run_and_the_file_says_so(monkeypatch):
    monkeypatch.setitem(sys.modules, "umap", None)  # importing it now raises ImportError
    monkeypatch.setattr(methods, "QUICK_N", 100)
    rows = lines(methods, methods.run(0.03, 3000, True))
    (missing,) = [row for row in rows if row["method"] == "UMAP"]
    assert missing["status"] == "not installed" and missing["map_error"] is None
    others = [row for row in rows if row is not missing]
    assert len(others) == 6 and all(row["status"] == "ok" for row in others)
    assert all(0 <= row["trust"] <= 1 and row["map_error"] > 0 for row in others)


def test_digits_rows(monkeypatch):
    lab = digits.sample(1000, 42)
    assert lab.shape == (1000, 60)  # as printed in the notebook
    assert lab.mean(axis=0) == pytest.approx(0, abs=1e-12)
    assert not np.array_equal(lab, digits.sample(1000, 1000))
    monkeypatch.setattr(digits, "QUICK_N", 100)
    rows = lines(digits, digits.run("digits", 3000, True))
    assert [(r["method"], r["dims"]) for r in rows] == [
        (method, dims) for method in ("unroll", "isomap") for dims in range(1, 11)
    ]
    misfits = [r["misfit"] for r in rows[:10]]
    assert misfits[0] > misfits[1] > misfits[9]
    result = unroll(digits.sample(100, 3000))
    assert rows[1]["misfit"] == pytest.approx(result.chosen.misfit)
    assert rows[1]["answer"] == result.answer and rows[11]["answer"] is None


def test_size_rows():
    rows = lines(size, size.run((500, 0.3), 1000, False))
    assert [row["graph"] for row in rows] == ["plain", "chosen", "truth", "truth", "truth"]
    assert [row["k"] for row in rows[2:]] == [8, 12, 20]
    result = unroll(common.make("roll", 500, 0.3, 1000).points)
    assert result.answer == "repaired"  # so the usual map and the chosen one differ
    assert rows[0]["misfit"] == result.plain.misfit
    assert rows[1]["misfit"] == result.chosen.misfit
    assert {row["answer"] for row in rows} == {result.answer}
    assert rows[0]["seconds"] > 0 and {row["n"] for row in rows} == {500}
    assert len(size.jobs(False)) == 4 * 2 * 20 - 2 * 10


def test_workers_start_fresh_on_every_system(monkeypatch):
    """A copy of a process that has used threads can hang (it did, on Linux with Python 3.13)."""
    asked = []

    class Context:
        def Pool(self, processes, initializer):
            asked.append((processes, initializer))
            return "the workers"

    monkeypatch.setattr(
        run.multiprocessing, "get_context", lambda way: asked.append(way) or Context()
    )
    assert run.start_workers(3) == "the workers"
    assert asked == ["spawn", (3, run.ignore_ctrl_c)]
