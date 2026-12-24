"""The result in plain words and as a picture (PNG)."""

import numpy as np

from .graph import count, distances, traffic, ways
from .maps import flat_map, map_error, misfit, way_error
from .repair import FITS, KS, THREAD


def _name(candidate):
    if candidate.repair == "plain":
        return "Usual map"
    if candidate.repair == "mutual":
        return "Repaired: both ends must choose"
    return f"Repaired: within {candidate.repair.removeprefix('plane ')} degrees of the sheet"


def _table(result):
    """The usual map, the usual graph that was repaired (if it is another one), the repair."""
    rows = [result.plain]
    if result.before is not result.plain:
        rows.append(result.before)
    if result.chosen is not result.plain:
        rows.append(result.chosen)
    width = max(len(_name(row)) for row in rows) + 2
    lines = [f"{'':{width}}neighbours     edges   misfit"]
    for row in rows:
        lines.append(f"{_name(row):{width}}{row.k:10d}{count(row.edges):10,d}{row.misfit:9.4f}")
    return lines


def _busiest_share(X, result):
    """The largest share of all ways that one removed edge carried in the usual graph."""
    load = traffic(*ways(distances(X), result.before.edges, via=True))
    return load[result.removed].max()


def _repaired(X, result):
    removed, k = count(result.removed), result.before.k
    share = _busiest_share(X, result)
    return [
        f"The usual map cannot be trusted. {removed:,d} of the edges with {k} neighbours are",
        "short cuts or in doubt, and without them the map fits.",
        f"The busiest of them carried {share:.0%} of all ways between the points.",
    ]


def _doubts(chosen):
    """Every reason not to trust this map."""
    lines = []
    if chosen.misfit > FITS:
        lines.append(f"- Ways and map disagree: misfit {chosen.misfit:.4f}, the limit is {FITS}.")
    if chosen.links:
        lines.append(f"- The graph was in pieces. Links added to join them: {chosen.links}.")
    if chosen.busiest > THREAD:
        lines.append(f"- One edge carries {chosen.busiest:.0%} of all ways: the map hangs on it.")
    return lines


def _no_map(result):
    chosen = result.chosen
    dims = chosen.map.shape[1]
    lines = [
        f"No map with {dims} dimension{'s' if dims > 1 else ''} can be trusted, with or without",
        f"repair (tried: {', '.join(map(str, KS))} neighbours). Do not rely on this one:",
        *_doubts(chosen),
        "Either no such map exists, or there are too few points or too much noise for one.",
        "Misfit with other numbers of dimensions, same graph:",
    ]
    for dims in range(1, min(5, len(chosen.W) - 1) + 1):
        lines.append(f"{dims:6d}   {misfit(chosen.W, flat_map(chosen.W, dims)):.4f}")
    return lines


def summary(X, result):
    """The lines that tell what the usual graph gave, what was removed and what to believe."""
    lines = _table(result) + [""]
    if result.answer == "no map":
        return lines + _no_map(result)
    if result.answer == "fits":
        lines.append("Nothing to repair: the usual map fits.")
    else:
        lines += _repaired(X, result)
    return lines + [f"You can trust the distances on the map (misfit at most {FITS})."]


def truth_line(result, shape):
    """For test data, where the truth is known: the error of the usual and of the chosen map."""
    if shape.flat is not None:
        name = "Map error"
        values = [map_error(c.map, shape.flat) for c in (result.plain, result.chosen)]
    elif shape.ways is not None:
        name = "Way error"
        values = [way_error(c.W, shape.ways) for c in (result.plain, result.chosen)]
    else:
        return None
    if result.chosen is result.plain:
        return f"{name} against the truth: {values[0]:.3f}."
    return f"{name} against the truth: usual map {values[0]:.3f}, repaired {values[1]:.3f}."


# Eight colours that stay apart, also for most kinds of colour blindness (Okabe and Ito).
NAMED_COLORS = [
    "#0072b2",
    "#e69f00",
    "#009e73",
    "#cc79a7",
    "#56b4e9",
    "#d55e00",
    "#f0e442",
    "#000000",
]


def _plain_text(label):
    """Matplotlib reads text between dollar signs as a formula."""
    return None if label is None else str(label).replace("$", r"\$")


def _numbers(color):
    try:
        values = np.array(color, dtype=float)
    except ValueError:
        return None
    return values if np.isfinite(values).all() else None


def save_picture(path, M, color=None, color_name=None):
    """The map as a PNG of 800 x 600: one hue for numbers, fixed colours for text."""
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.figure import Figure

    x = M[:, 0]
    y = M[:, 1] if M.shape[1] > 1 else np.zeros(len(M))
    figure = Figure(figsize=(8, 6), dpi=100, layout="constrained")
    axes = figure.subplots()
    values = None if color is None else _numbers(color)
    if color is None:
        axes.scatter(x, y, s=12, color=NAMED_COLORS[0])
    elif values is not None:
        hue = LinearSegmentedColormap.from_list("blue", ["#b7d4ea", "#08306b"])
        dots = axes.scatter(x, y, s=12, c=values, cmap=hue)
        figure.colorbar(dots, ax=axes, label=_plain_text(color_name))
    else:
        text = np.array([str(c) for c in color])
        names, sizes = np.unique(text, return_counts=True)
        shown = names[np.argsort(-sizes, kind="stable")][: len(NAMED_COLORS)]
        for name, hex_color in zip(shown, NAMED_COLORS):
            here = text == name
            axes.scatter(x[here], y[here], s=12, color=hex_color, label=_plain_text(name))
        rest = ~np.isin(text, shown)
        if rest.any():
            axes.scatter(x[rest], y[rest], s=12, color="#bbbbbb", label="other")
        axes.legend(title=_plain_text(color_name))
    axes.set_aspect("equal", adjustable="datalim")  # distances must look like distances
    figure.savefig(path, format="png")
