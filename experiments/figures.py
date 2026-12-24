"""The figures: results/figures/*.png, 1600 pixels wide, made to be shown at 800.

python experiments/figures.py [--results results]

Sizes below are pixels at 800 wide. Each figure function returns a matplotlib Figure. story.png
and pictures.png need points, not only numbers: they make one roll or one set of pictures again,
with the seed that the CSV file names.
"""

import argparse
import io
import sys
from pathlib import Path

import numpy as np
from matplotlib import style
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator, NullFormatter
from mpl_toolkits.mplot3d.art3d import Line3DCollection
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT / "src"))  # the experiment modules import the package

import simple  # noqa: E402
from common import make, measure  # noqa: E402
from report import (  # noqa: E402
    GOOD,
    NOTEBOOK_K,
    ROLES,
    ReportError,
    errors,
    grouped,
    is_candidate,
    is_good,
    luck_rows,
    points_used,
    repair_runs,
    roles,
    same_number,
    shape_runs,
    short,
    test_rows,
    usual_and_chosen,
)
from shapes import r_squared  # noqa: E402
from unroll.graph import distances, join, plain, traffic, ways, wrong_edges  # noqa: E402
from unroll.maps import map_error  # noqa: E402
from unroll.repair import FITS, unroll  # noqa: E402

TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, DARK, WRONG = "#257de0", "#0d366b", "#e34948"
ALONG_SHEET = LinearSegmentedColormap.from_list("along the sheet", ["#b7d3f6", DARK])
# Role: colour, dashes, width. Drawn in this order.
LINES = {
    "notebook": (MUTED, (0, (1.5, 1.5)), 2),
    "usual": ("#f47230", "-", 2.5),
    "both": ("#1baf7a", (0, (6, 1.5, 1.5, 1.5)), 2.5),
    "tool": (BLUE, "-", 2.5),
    "hand": ("#999999", (0, (4, 3)), 2),
}

WIDTH = 800
POINT = 0.72  # one pixel, in the points that matplotlib counts in (8 inches are 800 pixels)
STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "text.color": TEXT,
    "axes.labelcolor": MUTED,
    "axes.labelsize": 8.5,
    "axes.edgecolor": GRID,
    "axes.linewidth": POINT,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "xtick.minor.size": 0,
    "ytick.minor.size": 0,
    "grid.color": GRID,
    "grid.linewidth": POINT,
    "lines.linewidth": 2 * POINT,
}


# What all figures share.


def new_figure(height, title):
    figure = Figure(figsize=(8, height / 100), dpi=200, facecolor="white")
    write(figure, 12, 22, title, size=10.5, weight="bold")
    return figure


def write(figure, x, y, text, **options):
    """Text at x pixels from the left and y pixels from the top."""
    height = 100 * figure.get_figheight()
    options = {"va": "center"} | options
    figure.text(x / WIDTH, 1 - y / height, text, **options)


def panel(figure, left, top, width, height, **options):
    """Axes at a place given in pixels from the top left corner."""
    total = 100 * figure.get_figheight()
    place = (left / WIDTH, 1 - (top + height) / total, width / WIDTH, height / total)
    return figure.add_axes(place, **options)


def label(axes, x, y, text, right=0, up=0, **options):
    """Text moved some pixels away from the point (x, y) of the data."""
    options = {"ha": "left", "va": "center", "size": 8, "color": TEXT} | options
    offset = (right * POINT, up * POINT)
    axes.annotate(
        text, (x, y), offset, textcoords="offset points", annotation_clip=False, **options
    )


# The story: one roll, its usual map and its repaired map.


def story_runs(folder):
    """Test rolls with a good repair whose usual map is bad, even with the best of many settings.

    Yields (noise, seed, neighbours of the usual map). Noisy rolls come first: a roll without noise
    is not what data looks like.
    """
    runs = repair_runs(folder)
    for noise in sorted(runs, key=lambda x: (x == 0, x)):
        for seed, run in runs[noise].items():
            found = roles(run)
            if (
                found["tool"]["answer"] == "repaired"
                and not is_good(found["usual"]["map_error"])
                and is_good(found["tool"]["map_error"])
            ):
                yield noise, seed, found["usual"]["setting"]


def worst_wrong_edge(D, T, edges):
    """(i, j, share of all ways) of the wrong edge that most ways use; None without one."""
    bad = wrong_edges(edges, D, T)
    if not bad.any():
        return None
    load = np.where(bad, traffic(*ways(D, edges, via=True)), -1)
    i, j = np.unravel_index(np.argmax(load), load.shape)
    return int(i), int(j), float(load[i, j])


def story_data(folder):
    """The first roll of story_runs, made again, with its two maps and its wrong edge."""
    n = points_used(folder, "repair")
    for noise, seed, k in story_runs(folder):
        shape = make("roll", n, noise, seed)
        D = distances(shape.points)
        usual = measure(D, k, "plain", join(D, plain(D, k)))
        result = unroll(shape.points)
        before = map_error(usual.map, shape.flat)
        after = map_error(result.chosen.map, shape.flat)
        if result.answer != "repaired" or is_good(before) or not is_good(after):
            raise ReportError(
                f"story.png: seed {seed}, noise {noise:g} does not give what the CSV files say. "
                "Make them again with: python experiments/run.py --only repair,simple"
            )
        edge = worst_wrong_edge(D, shape.ways, usual.edges)
        if edge is not None:
            return {
                "noise": noise,
                "seed": seed,
                "shape": shape,
                "usual": usual,
                "repaired": result.chosen,
                "errors": (before, after),
                "edge": edge,
            }
    raise ReportError("story.png: no test roll has a bad usual map and a good repaired map")


def draw_roll(axes, shape, edges, edge):
    X = shape.points
    i, j = np.nonzero(np.triu(edges))
    lines = np.stack([X[i], X[j]], axis=1)
    axes.add_collection3d(Line3DCollection(lines, colors="#999999", linewidths=0.3, alpha=0.35))
    axes.scatter(*X.T, c=shape.color, cmap=ALONG_SHEET, s=8, linewidths=0, depthshade=False)
    a, b, _ = edge
    axes.plot(*X[[a, b]].T, color=WRONG, lw=4.5 * POINT, marker="o", ms=5 * POINT, gid="wrong")
    for axis, values in zip((axes.set_xlim, axes.set_ylim, axes.set_zlim), X.T):
        axis(values.min(), values.max())
    axes.set_box_aspect(np.ptp(X, axis=0), zoom=1.25)
    axes.view_init(elev=12, azim=-68)
    axes.set_axis_off()


def upright(M, color):
    """The map with its long side upright, and the colour getting darker upwards."""
    x, y = M[:, 1], M[:, 0]
    if np.corrcoef(y, color)[0, 1] < 0:
        y = -y
    return np.column_stack([x, y])


def draw_maps(figure, places, maps, color):
    """Both maps at the same scale, so that their sizes can be compared."""
    maps = [upright(M, color) for M in maps]
    widths = np.array([np.ptp(M, axis=0) for M in maps]).max(axis=0)
    for (name, left), M in zip(places, maps):
        axes = panel(figure, left, 92, 220, 300)
        middle = (M.max(axis=0) + M.min(axis=0)) / 2
        units = 1.06 * max(widths[0] / 220, widths[1] / 300)  # of the map for one pixel
        axes.set_xlim(middle[0] - 110 * units, middle[0] + 110 * units)
        axes.set_ylim(middle[1] - 150 * units, middle[1] + 150 * units)
        axes.scatter(*M.T, c=color, cmap=ALONG_SHEET, s=6, linewidths=0, gid=name)
        axes.set_axis_off()


def story_figure(folder):
    data = story_data(folder)
    shape, usual, (before, after) = data["shape"], data["usual"], data["errors"]
    title = f"Repairing the graph takes this roll's map error from {before:.2f} to {after:.2f}"
    figure = new_figure(472, title)
    heads = (
        (12, "The roll and its usual graph", "the busiest wrong edge in red"),
        (340, "The usual map", f"map error {before:.2f}: bad"),
        (572, "Repaired", f"map error {after:.2f}: good"),
    )
    for x, head, under in heads:
        write(figure, x, 54, head, weight="bold")
        write(figure, x, 72, under, size=8.5, color=MUTED)
    axes = panel(figure, 0, 92, 320, 300, projection="3d", computed_zorder=False)
    draw_roll(axes, shape, usual.edges, data["edge"])
    draw_maps(
        figure,
        (("usual", 328), ("repaired", 560)),
        (usual.map, data["repaired"].map),
        shape.color,
    )
    n = len(shape.points)
    notes = (
        f"The red edge joins two layers. {data['edge'][2]:.0%} of all shortest ways use it. "
        "Colour: place along the sheet.",
        f"Test roll {data['seed']}, noise {data['noise']:g}, {n} points. Usual graph: {usual.k} "
        f"neighbours, the best of {len(simple.KS)} settings for this roll.",
        "Maps with the long side upright, both at the same scale.",
    )
    for y, note in zip((414, 434, 454), notes):
        write(figure, 12, y, note, size=8, color=MUTED)
    return figure


# One wrong edge.


def one_edge_figure(folder):
    groups = grouped(test_rows(folder, "one_edge.csv"), "added")
    added = list(groups)
    medians = [float(np.median([r["map_error"] for r in groups[a]])) for a in added]
    if 0 not in added or 1 not in added:
        raise ReportError("one_edge.png needs the rows with 0 and 1 added wrong edges")
    rolls = max(len(rows) for rows in groups.values())
    clean, one = medians[added.index(0)], medians[added.index(1)]
    title = f"One wrong edge takes the median map error from {clean:.2f} to {one:.2f}"
    figure = new_figure(420, title)
    axes = panel(figure, 62, 52, 640, 300)
    jitter = np.random.default_rng(0)
    for place, a in enumerate(added):
        found = [r["map_error"] for r in groups[a]]
        x = place + jitter.uniform(-0.18, 0.18, len(found))
        axes.plot(x, found, "o", ms=4 * POINT, mew=0, color=BLUE, alpha=0.3, gid=f"rolls {a}")
    axes.plot(range(len(added)), medians, "o-", color=DARK, ms=7 * POINT, gid="median")
    for place, value in enumerate(medians):
        box = {"fc": "white", "ec": "none", "pad": 1, "alpha": 0.85}
        label(axes, place, value, f"{value:.2f}", right=16, up=0, bbox=box)
    top = 1.08 * max(max(r["map_error"] for rows in groups.values() for r in rows), GOOD)
    axes.set(xlim=(-0.4, len(added) - 0.6), ylim=(0, top))
    axes.axhline(GOOD, color=MUTED, ls=(0, (4, 3)), lw=1.5 * POINT, gid="good")
    label(axes, len(added) - 0.6, GOOD, "good map:\nbelow this", right=6)
    axes.set_xticks(range(len(added)), added)
    axes.set_xlabel("wrong edges added to a graph without any")
    axes.set_ylabel("map error")
    axes.grid(axis="y")
    few = [f"{len(groups[a])} with {a} edges" for a in added if len(groups[a]) < rolls]
    less = f" ({' and '.join(few)}: not every roll has so many)" if few else ""
    note = f"Light dots: {rolls} test rolls{less}. Dark line: their median."
    write(figure, 12, 404, note, size=8, color=MUTED)
    return figure


# The notebook's luck.


def luck_bars(axes, ks, values, texts):
    colours = [DARK if k == NOTEBOOK_K else BLUE for k in ks]
    bars = axes.bar(range(len(ks)), values, 0.66, color=colours)
    for place, (bar, value, text) in enumerate(zip(bars, values, texts)):
        bar.set_gid(f"{ks[place]}")
        label(axes, place, value, text, up=8, ha="center")
    axes.set_xticks(range(len(ks)), [f"{k}\nmy notebook" if k == NOTEBOOK_K else k for k in ks])
    axes.set_yticks([])
    axes.spines["left"].set_visible(False)
    axes.spines["bottom"].set_color(MUTED)


def luck_figure(folder):
    rolls, _ = luck_rows(folder)
    by_k = grouped([r for rows in rolls.values() for r in rows], "k")
    ks = list(by_k)
    if NOTEBOOK_K not in ks:
        raise ReportError(f"luck.png needs the rows with {NOTEBOOK_K} neighbours")
    good = [sum(is_good(r["map_error"]) for r in by_k[k]) for k in ks]
    wrong = [float(np.median([r["wrong"] for r in by_k[k]])) for k in ks]
    n = len(rolls)
    mine = good[ks.index(NOTEBOOK_K)]
    title = f"With my notebook's {NOTEBOOK_K} neighbours, {mine} of {n} rolls give a good map"
    figure = new_figure(500, title)
    write(figure, 12, 52, f"Good maps, of {n} test rolls", weight="bold")
    top = panel(figure, 20, 80, 760, 150)
    luck_bars(top, ks, good, [str(g) for g in good])
    top.set_ylim(0, n)
    write(figure, 12, 282, "Wrong edges in the graph, median roll", weight="bold")
    below = panel(figure, 20, 310, 760, 120)
    luck_bars(below, ks, wrong, [short(w) for w in wrong])
    below.set_ylim(0, max(*wrong, 1))
    below.set_xlabel("neighbours joined to each point")
    return figure


# The misfit as an alarm.


def alarm_counts(misfits, errors_):
    """{(bad map, above the limit): number of maps}."""
    bad, loud = errors_ > GOOD, misfits > FITS
    return {(b, a): int(np.sum((bad == b) & (loud == a))) for b in (0, 1) for a in (0, 1)}


def alarm_figure(folder):
    runs = repair_runs(folder)
    maps = [r for here in runs.values() for run in here.values() for r in run if is_candidate(r)]
    misfits = np.maximum([r["misfit"] for r in maps], 1e-6)  # a logarithm needs more than 0
    found = np.maximum([r["map_error"] for r in maps], 1e-6)
    count = alarm_counts(misfits, found)
    bad, good = count[1, 0] + count[1, 1], count[0, 0] + count[0, 1]
    title = (
        f"A misfit above {FITS} flags {count[1, 1]} of {bad} bad maps "
        f"and {count[0, 1]} of {good} good ones"
    )
    figure = new_figure(560, title)
    axes = panel(figure, 70, 48, 710, 450)
    axes.set_xscale("log")
    axes.set_yscale("log")
    for axis in (axes.xaxis, axes.yaxis):  # plain numbers: raised exponents are too small
        axis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
        axis.set_minor_formatter(NullFormatter())
    axes.plot(misfits, found, "o", ms=3 * POINT, mew=0, color=DARK, alpha=0.25, gid="maps")
    axes.set_xlim(min(misfits.min(), FITS) / 2, max(misfits.max(), FITS) * 2)
    axes.set_ylim(min(found.min(), GOOD) / 3, max(found.max(), GOOD) * 3)
    axes.axhline(GOOD, color=TEXT, lw=1.5 * POINT, gid="good")
    axes.axvline(FITS, color=TEXT, lw=1.5 * POINT, ls=(0, (4, 3)), gid="fits")
    corners = {
        (1, 0): (0.01, 0.98, "left", "top", "bad", "the misfit misses"),
        (1, 1): (0.99, 0.98, "right", "top", "bad", "it flags"),
        (0, 0): (0.01, 0.02, "left", "bottom", "good", "it passes"),
        (0, 1): (0.99, 0.02, "right", "bottom", "good", "it flags"),
    }
    for key, (x, y, ha, va, kind, what) in corners.items():
        maps_word = "map" if count[key] == 1 else "maps"
        axes.text(
            x, y, f"{count[key]} {kind} {maps_word} {what}",
            transform=axes.transAxes, ha=ha, va=va, size=8.5,
            bbox={"fc": "white", "ec": "none", "pad": 2},
        )  # fmt: skip
    axes.set_xlabel(f"misfit (logarithmic); dashed line: the limit {FITS}")
    axes.set_ylabel(f"map error (logarithmic); solid line: {GOOD}")
    note = f"One dot for each of the 15 graphs of each test roll and noise level: {len(maps)} maps."
    write(figure, 12, 545, note, size=8, color=MUTED)
    return figure


# The repair against noise.


def repair_figure(folder):
    runs = repair_runs(folder)
    noises, n = list(runs), same_number(runs.values())
    good = {
        role: [sum(map(is_good, errors(runs[x], role).values())) for x in noises] for role in ROLES
    }
    title = (
        f"Good maps at all noise levels: usual map {sum(good['usual'])} of {n * len(noises)}, "
        f"simple rule {sum(good['both'])}, this tool {sum(good['tool'])}"
    )
    figure = new_figure(456, title)
    axes = panel(figure, 62, 52, 500, 330)
    axes.yaxis.set_major_locator(MaxNLocator(steps=[1, 2, 5, 10], integer=True))
    handles = []
    for role, (colour, dashes, wide) in LINES.items():
        look = {"color": colour, "ls": dashes, "lw": wide * POINT}
        axes.plot(noises, good[role], marker="o", ms=(wide + 4) * POINT, gid=role, **look)
        handles.append(Line2D([], [], label=ROLES[role].replace(", ", ",\n"), **look))
    axes.set_ylim(-0.04 * n, 1.05 * n)
    figure.legend(
        handles=handles, loc="center left", bbox_to_anchor=(570 / WIDTH, 0.6), frameon=False,
        fontsize=8, handlelength=2.6, labelspacing=0.9,
    )  # fmt: skip
    axes.set_xticks(noises, [f"{x:g}" for x in noises])
    axes.set_xlabel("noise added to each point")
    axes.set_ylabel(f"good maps, of {n} test rolls")
    axes.grid(axis="y")
    note = f"A good map has a map error of at most {GOOD}. The same rolls for all lines."
    write(figure, 12, 440, note, size=8, color=MUTED)
    return figure


# The pictures of a house.


def spread_out(places, gap, most=25):
    """Indices of up to `most` places, each at least `gap` from the others (in x or in y)."""
    chosen = [int(np.argmax(np.linalg.norm(places - places.mean(axis=0), axis=1)))]
    while len(chosen) < most:
        steps = np.abs(places[:, None] - places[chosen][None]).max(axis=2)
        nearest = steps.min(axis=1)  # for each place: how far the nearest chosen one is
        best = int(np.argmax(nearest))
        if nearest[best] < gap:
            break
        chosen.append(best)
    return chosen


def pictures_data(folder):
    """The pictures without noise of the first test seed, and the map that the tool makes."""
    found = shape_runs(folder)
    if ("pictures", 0) not in found:
        raise ReportError("pictures.png: shapes.csv has no pictures without noise")
    seed, run = min(found["pictures", 0].items())
    saved = usual_and_chosen({seed: run})[0][1]
    shape = make("pictures", points_used(folder, "shapes"), 0.0, seed)
    result = unroll(shape.points)
    r2 = [r_squared(result.chosen.map, shape.hidden[:, a]) for a in (0, 1)]
    if result.answer != saved["answer"] or abs(r2[0] - saved["r2_turn"]) > 0.02:
        raise ReportError(
            "pictures.png: the map is not what shapes.csv says. Make it again with: "
            "python experiments/run.py --only shapes"
        )
    return seed, shape, result, r2


def arrow(axes, centre, direction, name):
    """An arrow of 80 pixels in the direction in which an angle grows, with its name."""
    step = 40 * direction / np.linalg.norm(direction)
    axes.annotate(
        "", centre + step, centre - step, gid=name,
        arrowprops={"arrowstyle": "-|>", "color": TEXT, "lw": 2 * POINT},
    )  # fmt: skip
    axes.text(centre[0], centre[1] - 56, name, ha="center", va="center", size=9)


def pictures_figure(folder):
    seed, shape, result, r2 = pictures_data(folder)
    M = result.chosen.map
    title = f"A map of {len(M)} pictures of a house: R2 {r2[0]:.2f} for turn, {r2[1]:.2f} for tilt"
    width, size = 640, 46
    low, high = M.min(axis=0), M.max(axis=0)
    span = high - low
    # One scale for both directions; the figure is only as high as the map needs.
    scale = min((width - size - 16) / span[0], (540 - size - 8) / span[1])
    height = int(max(span[1] * scale + size + 8, 400))
    figure = new_figure(height + 80, title)
    axes = panel(figure, 0, 40, WIDTH, height)
    axes.set(xlim=(0, WIDTH), ylim=(0, height))
    axes.set_axis_off()
    places = (M - (low + high) / 2) * scale + (width / 2, height / 2)
    axes.plot(*places.T, "o", ms=4 * POINT, mew=0, color="#b7d3f6", gid="all")
    for i in spread_out(places, size + 6):
        x, y = places[i]
        box = (x - size / 2, x + size / 2, y - size / 2, y + size / 2)
        picture = shape.points[i].reshape(20, 20)
        axes.imshow(picture, extent=box, cmap="gray", vmin=0, vmax=1, zorder=2, aspect="auto")
    axes.set(xlim=(0, WIDTH), ylim=(0, height))  # imshow moves the limits
    for angle, (name, y) in enumerate((("turned", height / 2 + 90), ("tilted", height / 2 - 90))):
        columns = np.column_stack([np.ones(len(M)), places])
        direction = np.linalg.lstsq(columns, shape.hidden[:, angle], rcond=None)[0][1:]
        arrow(axes, np.array([720.0, y]), direction, name)
    write(figure, 720, 62, "An angle grows\nthis way:", ha="center", size=8.5, color=MUTED)
    refused = result.answer == "no map"
    said = "no map can be trusted" if refused else "this map can be trusted"
    note = (
        f"Test seed {seed}, pictures without noise. The method never saw the angles. "
        f"The tool says: {said}."
    )
    write(figure, 12, height + 62, note, size=8, color=MUTED)
    return figure


FIGURES = {
    "story": story_figure,
    "one_edge": one_edge_figure,
    "luck": luck_figure,
    "alarm": alarm_figure,
    "repair": repair_figure,
    "pictures": pictures_figure,
}


def png(figure):
    """The bytes of the picture. 256 colours keep it small; no dates or versions are stored."""
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    picture = Image.open(buffer).convert("RGB").quantize(256, dither=Image.Dither.NONE)
    small = io.BytesIO()
    picture.save(small, format="png", optimize=True)
    return small.getvalue()


def main(argv=None):
    """Exit code 0; 1 if a figure could not be made (the others are written)."""
    parser = argparse.ArgumentParser(description="Figures from the CSV files of the experiments.")
    parser.add_argument("--results", type=Path, default=PROJECT / "results")
    args = parser.parse_args(argv)
    if not args.results.is_dir():
        print(f"there is no folder {args.results.name}", file=sys.stderr)
        return 1
    (args.results / "figures").mkdir(exist_ok=True)
    failed = False
    for name, draw in FIGURES.items():
        try:
            with style.context(["default", STYLE]):
                picture = png(draw(args.results))
        except ReportError as error:
            print(error, file=sys.stderr)
            failed = True
            continue
        (args.results / "figures" / f"{name}.png").write_bytes(picture)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
