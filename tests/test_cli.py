import csv
import io
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.distance import pdist

from unroll.cli import main
from unroll.repair import unroll
from unroll.shapes import SHAPES, roll
from unroll.table import read_csv


def write_csv(path, header, rows):
    lines = [header] + [",".join(str(v) for v in row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def square(n=40):
    return np.random.default_rng(0).uniform(size=(n, 2)).round(4).tolist()


def refused(capsys, *args):
    """Run, expect exit code 2 and exactly one line on stderr."""
    assert main([str(a) for a in args]) == 2
    message = capsys.readouterr().err
    assert message.startswith("unroll: ") and message.count("\n") == 1
    return message


GOOD = "".join(f"{i},{i * i % 17}\n" for i in range(40))


@pytest.mark.parametrize(
    "text, part",
    [
        ("", "the file is empty"),
        ("\n\n", "the file is empty"),
        ("1,2\n" + GOOD, "column names, not numbers"),
        ("a;b\n1,5;2\n", "semicolons"),
        ("a\tb\n1.5\t2\n", "tabs"),
        ("a,a\n" + GOOD, "two columns are called 'a'"),
        (",b\n" + GOOD, "column 1 has no name: delete it if it only counts the rows"),
        ("a,b,\n" + GOOD, "every line ends with a comma"),
        ("a,b\n1,2\n\n3,\n", "line 4, column 'b': a value is missing"),
        ("a,b\n\n\n1,x\n", "line 4, column 'b': 'x' is not a number"),
        ("a,b\n1,nan\n", "'nan' cannot be used"),
        ("a,b\n-inf,1\n", "'-inf' cannot be used"),
        ("a,b\n1,5,2,5\n", "line 2: columns expected: 2, found: 4 (1,5 counts as two"),
        ("a,b,c\n1,2\n", "line 2: columns expected: 3, found: 2\n"),
        ("a,b\n1,2\n", "at least 30 rows"),
        ("a,b\n" + "1,2\n" * 40, "all points are equal"),
        ("a\n" + "".join(f"{i}e-200\n" for i in range(40)), "too close to measure"),
        ("a\n" + "".join(f"{i}e-150\n" for i in range(40)), "too close to measure"),
    ],
)
def test_bad_files(tmp_path, capsys, text, part):
    path = tmp_path / "data.csv"
    path.write_text(text, encoding="utf-8")
    assert part in refused(capsys, path)


def test_byte_order_mark_is_no_problem(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("a,b\n" + GOOD, encoding="utf-8-sig")
    assert read_csv(path)[0] == ["a", "b"]
    path.write_text("a,b\n" + GOOD, encoding="utf-16")
    with pytest.raises(Exception, match="CSV UTF-8"):
        read_csv(path)


def test_bad_arguments(tmp_path, capsys):
    data = write_csv(tmp_path / "data.csv", "a,b", square())
    assert "there is no file" in refused(capsys, tmp_path / "nothing.csv")
    assert "is a folder, not a file" in refused(capsys, tmp_path)
    assert "there is no column 'c'" in refused(capsys, data, "--color", "c")
    assert "there is no column 'c'" in refused(capsys, data, "--ignore", "c")
    assert "no column is left" in refused(capsys, data, "--ignore", "a", "--ignore", "b")
    assert "--dims must be at least 1" in refused(capsys, data, "--dims", 0)
    assert "smaller than the number of points" in refused(capsys, data, "--dims", 40)
    assert "--sample must be at least 30" in refused(capsys, data, "--sample", 5)
    assert "--seed" in refused(capsys, data, "--seed", -1)
    assert "see --help" in refused(capsys, data, "--dims", "two")
    assert "--points" in refused(capsys, "demo", "roll", "--points", 10)
    assert "--noise" in refused(capsys, "demo", "roll", "--noise", -1)
    assert "below 1,000,000" in refused(capsys, "demo", "roll", "--noise", "1e6")
    assert "--seed" in refused(capsys, "demo", "roll", "--seed", -1)


def test_targets_are_checked_before_the_work(tmp_path, capsys, monkeypatch):
    data = write_csv(tmp_path / "data.csv", "a,b", square())
    monkeypatch.setattr("unroll.cli.unroll", None)  # must not get that far
    assert "does not exist" in refused(capsys, data, "--out", tmp_path / "no" / "map.csv")
    assert "does not exist" in refused(capsys, data, "--picture", tmp_path / "no" / "m.png")
    assert "is a folder" in refused(capsys, data, "--out", tmp_path)
    assert "different files" in refused(capsys, data, "--out", data)
    detour, target = tmp_path / "x" / ".." / "both.png", tmp_path / "both.png"
    assert "different files" in refused(capsys, data, "--out", detour, "--picture", target)
    assert "ending in .png" in refused(capsys, data, "--picture", tmp_path / "m.jpg")
    assert "ending in .png" in refused(capsys, "demo", "s", "--picture", tmp_path / "m")


def test_too_many_rows(tmp_path, capsys):
    data = write_csv(tmp_path / "big.csv", "a,b", square(5001))
    assert "more than 5,000 rows" in refused(capsys, data, "--sample", 6000)


def test_map_and_picture_are_written(tmp_path, capsys):
    rows = [[i, *p, "left" if p[0] < 0.5 else "right"] for i, p in enumerate(square(60))]
    data = write_csv(tmp_path / "data.csv", "row,a,b,side", rows)
    out, picture = tmp_path / "map.csv", tmp_path / "map.png"
    args = [data, "--ignore", "row", "--color", "side", "--out", str(out)]
    assert main(args + ["--picture", str(picture)]) == 0
    text = capsys.readouterr().out
    assert "60 points, 2 columns" in text and "Usual map" in text
    with open(out, newline="") as file:
        written = list(csv.DictReader(file))
    assert list(written[0]) == ["x", "y", "side", "row"]
    assert [r["side"] for r in written] == [r[3] for r in rows]
    assert [int(r["row"]) for r in written] == list(range(2, 62))
    header = picture.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    assert (int.from_bytes(header[16:20]), int.from_bytes(header[20:24])) == (800, 600)


def test_sample_depends_only_on_the_seed_and_keeps_rows_together(tmp_path, capsys):
    points = square(100)
    rows = [[*p, f"n{i}"] for i, p in enumerate(points)]
    data = write_csv(tmp_path / "data.csv", "a,b,name", rows)

    def used(seed):
        out = tmp_path / "map.csv"
        args = [data, "--sample", "40", "--seed", str(seed), "--color", "name", "--out", str(out)]
        assert main(args) == 0
        assert "40 of them are used" in capsys.readouterr().out
        with open(out, newline="") as file:
            return list(csv.DictReader(file))

    first = used(1)
    lines = [int(row["row"]) for row in first]
    assert len(lines) == 40 and lines == sorted(lines)  # in the order of the file
    assert used(1) == first and used(2) != first
    assert [row["name"] for row in first] == [f"n{line - 2}" for line in lines]
    # The data is flat, so the distances on the map are those between the same rows.
    on_map = pdist([[float(row["x"]), float(row["y"])] for row in first])
    assert np.corrcoef(on_map, pdist([points[line - 2] for line in lines]))[0, 1] > 0.99


def test_hint_to_scale(tmp_path, capsys):
    data = write_csv(tmp_path / "data.csv", "a,b", [[a, 100 * b] for a, b in square()])
    assert main([data]) == 0
    assert "--scale" in capsys.readouterr().out
    assert main([data, "--scale"]) == 0
    assert "--scale" not in capsys.readouterr().out
    # The hint comes when the largest spread is more than ten times the smallest.
    a, b = (column / column.std() for column in np.array(square()).T)
    for factor, hint in ((9.9, False), (10.1, True)):
        near = write_csv(tmp_path / "near.csv", "a,b", zip(a, factor * b))
        assert main([near]) == 0
        assert ("--scale" in capsys.readouterr().out) == hint
    # A constant column has nothing to scale, although its computed spread is not quite 0.
    data = write_csv(tmp_path / "constant.csv", "a,b,c", [[a, b, 0.1] for a, b in square(60)])
    assert main([data]) == 0
    assert "--scale" not in capsys.readouterr().out


def test_scale_makes_the_units_not_matter(tmp_path):
    def mapped(name, factor):
        rows = [[a, factor * b] for a, b in square()]
        out = tmp_path / f"{name}-map.csv"
        assert main([write_csv(tmp_path / name, "a,b", rows), "--scale", "--out", str(out)]) == 0
        return np.loadtxt(out, delimiter=",", skiprows=1)

    assert np.allclose(mapped("one", 1), mapped("hundred", 100), atol=1e-4)


def test_scaling_a_column_of_tiny_numbers(tmp_path, capsys):
    rows = [[a, b, f"{i}e-200"] for i, (a, b) in enumerate(square())]
    assert main([write_csv(tmp_path / "tiny.csv", "a,b,c", rows), "--scale"]) == 0
    assert "misfit" in capsys.readouterr().out


def test_the_written_map_is_exact(tmp_path):
    points, out = square(), tmp_path / "map.csv"
    assert main([write_csv(tmp_path / "data.csv", "a,b", points), "--out", str(out)]) == 0
    written = np.loadtxt(out, delimiter=",", skiprows=1)[:, :2]
    assert np.allclose(written, unroll(np.array(points)).chosen.map, rtol=0, atol=1e-5)


def test_a_picture_of_more_than_two_dimensions_says_so(tmp_path, capsys):
    points = np.random.default_rng(0).uniform(size=(40, 3)).round(4).tolist()
    data, picture = write_csv(tmp_path / "data.csv", "a,b,c", points), tmp_path / "map.png"
    assert main([data, "--dims", "3", "--picture", str(picture)]) == 0
    assert "the picture shows 2 of the 3 dimensions" in capsys.readouterr().out
    assert main([data, "--dims", "2", "--picture", str(picture)]) == 0
    assert "the picture shows" not in capsys.readouterr().out


def test_a_long_thin_strip(tmp_path, capsys):
    # Its map is right, but one edge carries many of the ways: the program refuses and says why.
    strip = np.random.default_rng(0).uniform(size=(300, 2)) * [400, 5]
    data = write_csv(tmp_path / "strip.csv", "a,b", strip.round(4).tolist())
    assert main([data]) == 0
    text = capsys.readouterr().out
    assert "Do not rely on this one" in text and "a long, thin strip" in text
    assert "or there are too few points" not in text


def test_repair_in_words(tmp_path, capsys):
    shape = roll(400, 0.1, np.random.RandomState(1))
    data = write_csv(tmp_path / "roll.csv", "x,y,z", shape.points.round(5).tolist())
    assert main([data]) == 0
    text = capsys.readouterr().out
    assert "The usual map cannot be trusted" in text
    assert "of all ways between the points" in text
    assert "You can trust the distances" in text


def test_no_map_in_words(capsys):
    assert main(["demo", "tube", "--points", "150"]) == 0
    text = capsys.readouterr().out
    assert "Do not rely on this one" in text and "or there are too few points" in text
    assert [line.split()[0] for line in text.splitlines()[-6:-1]] == ["1", "2", "3", "4", "5"]
    assert "Way error against the truth" in text


@pytest.mark.parametrize("shape", list(SHAPES))
def test_demo_of_every_shape(shape, capsys):
    assert main(["demo", shape, "--points", "100"]) == 0
    text = capsys.readouterr().out
    columns, noise = (400, 0) if shape == "pictures" else (3, 0.1)
    assert f"demo {shape}: 100 points, {columns} columns, noise {noise}, seed 0" in text
    assert ("against the truth" in text) == (shape != "pictures")


def test_few_points_are_not_trusted(capsys):
    # Found by an independent check: the misfit is small and the map is wrong.
    assert main(["demo", "roll", "--points", "100", "--seed", "9"]) == 0
    assert "You can trust" not in capsys.readouterr().out


def test_a_console_without_greek_letters(tmp_path, monkeypatch):
    data = write_csv(tmp_path / "data.csv", "a,b", square())
    console = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
    monkeypatch.setattr(sys, "stdout", console)
    assert main([data, "--out", str(tmp_path / "α.csv")]) == 0
    console.flush()
    assert b"?.csv" in console.buffer.getvalue() and (tmp_path / "α.csv").exists()


def test_a_long_run_is_announced(tmp_path, capsys, monkeypatch):
    data = write_csv(tmp_path / "data.csv", "a,b", square())
    assert main([data]) == 0 and "Comparing 15 graphs" not in capsys.readouterr().out
    monkeypatch.setattr("unroll.cli.SLOW", 40)
    assert main([data]) == 0 and "Comparing 15 graphs" in capsys.readouterr().out


def test_runs_as_a_module():
    source = Path(__file__).parents[1] / "src"  # also works without installing
    command = [sys.executable, "-m", "unroll", "demo", "--help"]
    done = subprocess.run(command, capture_output=True, text=True, cwd=source)
    assert done.returncode == 0 and "pictures" in done.stdout
