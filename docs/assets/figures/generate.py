"""Draw the figures of the docs' guide pages as SVG files, next to this script.

Run it with ``just figures``. The pages include the SVG files inline, so the figures take
their fonts from the site and their colours from ``docs/stylesheets/figures.css``, in light
and in dark mode. The charts read their numbers from the tables in ``docs/benchmarks.md``
and ``docs/counting.md``, so they always agree.

Every figure is 400 units wide, about the width of a phone. So text of 13.5 units is
still about 12 pixels tall there, and larger on a computer.
"""

import html
import io
import itertools as it
import json
import math
import re
from collections.abc import Callable, Iterable, Sequence
from functools import partial
from pathlib import Path
from typing import NamedTuple, TypeAlias

import matplotlib

from normal_form import plotting, trace
from normal_form.cnf import Bool, Cnf, Lit, cnf
from normal_form.isomorphism import enumerate_cnfs
from normal_form.oracle import Model, is_satisfiable, model_values
from normal_form.prop import cnf_and_cnf, cnf_or_cnf_equisat, neg_cnf, neg_cnf_equisat
from normal_form.sat import UnsatCnf
from normal_form.truth_table import TruthTable, cnf_from_truth_table, truth_table_from_rule

HERE: Path = Path(__file__).resolve().parent
BENCHMARKS: Path = HERE.parents[1] / "benchmarks.md"
COUNTING: Path = HERE.parents[1] / "counting.md"
STYLESHEET: Path = HERE.parents[1] / "stylesheets" / "figures.css"
WIDTH: int = 400
Point: TypeAlias = tuple[float, float]


# Building Blocks
# ===============
def svg(height: int, label: str, *parts: str) -> str:
    """Wrap SVG elements in an ``<svg>`` with a description for screen readers."""
    body: str = "\n".join(parts)
    return (
        f'<svg viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{label}" '
        f'xmlns="http://www.w3.org/2000/svg">\n{body}\n</svg>\n'
    )


def text(x: float, y: float, words: str, css: str = "", anchor: str = "middle") -> str:
    """Draw a line of text that is centred vertically on ``y``."""
    return f'<text x="{x:g}" y="{y + 5:g}" text-anchor="{anchor}" class="{css}">{words}</text>'


def rect(x: float, y: float, width: float, height: float, css: str, radius: int = 6) -> str:
    """Draw a rectangle with rounded corners."""
    return (
        f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" '
        f'rx="{radius}" class="{css}"/>'
    )


def path(points: Sequence[Point], css: str = "edge") -> str:
    """Draw straight lines from each point to the next."""
    steps: str = " L".join(f"{x:g} {y:g}" for x, y in points)
    return f'<path d="M{steps}" class="{css}"/>'


def circle(x: float, y: float, radius: float, css: str) -> str:
    """Draw a circle."""
    return f'<circle cx="{x:g}" cy="{y:g}" r="{radius:g}" class="{css}"/>'


def arrow(*points: Point) -> str:
    """Draw straight lines through the points, with a solid arrowhead at the last one."""
    before: Point
    end: Point
    *_, before, end = points
    angle: float = math.atan2(end[1] - before[1], end[0] - before[0])
    corners: list[str] = [
        f"{end[0] - 9 * math.cos(angle + turn):.1f} {end[1] - 9 * math.sin(angle + turn):.1f}"
        for turn in (0.42, -0.42)
    ]
    neck: Point = (end[0] - 7 * math.cos(angle), end[1] - 7 * math.sin(angle))
    head: str = f"M{end[0]:g} {end[1]:g} L{corners[0]} L{corners[1]} Z"
    return path([*points[:-1], neck]) + f'<path d="{head}" class="head"/>'


# Formulas
# ========
# Formulas are drawn with the glyphs that MathJax uses on the pages, as outlines. So they look
# the same as the math in the text, on every device.
Glyphs: TypeAlias = dict[str, tuple[int, str]]
GLYPHS: dict[str, Glyphs] = {
    weight: {symbol: (width, outline) for symbol, (width, outline) in glyphs.items()}
    for weight, glyphs in json.loads((HERE / "tex-glyphs.json").read_text()).items()
    if weight != "about"
}
SYMBOLS: dict[str, str] = {"|": "∨", "&": "∧", "-": "¬", "~": "≡"}
SPACE: dict[str, int] = {"|": 222, "&": 222, "=": 278, "~": 278}
"""TeX's space on each side of a symbol, in thousandths of an em."""


def layout(symbols: str, css: str = "") -> tuple[float, float, list[tuple[float, str]]]:
    """Return the font size and width of a formula, and the position and outline of glyphs."""
    size: float = 14 if "small" in css else 17
    glyphs: Glyphs = GLYPHS["bold" if "bold" in css else "regular"]
    placed: list[tuple[float, str]] = []
    x: float = 0
    for symbol in symbols:
        width: int
        outline: str
        width, outline = glyphs[SYMBOLS.get(symbol, symbol)]
        space: int = SPACE.get(symbol, 0)
        placed.append((x + space, outline))
        x += width + 2 * space
    return size, x * size / 1000, placed


def formula_width(symbols: str, css: str = "") -> float:
    """Return the width of a formula, as `formula` draws it."""
    return layout(symbols, css)[1]


def formula(x: float, y: float, symbols: str, css: str = "", anchor: str = "middle") -> str:
    """Draw a formula that is centred vertically on ``y``, in TeX's font and spacing.

    ``|`` stands for "or", ``&`` for "and", ``-`` for "not" and ``~`` for "is equivalent to".
    """
    size: float
    width: float
    placed: list[tuple[float, str]]
    size, width, placed = layout(symbols, css)
    left: float = x - width * {"start": 0, "middle": 0.5, "end": 1}[anchor]
    scale: float = size / 1000
    # The digits are 666 units tall, and TeX's y axis points up.
    baseline: float = y + 333 * scale
    glyphs: str = "".join(
        f'<path d="{outline}" transform="translate({start:g} 0)"/>'
        for start, outline in placed
    )
    return (
        f'<g transform="translate({left:.1f} {baseline:.1f}) scale({scale:g} -{scale:g})" '
        f'class="math {css}">{glyphs}</g>'
    )


def chip(x: float, y: float, symbols: str, width: float = 0, css: str = "node") -> str:
    """Draw a clause in a box centred on ``(x, y)``."""
    width = width or formula_width(symbols) + 24
    return rect(x - width / 2, y - 16, width, 32, css) + formula(x, y, symbols)


def step(x: float, y: float, width: float, title: str, note: str, css: str = "node") -> str:
    """Draw a step of a flowchart: a box with a title and a smaller note.

    A note that names a function is in the code font.
    """
    ink: str = "on" if css == "bad" else ""
    return (
        rect(x - width / 2, y - 27, width, 54, css)
        + text(x, y - 10, title, f"bold {ink}")
        + text(x, y + 11, note, f"small {ink or 'muted'}{' code' if '(' in note else ''}")
    )


def truth(x: float, y: float, *, value: bool, width: float = 44, height: float = 34) -> str:
    """Draw one cell of a truth table: a filled T or an outlined F."""
    return rect(
        x - width / 2, y - height / 2, width, height, "blue" if value else "node", 5
    ) + formula(x, y, "T" if value else "F", "bold on" if value else "muted")


# Diagrams
# ========
def anatomy() -> str:
    """Name the parts of a CNF."""
    clauses: list[tuple[float, str]] = [(78, "1|2|-3"), (212, "-2|3|-4"), (331, "-1|4")]
    return svg(
        196,
        "A CNF is an and of clauses, and each clause is an or of literals.",
        text(
            200,
            12,
            'CNF: <tspan class="muted regular">clauses joined by “and”</tspan>',
            "bold",
        ),
        path([(15, 44), (15, 34), (379, 34), (379, 44)]),
        *[chip(x, 72, symbols) for x, symbols in clauses],
        formula(142.5, 72, "&"),
        formula(281, 72, "&"),
        path([(78, 88), (78, 124)]),
        text(78, 138, "Clause", "bold"),
        text(78, 159, "literals joined", "small muted"),
        text(78, 178, "by “or”", "small muted"),
        path([(308, 92), (308, 98), (328, 98), (328, 92)]),
        path([(318, 98), (318, 124)]),
        text(318, 138, "Literal", "bold"),
        text(318, 159, "a variable", "small muted"),
        text(318, 178, "or its negation", "small muted"),
    )


def agreement() -> str:
    """Compare equivalent CNFs with CNFs that are only equisatisfiable."""

    def table(top: int, title: str, variables: Sequence[str], rows: dict[str, str]) -> str:
        parts: list[str] = [text(8, top, title, "bold", "start")]
        for i, values in enumerate(variables):
            y: int = top + 30 + 22 * i
            parts.append(text(144, y, f"variable {i + 1}", "small muted", "end"))
            parts.extend(
                formula(184 + 54 * j, y, value, "small") for j, value in enumerate(values)
            )
        rule: int = top + 22 * len(variables) + 23
        parts.append(path([(8, rule), (392, rule)], "grid"))
        for i, (symbols, values) in enumerate(rows.items()):
            row: int = rule + 28 + 40 * i
            parts.append(formula(144, row, symbols, anchor="end"))
            parts.extend(
                truth(184 + 54 * j, row, value=value == "T") for j, value in enumerate(values)
            )
        return "".join(parts)

    return svg(
        348,
        "Two truth tables. The equivalent CNFs have the same value in every column. "
        "The equisatisfiable CNFs differ in every column, but each is true in one of them.",
        table(
            12,
            "Equivalent: every column agrees",
            ["TTFF", "TFTF"],
            {"(1|2)&(1|-2)": "TTFF", "(1)": "TTFF"},
        ),
        table(
            204,
            "Only equisatisfiable: each has a T somewhere",
            ["TF"],
            {"(1)": "TF", "(-1)": "FT"},
        ),
    )


def merging() -> str:
    """Show distance-one merging as the assignments that clauses rule out."""

    def square(left: int, symbols: str, false_cells: set[tuple[int, int]]) -> str:
        parts: list[str] = [chip(left + 44, 18, symbols, 88)]
        for row in range(2):
            for column in range(2):
                parts.append(
                    truth(
                        left + 21 + 46 * column,
                        73 + 46 * row,
                        value=(row, column) not in false_cells,
                        width=42,
                        height=42,
                    )
                )
        for column, value in enumerate("TF"):
            parts.append(formula(left + 21 + 46 * column, 158, f"2={value}", "small muted"))
        return "".join(parts)

    return svg(
        170,
        "The clause 1 or 2 is false for one assignment, and 1 or not 2 for another. "
        "The clause 1 is false for exactly those two assignments.",
        formula(2, 73, "1=T", "small muted", "start"),
        formula(2, 119, "1=F", "small muted", "start"),
        square(46, "1|2", {(1, 1)}),
        formula(155.5, 96, "&"),
        square(177, "1|-2", {(1, 0)}),
        formula(286.5, 96, "~"),
        square(308, "1", {(1, 0), (1, 1)}),
    )


def simplify_steps() -> str:
    """Show how example 1 goes from six clauses to two."""
    y: list[int] = [58 + 44 * i for i in range(6)]
    kept: list[str] = ["1|2|3", "1|2|-3", "1|-2", "4|5"]
    removed: list[tuple[str, str, str]] = [
        ("4|5|-6", "is subsumed by", "4|5"),
        ("6|-6", "is always true", ""),
    ]
    return svg(
        298,
        "Six clauses become two. Two merges leave the clause 1. The clause 4 or 5 stays. "
        "One clause is subsumed and one is always true, so both are removed.",
        text(60, 14, "Six clauses", "bold"),
        text(210, 14, "Merge", "bold"),
        text(358, 14, "Two clauses", "bold"),
        *[chip(60, y[i], symbols, 118) for i, symbols in enumerate(kept)],
        path([(119, y[0]), (142, y[0]), (142, y[1]), (119, y[1])]),
        arrow((142, 80), (172, 80)),
        chip(210, 80, "1|2", 74),
        path([(247, 80), (276, 80), (276, y[2]), (119, y[2])]),
        arrow((276, 113), (320, 113)),
        chip(358, 113, "1", 74, "result"),
        arrow((119, y[3]), (320, y[3])),
        chip(358, y[3], "4|5", 74, "result"),
        *[
            chip(60, y[4 + i], symbols, 118, "dashed")
            + text(130, y[4 + i], reason, "small muted", "start")
            + formula(227, y[4 + i], subsuming, "small muted", "start")
            for i, (symbols, reason, subsuming) in enumerate(removed)
        ],
    )


def refutation() -> str:
    """Show how the four clauses of example 2 merge into a contradiction."""
    y: list[int] = [18, 60, 116, 158]
    return svg(
        176,
        "The first two clauses merge into 1 and the last two into not 1. "
        "Those two merge into FALSE.",
        *[chip(50, y[i], row, 96) for i, row in enumerate(["1|2", "1|-2", "-1|2", "-1|-2"])],
        path([(98, y[0]), (122, y[0]), (122, y[1]), (98, y[1])]),
        arrow((122, 39), (156, 39)),
        chip(186, 39, "1", 58),
        path([(98, y[2]), (122, y[2]), (122, y[3]), (98, y[3])]),
        arrow((122, 137), (156, 137)),
        chip(186, 137, "-1", 58),
        path([(215, 39), (240, 39), (240, 137), (215, 137)]),
        arrow((240, 88), (276, 88)),
        step(337, 88, 118, "FALSE", "unsatisfiable", "bad"),
    )


def pigeons() -> str:
    """Show the two cases of the pigeonhole example."""

    def case(left: int, title: str, alone: int) -> str:
        parts: list[str] = [text(left + 92, 12, title, "bold")]
        for hole in (1, 2):
            x: int = left + 95 * (hole - 1)
            crowded: bool = hole != alone
            parts.append(rect(x, 32, 89, 62, "clash" if crowded else "node"))
            for k, pigeon in enumerate((1, 2) if crowded else (0,)):
                centre: float = x + (24.5 + 40 * k if crowded else 44.5)
                parts.append(circle(centre, 63, 16, "blue"))
                parts.append(formula(centre, 63, str(pigeon), "on bold"))
            parts.append(text(x + 44.5, 110, f"Hole {hole}", "small muted"))
        return "".join(parts)

    return svg(
        122,
        "If variable 1 is true, pigeon 0 is in hole 1 and pigeons 1 and 2 share hole 2. "
        "If it is false, pigeon 0 is in hole 2 and they share hole 1.",
        case(1, "Variable 1 is true", 1),
        case(215, "Variable 1 is false", 2),
    )


def triangle() -> str:
    """Show a triangle that two colours can't colour and three can."""

    def coloured(left: int, title: str, fills: Sequence[str]) -> str:
        corners: list[Point] = [(left + 90, 60), (left + 34, 154), (left + 146, 154)]
        clash: bool = fills[1] == fills[2]
        colours: list[str] = ["blue", "orange", "teal"]
        return "".join(
            [
                text(left + 90, 12, title, "bold"),
                path([corners[1], corners[0], corners[2]]),
                path(corners[1:], "edge-bad" if clash else "edge"),
                *[
                    circle(x, y, 18, f"{fill} ring")
                    + formula(x, y, str(colours.index(fill) + 1), "on bold")
                    for (x, y), fill in zip(corners, fills, strict=True)
                ],
                text(
                    left + 90, 192, "Clash: both are 2" if clash else "No clash", "small muted"
                ),
            ]
        )

    return svg(
        204,
        "With two colours, two neighbouring corners always have the same colour. "
        "With three colours, each corner gets its own.",
        coloured(8, "Two colours", ["blue", "orange", "orange"]),
        coloured(212, "Three colours", ["blue", "orange", "teal"]),
    )


def dimacs() -> str:
    """Name the parts of a DIMACS file."""
    rows: list[tuple[str, str, str]] = [
        ("c A small example", "Comment", "programs ignore it"),
        ("p cnf 3 2", "Problem line", "3 variables, 2 clauses"),
        ("1 -3 0", "Clause", "1|-3"),
        ("-1 2 3 0", "Clause", "-1|2|3"),
    ]
    parts: list[str] = [rect(1, 1, 172, 198, "node")]
    for i, (line, title, meaning) in enumerate(rows):
        y: int = 29 + 48 * i
        ends: bool = line.endswith(" 0")
        shown: str = f'{line[:-1]}<tspan class="accent bold">0</tspan>' if ends else line
        parts.append(text(14, y, shown, "code", "start"))
        parts.append(path([(181, y), (213, y)]))
        parts.append(text(224, y - 10, title, "bold", "start"))
        if ends:
            parts.append(formula(224, y + 12, meaning, anchor="start"))
        else:
            parts.append(text(224, y + 11, meaning, "small muted", "start"))
    return svg(
        200,
        "A DIMACS file, line by line: a comment, the problem line, and two clauses "
        "that each end in 0.",
        *parts,
    )


def cnf_to_graph() -> str:
    """Show two CNFs that share one graph."""
    corners: list[Point] = [(339, 42), (291, 126), (387, 126)]

    def row(y: int, title: str, clauses: Sequence[str]) -> str:
        parts: list[str] = [text(1, y - 32, title, "bold", "start")]
        for i, symbols in enumerate(clauses):
            parts.append(chip(39 + 81 * i, y, symbols, 76))
        return "".join(parts)

    return svg(
        164,
        "Two CNFs with the same variables in each clause, but different negations, "
        "give the same graph: a triangle on the vertices 1, 2 and 3.",
        row(46, "First CNF", ["1|2", "2|3", "1|3"]),
        row(138, "Second CNF", ["1|-2", "-2|3", "-1|-3"]),
        text(339, 14, "Graph", "bold"),
        arrow((246, 46), (262, 46), (262, 92), (280, 92)),
        path([(246, 138), (262, 138), (262, 92)]),
        path([(x, y + 14) for x, y in [*corners, corners[0]]]),
        *[
            circle(x, y + 14, 13, "blue ring") + formula(x, y + 14, str(i), "on bold")
            for i, (x, y) in enumerate(corners, start=1)
        ],
    )


def workflow() -> str:
    """Show the usual path from input to a checked answer."""
    return svg(
        452,
        "Lists of integers or a DIMACS file become a Cnf. You can simplify it, and then "
        "check it for satisfiability. The answer is an assignment or True, which the oracle "
        "can check, or False.",
        step(96, 28, 186, "Lists of integers", "cnf(…)"),
        step(304, 28, 186, "DIMACS file", "cnf_from_dimacs(…)"),
        arrow((96, 55), (96, 86)),
        arrow((304, 55), (304, 86)),
        rect(3, 88, 394, 40, "blue"),
        text(200, 108, "Cnf", "bold on"),
        arrow((96, 128), (96, 230)),
        arrow((304, 128), (304, 152)),
        step(304, 181, 186, "Simplify (optional)", "reduce_cnf(…)"),
        arrow((304, 208), (304, 230)),
        rect(3, 232, 394, 54, "node"),
        text(200, 249, "Check satisfiability", "bold"),
        text(200, 270, "brute force, PySAT, MiniSat or z3", "small muted"),
        arrow((96, 286), (96, 316)),
        arrow((304, 286), (304, 316)),
        step(96, 345, 186, "Assignment or True", "satisfiable", "result"),
        step(304, 345, 186, "False", "unsatisfiable", "result"),
        arrow((96, 372), (96, 394)),
        step(96, 423, 186, "Check the answer", "oracle.is_model(…)"),
    )


def test_loop() -> str:
    """Show how strategies, a solver and the oracle work together in a test."""
    return svg(
        436,
        "A strategy makes a random formula, your solver answers and the oracle checks the "
        "answer. If it is right, Hypothesis tries another formula. If it is wrong, "
        "Hypothesis shrinks the formula and reports a small counterexample.",
        step(236, 28, 240, "Strategy", "makes a random formula"),
        arrow((236, 55), (236, 84)),
        rect(116, 86, 240, 54, "blue"),
        text(236, 103, "Your solver", "bold on"),
        text(236, 124, "gives an answer", "small on"),
        arrow((236, 140), (236, 169)),
        step(236, 198, 240, "Oracle", "checks the answer"),
        arrow((116, 198), (16, 198), (16, 28), (114, 28)),
        text(28, 103, "Right", "small bold", "start"),
        text(28, 123, "try another", "small muted", "start"),
        arrow((236, 225), (236, 278)),
        text(248, 250, "Wrong", "small bold", "start"),
        step(236, 307, 240, "Hypothesis shrinks the formula", "while it still fails"),
        arrow((236, 334), (236, 363)),
        step(236, 392, 240, "Small counterexample", "a few clauses to debug", "bad"),
    )


# Charts
# ======
def benchmark_rows(header: str) -> dict[str, list[float]]:
    """Read the rows of the table in ``benchmarks.md`` whose header starts with ``header``."""
    page: str = BENCHMARKS.read_text()
    table: str = page[page.index(header) :].split("\n\n")[0]
    rows: dict[str, list[float]] = {}
    for line in table.splitlines()[2:]:
        cells: list[str] = [cell.strip(" `*") for cell in line.strip("|").split("|")]
        rows[cells[0]] = list(map(float, cells[1:]))
    return rows


def marker(x: float, y: float, colour: str, title: str = "") -> str:
    """Draw a data point. Each colour has its own shape, so colour is never the only clue."""
    shapes: dict[str, str] = {
        "blue": "M-5.5 0 a5.5 5.5 0 1 0 11 0 a5.5 5.5 0 1 0 -11 0 Z",
        "orange": "M-5 -5 H5 V5 H-5 Z",
        "teal": "M0 -6.5 L6.5 5 H-6.5 Z",
        "neutral": "M0 -6.5 L6.5 0 L0 6.5 L-6.5 0 Z",
    }
    tooltip: str = f"<title>{title}</title>" if title else ""
    return (
        f'<path d="{shapes[colour]}" transform="translate({x:g} {y:g})" '
        f'class="{colour} ring">{tooltip}</path>'
    )


def log_chart(
    label: str,
    ticks: Sequence[int],
    series: Sequence[tuple[str, str, Sequence[int], Sequence[float]]],
) -> str:
    """Draw times against the number of variables, with a legend and a logarithmic axis."""
    left: int = 66
    right: int = 388
    top: int = 24 * len(series) + 44
    bottom: int = top + 216
    exponents: range = range(-2, 2)

    def x_of(value: float) -> float:
        return left + (right - left) * value / ticks[-1]

    def y_of(value: float) -> float:
        share: float = (math.log10(value) - exponents[0]) / (len(exponents) - 1)
        return bottom - (bottom - top) * share

    parts: list[str] = []
    for i, (name, colour, _, _) in enumerate(series):
        y: int = 12 + 24 * i
        parts.append(path([(2, y), (30, y)], f"series line-{colour}"))
        parts.append(marker(16, y, colour))
        parts.append(text(40, y, name, "code small", "start"))
    parts.append(text(2, top - 20, "Time (log scale)", "small bold", "start"))
    for exponent in exponents:
        height: float = y_of(10**exponent)
        parts.append(path([(left, height), (right, height)], "grid"))
        parts.append(text(left - 10, height, f"{10.0**exponent:g} ms", "small muted", "end"))
    parts.extend(text(x_of(tick), bottom + 18, str(tick), "small muted") for tick in ticks)
    parts.append(text((left + right) / 2, bottom + 42, "Number of variables", "small bold"))
    for name, colour, xs, times in series:
        points: list[Point] = [(x_of(x), y_of(t)) for x, t in zip(xs, times, strict=True)]
        parts.append(path(points, f"series line-{colour}"))
        parts.extend(
            marker(px, py, colour, f"{name}: {t:g} ms at {x} variables")
            for (px, py), x, t in zip(points, xs, times, strict=True)
        )
    return svg(bottom + 54, label, *parts)


def solver_times() -> str:
    """Chart the solver table of the benchmarks page, as one dot for each time."""
    rows: dict[str, list[float]] = benchmark_rows("| Time in ms | 20 variables")
    left: int = 178
    decade: int = 54
    bottom: int = 386
    parts: list[str] = [text(left, 12, "Time (log scale)", "small bold", "start")]
    for exponent in range(-2, 2):
        x: float = left + decade * (exponent + 2)
        parts.append(path([(x, 30), (x, bottom)], "grid"))
        parts.append(text(x, bottom + 16, f"{10.0**exponent:g}", "small muted"))
    parts.append(text(left + 3 * decade + 14, bottom + 16, "ms", "small muted", "start"))
    for i, size in enumerate([20, 50, 100]):
        top: int = 42 + 122 * i
        parts.append(text(2, top, f"{size} variables", "small bold", "start"))
        for j, (name, times) in enumerate(rows.items(), start=1):
            y: int = top + 22 * j
            dot: float = left + decade * (math.log10(times[i]) + 2)
            ours: bool = name.startswith("cnf")
            parts.append(text(2, y, name, "code small" if ours else "small", "start"))
            parts.append(marker(dot, y, "blue" if ours else "neutral"))
            parts.append(text(dot + 12, y, f"{times[i]:g}", "small halo", "start"))
    return svg(
        bottom + 28,
        "Dot plot of the time to solve formulas with 20, 50 and 100 variables. "
        "The table above has the numbers.",
        *parts,
    )


def brute_force_times() -> str:
    """Chart the two brute-force tables of the benchmarks page."""
    one_by_one: list[float] = benchmark_rows("| Variables | 6")["Time in ms"]
    at_once: dict[str, list[float]] = benchmark_rows("| Time in ms | 10 variables | 15")
    sizes: list[int] = [10, 15, 20]
    return log_chart(
        "Line chart of brute-force times against the number of variables. "
        "The tables above have the numbers.",
        [0, 5, 10, 15, 20],
        [
            ("sat.cnf_bruteforce_satcheck", "blue", [6, 8, 10, 14], one_by_one),
            ("oracle.equivalent", "teal", sizes, at_once["oracle.equivalent"]),
            ("oracle.is_satisfiable", "orange", sizes, at_once["oracle.is_satisfiable"]),
        ],
    )


def blow_up() -> str:
    """Chart the number of clauses in the negation of m two-literal clauses."""
    bottom: int = 262
    parts: list[str] = [text(2, 12, "Clauses in the negation", "small bold", "start")]
    for m in range(1, 11):
        x: float = 39 * m - 14.5
        height: float = 2**m / 5
        curve: float = min(4, height)
        parts.append(
            f'<path d="M{x - 12:g} {bottom} v{-(height - curve):g} q0 {-curve:g} {curve:g} '
            f'{-curve:g} h{24 - 2 * curve:g} q{curve:g} 0 {curve:g} {curve:g} '
            f'v{height - curve:g} z" class="blue"/>'
        )
        parts.append(text(x, bottom - height - 13, f"{2**m:,}", "small"))
        parts.append(text(x, bottom + 17, str(m), "small muted"))
    parts.append(path([(2, bottom), (398, bottom)]))
    parts.append(text(200, bottom + 42, "Clauses in the CNF", "small bold"))
    return svg(
        316,
        "Bar chart. The negation of m clauses of 2 literals has 2 to the power m clauses, "
        "from 2 for one clause to 1,024 for ten.",
        *parts,
    )


def unsat_share() -> str:
    """Chart the shares in the table of counts of the counting page, one bar for each row."""
    table: str = COUNTING.read_text().split("## All the counts")[1]
    rows: list[tuple[str, str, str]] = re.findall(
        r"^\| (\d) \| (\d) \|(?:[^|]*\|){3} ([<> \d.]+)% \|$", table, re.MULTILINE
    )
    left: int = 62
    full: int = 264
    y: int = 38
    parts: list[str] = [
        rect(left, 4, 16, 16, "blue", 3),
        text(left + 24, 12, "Satisfiable", "small", "start"),
        rect(left + 124, 4, 16, 16, "orange", 3),
        text(left + 148, 12, "Unsatisfiable", "small", "start"),
    ]
    for k, group in it.groupby(rows, key=lambda row: row[0]):
        parts.append(formula(2, y + 11, f"k={k}", anchor="start"))
        y += 26
        for _, n, share in group:
            unsat: float = full * float(share.strip("<> ")) / 100
            parts.append(formula(left - 10, y + 9, f"n={n}", "small muted", "end"))
            # A small gap separates the two parts without relying on their colours.
            parts.append(rect(left, y, max(full - unsat - 2, 0), 18, "blue", 0))
            parts.append(rect(left + full - unsat, y, unsat, 18, "orange", 0))
            parts.append(
                text(left + full + 10, y + 9, f"{html.escape(share)}%", "small", "start")
            )
            y += 24
        y += 10
    return svg(
        y,
        "Bar chart of the share of CNFs that are unsatisfiable, for each clause size and "
        "number of variables. The table above has the numbers.",
        *parts,
    )


# Plots
# =====
# These figures are the output of `normal_form.plotting`, for the example Cnfs of the pages.
# Only their colours change, to those of the page, so that they work in dark mode too.
PLOT_COLOURS: dict[str, str] = {
    plotting.ON: "on",
    plotting.INK: "ink",
    plotting.MUTED: "muted",
    plotting.EDGE: "edge",
    plotting.GRID: "grid",
    plotting.TEAL: "teal",
    plotting.RED: "bad",
    plotting.RED_TINT: "bad-tint",
}
PLOT_SCALE: float = 0.065
"""The size of a plot's units in rem, so that every plot of a page has the same scale."""


class Example(NamedTuple):
    """A Cnf to plot, and the assignment to plot it with.

    An unsatisfiable Cnf always has its unsatisfiable core highlighted.

    Attributes:
       cnf: the Cnf.
       model: an assignment for a satisfiable Cnf, or ``None`` to show none.
    """

    cnf: Cnf
    model: Model | None = None


FOUR_CLAUSES: Cnf = cnf([[1, 2, -3], [-2, 3, -4], [-1, 4], [2, 3]])
THREE_CLAUSES: Cnf = cnf([[1, 2, -3], [-2, 3, -4], [-1, 4]])
SIX_CLAUSES: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2], [4, 5], [4, 5, -6], [6, -6]])
NEGATED: Cnf = cnf([[1, 2, 3], [-1, 4, 5], [-2, -4, 6], [-3, -5, -6], [1, -4, 5]])
EXACTLY_TWO: TruthTable = truth_table_from_rule(lambda v: sum(v.values()) == 2, [1, 2, 3])
PREMISE: Cnf = cnf([[1], [-1, 2], [-2, 3]])
GOAL: Cnf = cnf([[2, 4], [3]])
SEARCHED: Cnf = cnf([[1, 2], [-1, 2], [-1, -2]])


def colouring(corners: int, colours: int) -> Cnf:
    """Make the CNF of ``docs/examples.md`` that colours corners which are all neighbours.

    With one colour fewer than corners, it is also the pigeonhole formula of that page.
    """
    names: list[range] = [
        range(1 + colours * i, 1 + colours * (i + 1)) for i in range(corners)
    ]
    return cnf(
        [
            *names,
            *(
                [-u, -v]
                for first, second in it.combinations(names, 2)
                for u, v in zip(first, second, strict=True)
            ),
        ]
    )


def numbered(prefix: str, cnfs: Iterable[Cnf]) -> dict[str, Example]:
    """Name some Cnfs with a prefix and a number, starting from 1."""
    return {f"{prefix}-{i}": Example(x) for i, x in enumerate(cnfs, start=1)}


PLOTS: dict[str, Example] = {
    # plots.md
    "plot-matrix": Example(FOUR_CLAUSES),
    "plot-assignment": Example(FOUR_CLAUSES, [1, -4]),
    "plot-conflict": Example(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2], [1, -3], [3, 4]])),
    # user-guide.md
    "plot-quickstart-sat": Example(cnf([[1, 2], [-1, 2], [1, -2]]), [1, 2]),
    "plot-all-signs": Example(cnf([[1, 2], [-1, 2], [1, -2], [-1, -2]])),
    "plot-assign": Example(cnf([[1, 2, -3], [-1, 4]]), [1]),
    "plot-simplify-before": Example(cnf([[1, 2, 3], [1, 2, -3], [1, 2, 4], [Bool.FALSE, 5]])),
    "plot-simplify-after": Example(cnf([[1, 2], [5]])),
    "plot-core": Example(cnf([[1], [-1, 2], [-2, 3], [-1, -3], [4, 5], [4, -5], [-4]])),
    "plot-exactly-two-rows": Example(cnf_from_truth_table(EXACTLY_TWO)),
    "plot-exactly-two-smallest": Example(cnf_from_truth_table(EXACTLY_TWO, smallest=True)),
    "plot-isomorphic-a": Example(cnf([[1, 2], [-1, 3]])),
    "plot-isomorphic-b": Example(cnf([[-1, -3], [1, 2]])),
    # examples.md
    "plot-six-clauses-solved": Example(SIX_CLAUSES, [1, 4, 5]),
    "plot-pigeons": Example(colouring(3, 2)),
    "plot-colouring": Example(colouring(3, 3), [1, -2, -3, -4, 5, -6, -7, -8, 9]),
    "plot-argument": Example(cnf([[-1, 2], [-2, 3], [1], [-3]])),
    "plot-converse": Example(cnf([[-1, 2], [-2, 3], [3], [-1]]), [-1, 3]),
    # theory.md
    "plot-three-clauses": Example(THREE_CLAUSES),
    "plot-three-clauses-assign": Example(THREE_CLAUSES, [1]),
    "plot-exactly-one": Example(cnf([[1, 2], [-1, -2]])),
    "plot-tauto-before": Example(cnf([[1, -1, 2], [Bool.FALSE, 3], [Bool.TRUE, 4], [3, 5]])),
    "plot-tauto-after": Example(cnf([[3]])),
    "plot-merge-before": Example(cnf([[1, 2, 3], [1, 2, -3], [1, -2], [1, 4]])),
    "plot-merge-after": Example(cnf([[1], [1, 4]])),
    "plot-negation-primes": Example(cnf([[1, -2], [-1, -3], [-2, -3]])),
    "plot-negation-smallest": Example(cnf([[1, -2], [-1, -3]])),
    "plot-helpers": Example(cnf_or_cnf_equisat(cnf([[1], [2]]), cnf([[3], [4]]))),
    "plot-implies": Example(cnf_and_cnf(PREMISE, neg_cnf_equisat(GOAL, avoid=PREMISE))),
    # explanations.md
    "plot-negate-before": Example(cnf([[1, 2], [-1, 3]])),
    "plot-negate-after": Example(cnf([[1, -1], [1, -2], [-1, -3], [-2, -3]])),
    "plot-six-clauses": Example(SIX_CLAUSES),
    "plot-six-clauses-after": Example(cnf([[1], [4, 5]])),
    "plot-search-1": Example(SEARCHED, [1, 2]),
    "plot-search-2": Example(SEARCHED, [1, -2]),
    "plot-search-3": Example(SEARCHED, [-1, 2]),
    # dimacs.md
    "plot-dimacs": Example(cnf([[1, -3], [-1, 2, 3]])),
    # testing-sat-code.md
    "plot-bug-before": Example(cnf([[-2, 1, 2], [-1, 1, 2]]), [-1, -2]),
    "plot-bug-after": Example(cnf([[1, 2]]), [-1, -2]),
    # background.md
    "plot-triangle-1": Example(cnf([[1, 2], [2, 3], [1, 3]])),
    "plot-triangle-2": Example(cnf([[1, -2], [-2, 3], [-1, -3]])),
    # smallest-cnfs.md
    "plot-smallest-reduced": Example(cnf([[-2, -1, 3], [-2, 1], [-1, 2], [1, 2, 3]])),
    "plot-smallest": Example(cnf([[-2, 1], [-1, 2], [3]])),
    "plot-negate-formula": Example(NEGATED),
    "plot-negate-smallest": Example(neg_cnf(NEGATED, smallest=True)),
    # using-sympy.md
    "plot-sympy-before": Example(cnf([[-1, 1], [-1, 2], [1, 3], [2, 3]])),
    "plot-sympy-after": Example(cnf([[1, 3], [-1, 2]])),
    # counting.md
    **numbered("plot-minimal-1-any", enumerate_cnfs(1, minimally_unsat=True)),
    **numbered("plot-minimal-2-any", enumerate_cnfs(2, minimally_unsat=True)),
    **numbered("plot-minimal-3-2", enumerate_cnfs(3, k=2, minimally_unsat=True)),
    **numbered("plot-minimal-3-3", enumerate_cnfs(3, k=3, minimally_unsat=True)),
}
"""The example that each plot of the guide pages shows, by file name."""
README_PLOTS: dict[str, Example] = {
    "readme-satisfiable": Example(THREE_CLAUSES, [-1, -2, -3, -4]),
    "readme-unsatisfiable": Example(cnf([[1], [-1], [2, 3]])),
}
"""The example that each plot of the README shows, by file name."""


def in_words(x: Cnf) -> str:
    """Describe the clauses of a Cnf in words, with the letters of its plot."""

    def literal(lit: Lit) -> str:
        if isinstance(lit, Bool):
            return lit.name.lower()
        return f"{'not ' if lit < 0 else ''}{chr(96 + abs(lit))}"

    def variable_first(lit: Lit) -> tuple[int, bool]:
        return (0, False) if isinstance(lit, Bool) else (abs(lit), lit < 0)

    return ", ".join(
        " or ".join(map(literal, sorted(clause, key=variable_first)))
        for clause in sorted(x, key=trace.clause_order)
    )


def plot_svg(example: Example, *, transparent: bool) -> tuple[str, str]:
    """Plot an example.

    Return:
       matplotlib's SVG file, and a description of the plot for screen readers.
    """
    result: UnsatCnf | Model | None = (
        example.model if is_satisfiable(example.cnf) else UnsatCnf(example.cnf)
    )
    plot: plotting.Plot = plotting.plot_matrix(example.cnf, result)
    file: io.StringIO = io.StringIO()
    with matplotlib.rc_context({"svg.hashsalt": "normal-form"}):
        plot.savefig(file, format="svg", transparent=transparent, metadata={"Date": None})
    label: str = f"A grid with a row for each clause: {in_words(example.cnf)}."
    if isinstance(result, UnsatCnf):
        label += f" Highlighted: {in_words(result.unsat_core())}."
    elif result is not None:
        values: list[str] = [
            f"{chr(96 + int(var))} is {'true' if value else 'false'}"
            for var, value in model_values(result).items()
        ]
        label += f" Here, {', '.join(values)}."
    return file.getvalue(), label


def inline_plot(example: Example) -> str:
    """Draw a plot as an ``<svg>`` that takes its colours from the page."""
    drawing: str
    label: str
    drawing, label = plot_svg(example, transparent=True)
    # matplotlib's style sheet would change the other figures of the page too.
    unwanted: str = r"<metadata>.*?</metadata>|<style.*?</style>|<!--.*?-->"
    drawing = re.sub(unwanted, "", drawing, flags=re.DOTALL)
    drawing = re.sub(
        r"#[0-9a-f]{6}(?=[;\"])",
        lambda colour: f"var(--fig-{PLOT_COLOURS[colour.group()]})",
        drawing,
    )
    view_box: str = re.findall(r'viewBox="[^"]*"', drawing)[0]
    width: float = PLOT_SCALE * float(view_box.split()[2])
    body: str = drawing[drawing.index(">", drawing.index("<svg")) + 1 :]
    lines: str = "\n".join(filter(None, map(str.strip, body.splitlines())))
    return (
        f'<svg {view_box} style="width: {width:.1f}rem" role="img" aria-label="{label}" '
        'stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink">\n{lines}\n'
    )


def readme_plot(example: Example, *, dark: bool) -> str:
    """Draw a plot as a file of its own, for light or dark mode.

    GitHub and PyPI show the README's plots as images, which can't use the page's colours. The
    dark colours are those of ``figures.css``.
    """
    drawing: str = plot_svg(example, transparent=dark)[0]
    if dark:
        css: str = STYLESHEET.read_text().split('[data-md-color-scheme="slate"]')[1]
        colours: dict[str, str] = dict(re.findall(r"--fig-([\w-]+): (#\w{6});", css))
        drawing = re.sub(
            r"#[0-9a-f]{6}(?=[;\"])",
            lambda colour: colours[PLOT_COLOURS[colour.group()]],
            drawing,
        )
    lines: list[str] = drawing.splitlines()
    return "\n".join(map(str.rstrip, lines)) + "\n"


FIGURES: dict[str, Callable[[], str]] = {
    "agreement": agreement,
    "anatomy": anatomy,
    "blow-up": blow_up,
    "brute-force-times": brute_force_times,
    "cnf-to-graph": cnf_to_graph,
    "dimacs": dimacs,
    "merging": merging,
    "pigeons": pigeons,
    "refutation": refutation,
    "simplify-steps": simplify_steps,
    "solver-times": solver_times,
    "test-loop": test_loop,
    "triangle": triangle,
    "unsat-share": unsat_share,
    "workflow": workflow,
    **{name: partial(inline_plot, example) for name, example in PLOTS.items()},
    **{
        f"{name}{suffix}": partial(readme_plot, example, dark=dark)
        for name, example in README_PLOTS.items()
        for suffix, dark in (("", False), ("-dark", True))
    },
}
"""The function that draws each figure, by file name."""


if __name__ == "__main__":
    for figure_name, draw in FIGURES.items():
        (HERE / f"{figure_name}.svg").write_text(draw())
