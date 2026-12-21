"""Draw the figures of the docs' guide pages as SVG files, next to this script.

Run it with ``just figures``. The pages include the SVG files inline, so the figures take
their colours and fonts from the site (see ``docs/stylesheets/figures.css``). The charts
read their numbers from the tables in ``docs/benchmarks.md``, so the two always agree.
"""

import math
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TypeAlias

HERE: Path = Path(__file__).resolve().parent
BENCHMARKS: Path = HERE.parents[1] / "benchmarks.md"
Point: TypeAlias = tuple[float, float]


# Building Blocks
# ===============
def svg(width: int, height: int, label: str, *parts: str) -> str:
    """Wrap SVG elements in an ``<svg>`` with a description for screen readers."""
    body: str = "\n".join(parts)
    return (
        f'<svg viewBox="0 0 {width} {height}" width="{width}" role="img" '
        f'aria-label="{label}" xmlns="http://www.w3.org/2000/svg">\n{body}\n</svg>\n'
    )


def text(x: float, y: float, words: str, css: str = "", anchor: str = "middle") -> str:
    """Draw a line of text whose baseline is at ``y``."""
    return f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" class="{css}">{words}</text>'


def rect(x: float, y: float, width: float, height: float, css: str, radius: int = 4) -> str:
    """Draw a rectangle with rounded corners."""
    return (
        f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" '
        f'rx="{radius}" class="{css}"/>'
    )


def path(points: Sequence[Point], css: str = "line") -> str:
    """Draw straight lines from each point to the next."""
    steps: str = " L".join(f"{x:g} {y:g}" for x, y in points)
    return f'<path d="M{steps}" class="{css}"/>'


def circle(x: float, y: float, radius: float, css: str, title: str = "") -> str:
    """Draw a circle, with an optional tooltip."""
    tooltip: str = f"<title>{title}</title>" if title else ""
    return f'<circle cx="{x:g}" cy="{y:g}" r="{radius:g}" class="{css}">{tooltip}</circle>'


def arrow(start: Point, end: Point, css: str = "line") -> str:
    """Draw a line that ends in an arrowhead."""
    angle: float = math.atan2(end[1] - start[1], end[0] - start[0])
    barbs: list[Point] = [
        (end[0] - 8 * math.cos(angle + turn), end[1] - 8 * math.sin(angle + turn))
        for turn in (0.5, -0.5)
    ]
    return path([start, end], css) + path([barbs[0], end, barbs[1]], css)


def chip(x: float, y: float, words: str, width: float, css: str = "box") -> str:
    """Draw a clause as text in a box, centred on ``(x, y)``."""
    return rect(x - width / 2, y - 14, width, 28, css) + text(x, y + 5, words)


def mark(x: float, y: float, good: bool) -> str:
    """Draw a tick or a cross, centred on ``(x, y)``."""
    if good:
        return path([(x - 6, y), (x - 2, y + 5), (x + 7, y - 6)], "series s1")
    return path([(x - 5, y - 5), (x + 5, y + 5)], "series sbad") + path(
        [(x - 5, y + 5), (x + 5, y - 5)], "series sbad"
    )


# Diagrams
# ========
def anatomy() -> str:
    """Name the parts of a CNF."""
    clauses: list[tuple[float, str, float]] = [
        (92, "(1 ∨ 2 ∨ ¬3)", 116),
        (240, "(¬2 ∨ 3 ∨ ¬4)", 124),
        (384, "(¬1 ∨ 4)", 92),
    ]
    return svg(
        460,
        178,
        "A CNF is an and of clauses. Each clause is an or of literals.",
        text(235, 18, "CNF: every clause must be true", "bold"),
        path([(34, 40), (34, 30), (430, 30), (430, 40)]),
        *[
            rect(x - width / 2, 50, width, 34, "box") + text(x, 72, words)
            for x, words, width in clauses
        ],
        text(164, 72, "∧"),
        text(320, 72, "∧"),
        path([(92, 84), (92, 112)]),
        text(92, 130, "Clause", "bold"),
        text(92, 148, "at least one literal", "small"),
        text(92, 164, "must be true", "small"),
        path([(358, 78), (330, 112)]),
        path([(401, 78), (420, 112)]),
        text(318, 130, "Literal", "bold"),
        text(318, 148, "variable 1, negated", "small"),
        text(424, 130, "Literal", "bold"),
        text(424, 148, "variable 4", "small"),
    )


def agreement() -> str:
    """Compare equivalent CNFs with CNFs that are only equisatisfiable."""

    def panel(
        top: int, title: str, columns: Sequence[str], rows: Sequence[tuple[str, str]]
    ) -> str:
        parts: list[str] = [text(8, top, title, "bold", "start")]
        for j, column in enumerate(columns):
            parts.append(text(186 + 74 * j, top + 26, column, "small"))
        for i, (name, values) in enumerate(rows):
            y: int = top + 54 + 32 * i
            parts.append(text(8, y + 5, name, "", "start"))
            for j, value in enumerate(values):
                parts.append(rect(153 + 74 * j, y - 14, 66, 28, "box"))
                parts.append(mark(186 + 74 * j, y, value == "T"))
        return "".join(parts)

    return svg(
        450,
        264,
        "Equivalent CNFs are true under the same assignments. "
        "Equisatisfiable CNFs each have some assignment that makes them true.",
        panel(
            18,
            "Equivalent: the same models",
            ["1, 2", "1, ¬2", "¬1, 2", "¬1, ¬2"],
            [("(1 ∨ 2) ∧ (1 ∨ ¬2)", "TTFF"), ("(1)", "TTFF")],
        ),
        panel(
            156,
            "Only equisatisfiable: each has a model",
            ["1", "¬1"],
            [("(1)", "TF"), ("(¬1)", "FT")],
        ),
    )


def merging() -> str:
    """Show distance-one merging as assignments that clauses rule out."""

    def square(left: int, name: str, ruled_out: set[tuple[int, int]]) -> str:
        parts: list[str] = [text(left + 48, 40, name, "bold")]
        for row in range(2):
            for column in range(2):
                x: int = left + 50 * column
                y: int = 56 + 50 * row
                out: bool = (row, column) in ruled_out
                parts.append(rect(x, y, 46, 46, "bad wash" if out else "box"))
                parts.append(mark(x + 23, y + 23, not out))
        return "".join(parts)

    return svg(
        460,
        184,
        "The clause 1 or 2 rules out one assignment, and 1 or not 2 rules out another. "
        "Together they rule out both assignments where 1 is false, as the clause 1 does.",
        text(48, 84, "1 true", "small", "end"),
        text(48, 134, "1 false", "small", "end"),
        square(58, "(1 ∨ 2)", {(1, 1)}),
        text(176, 110, "∧", "bold"),
        square(198, "(1 ∨ ¬2)", {(1, 0)}),
        text(318, 110, "≡", "bold"),
        square(342, "(1)", {(1, 0), (1, 1)}),
        *[
            text(left + 23, 174, "2 true", "small") + text(left + 74, 174, "2 false", "small")
            for left in (58, 198, 342)
        ],
    )


def simplify_steps() -> str:
    """Show how example 1 goes from six clauses to two."""
    rows: list[str] = [
        "(1 ∨ 2 ∨ 3)",
        "(1 ∨ 2 ∨ ¬3)",
        "(1 ∨ ¬2)",
        "(4 ∨ 5)",
        "(4 ∨ 5 ∨ ¬6)",
        "(6 ∨ ¬6)",
    ]
    y: list[int] = [52 + 42 * i for i in range(6)]
    kept: list[str] = [chip(66, y[i], rows[i], 112) for i in range(4)]
    removed: list[str] = [
        f'<g class="gone">{chip(66, y[i], rows[i], 112)}</g>'
        + path([(18, y[i]), (114, y[i])], "series sbad")
        for i in (4, 5)
    ]
    return svg(
        460,
        286,
        "Six clauses become two. Two pairs merge, one clause is subsumed "
        "and one is always true.",
        text(66, 20, "Start", "bold"),
        text(238, 20, "Merge", "bold"),
        text(404, 20, "Result", "bold"),
        *kept,
        *removed,
        path([(122, y[0]), (150, y[0]), (150, y[1]), (122, y[1])]),
        arrow((150, 73), (194, 73)),
        chip(238, 73, "(1 ∨ 2)", 80),
        path([(278, 73), (310, 73), (310, y[2]), (122, y[2])]),
        arrow((310, 104), (366, 104)),
        chip(404, 104, "(1)", 68),
        arrow((122, y[3]), (366, y[3])),
        chip(404, y[3], "(4 ∨ 5)", 68),
        text(134, y[4] + 5, "subsumed by (4 ∨ 5)", "small", "start"),
        text(134, y[5] + 5, "always true", "small", "start"),
    )


def refutation() -> str:
    """Show how the four clauses of example 2 merge into a contradiction."""
    y: list[int] = [24, 66, 116, 158]
    rows: list[str] = ["(1 ∨ 2)", "(1 ∨ ¬2)", "(¬1 ∨ 2)", "(¬1 ∨ ¬2)"]
    return svg(
        450,
        182,
        "The first two clauses merge into 1, the last two into not 1, "
        "and those two contradict each other.",
        *[chip(56, y[i], rows[i], 92) for i in range(4)],
        path([(102, y[0]), (130, y[0]), (130, y[1]), (102, y[1])]),
        arrow((130, 45), (180, 45)),
        chip(210, 45, "(1)", 56),
        path([(102, y[2]), (130, y[2]), (130, y[3]), (102, y[3])]),
        arrow((130, 137), (180, 137)),
        chip(210, 137, "(¬1)", 56),
        path([(238, 45), (268, 45), (268, 137), (238, 137)]),
        arrow((268, 91), (318, 91)),
        rect(322, 75, 116, 32, "bad wash") + text(380, 96, "FALSE", "bold"),
    )


def pigeons() -> str:
    """Show the two cases of the pigeonhole example."""

    def case(left: int, title: str, alone: int) -> str:
        parts: list[str] = [text(left + 105, 20, title, "bold")]
        for hole in (1, 2):
            x: int = left + 110 * (hole - 1)
            crowded: bool = hole != alone
            parts.append(rect(x, 34, 100, 64, "bad wash" if crowded else "box"))
            parts.append(text(x + 50, 118, f"hole {hole}", "small"))
            for k, pigeon in enumerate((1, 2) if crowded else (0,)):
                centre: int = x + (28 + 44 * k if crowded else 50)
                parts.append(circle(centre, 66, 17, "f1"))
                parts.append(text(centre, 71, str(pigeon), "on bold"))
        return "".join(parts)

    return svg(
        460,
        126,
        "If pigeon 0 is in hole 1, pigeons 1 and 2 must share hole 2. "
        "If pigeon 0 is in hole 2, they must share hole 1.",
        case(4, "Variable 1 is true", 1),
        case(246, "Variable 1 is false", 2),
    )


def triangle() -> str:
    """Show a triangle that two colours can't colour and three can."""

    def coloured(left: int, title: str, fills: Sequence[str]) -> str:
        corners: list[Point] = [(left + 90, 58), (left + 30, 150), (left + 150, 150)]
        edges: list[str] = [path([corners[i], corners[j]]) for i, j in [(0, 1), (0, 2)]]
        clash: bool = fills[1] == fills[2]
        edges.append(path([corners[1], corners[2]], "series sbad" if clash else "line"))
        dots: list[str] = [
            circle(x, y, 18, f"{fill} ring")
            + text(x, y + 5, fill[1], "on bold" if fill == "f1" else "ink bold")
            for (x, y), fill in zip(corners, fills, strict=True)
        ]
        note: str = "two neighbours match" if clash else "every edge has two colours"
        return "".join(
            [text(left + 90, 20, title, "bold"), *edges, *dots]
            + [text(left + 90, 192, note, "small")]
        )

    return svg(
        440,
        200,
        "With two colours, two neighbouring corners always match. "
        "With three colours, each corner gets its own.",
        coloured(20, "Two colours", ["f1", "f2", "f2"]),
        coloured(236, "Three colours", ["f1", "f2", "f3"]),
    )


def dimacs() -> str:
    """Name the parts of a DIMACS file."""
    lines: list[tuple[str, str]] = [
        ("c A small example", "comment: ignored"),
        ("p cnf 3 2", "problem line: 3 variables, 2 clauses"),
        ("1 -3 0", "clause (1 ∨ ¬3)"),
        ("-1 2 3 0", "clause (¬1 ∨ 2 ∨ 3)"),
    ]
    parts: list[str] = [rect(2, 2, 166, 134, "box")]
    for i, (line, meaning) in enumerate(lines):
        y: int = 32 + 30 * i
        shown: str = re.sub(r" 0$", ' <tspan class="bold">0</tspan>', line)
        parts.append(text(14, y, shown, "code", "start"))
        parts.append(path([(176, y - 5), (206, y - 5)], "grid"))
        parts.append(text(214, y, meaning, "", "start"))
    parts.append(text(214, 146, "The 0 ends each clause.", "small", "start"))
    return svg(
        460,
        154,
        "A DIMACS file has comments, a problem line, and clauses that end in 0.",
        *parts,
    )


def cnf_to_graph() -> str:
    """Show two CNFs that share one graph."""
    corners: list[Point] = [(370, 40), (318, 128), (422, 128)]
    return svg(
        460,
        172,
        "Two CNFs with the same variables in each clause but different negations "
        "give the same graph, a triangle on the vertices 1, 2 and 3.",
        chip(120, 50, "(1 ∨ 2) ∧ (2 ∨ 3) ∧ (1 ∨ 3)", 226),
        chip(120, 118, "(1 ∨ ¬2) ∧ (¬2 ∨ 3) ∧ (¬1 ∨ ¬3)", 232),
        arrow((240, 50), (296, 74)),
        arrow((240, 118), (296, 98)),
        path([*corners, corners[0]]),
        *[
            circle(x, y, 17, "f1 ring") + text(x, y + 5, str(i), "on bold")
            for i, (x, y) in enumerate(corners, start=1)
        ],
        text(120, 162, "two CNFs", "small"),
        text(370, 162, "one graph", "small"),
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


def log_chart(
    label: str,
    ticks: Sequence[int],
    decades: tuple[int, int],
    series: Sequence[tuple[str, Sequence[int], Sequence[float]]],
) -> str:
    """Draw times in ms against the number of variables, on a logarithmic time axis."""
    left: int = 50
    right: int = 306
    top: int = 34
    bottom: int = 254
    low: int
    high: int
    low, high = decades

    def x_of(value: float) -> float:
        return left + (right - left) * value / ticks[-1]

    def y_of(value: float) -> float:
        return bottom - (bottom - top) * (math.log10(value) - low) / (high - low)

    parts: list[str] = [
        text(4, 14, "Time in ms, 10 times more at each line", "small", "start")
    ]
    for power in range(low, high + 1):
        y: float = y_of(10**power)
        parts.append(path([(left, y), (right, y)], "grid"))
        parts.append(text(left - 8, y + 4, f"{10.0**power:g}", "small", "end"))
    parts.extend(text(x_of(tick), bottom + 20, str(tick), "small") for tick in ticks)
    parts.append(text((left + right) / 2, bottom + 42, "Variables", "small"))

    # Name each line at its end, moving names apart where the ends are close.
    by_height: list[int] = sorted(range(len(series)), key=lambda i: y_of(series[i][2][-1]))
    label_y: float = -math.inf
    for i in by_height:
        name: str
        xs: Sequence[int]
        times: Sequence[float]
        name, xs, times = series[i]
        points: list[Point] = [(x_of(x), y_of(t)) for x, t in zip(xs, times, strict=True)]
        end: Point = points[-1]
        label_y = max(end[1], label_y + 19)
        parts.append(path([(end[0] + 6, end[1]), (right + 18, label_y)], "grid"))
        parts.append(circle(right + 25, label_y, 4, f"f{i + 1}"))
        parts.append(text(right + 33, label_y + 4, name, "small", "start"))
        parts.append(path(points, f"series s{i + 1}"))
        parts.extend(
            circle(px, py, 5, f"f{i + 1} ring", f"{name}: {t:g} ms at {x} variables")
            for (px, py), x, t in zip(points, xs, times, strict=True)
        )
    return svg(480, 304, label, *parts)


def solver_times() -> str:
    """Chart the solver table of the benchmarks page."""
    rows: dict[str, list[float]] = benchmark_rows("| Time in ms | 20 variables")
    return log_chart(
        "Time to solve formulas with 20, 50 and 100 variables. The table has the numbers.",
        [0, 20, 50, 100],
        (-2, 1),
        [(name, [20, 50, 100], times) for name, times in rows.items()],
    )


def brute_force_times() -> str:
    """Chart the two brute-force tables of the benchmarks page."""
    one_by_one: list[float] = benchmark_rows("| Variables | 6")["Time in ms"]
    at_once: dict[str, list[float]] = benchmark_rows("| Time in ms | 10 variables | 15")
    return log_chart(
        "Brute-force times against the number of variables. The tables have the numbers.",
        [0, 5, 10, 15, 20],
        (-2, 1),
        [
            ("cnf_bruteforce_satcheck", [6, 8, 10, 14], one_by_one),
            *[(name, [10, 15, 20], times) for name, times in at_once.items()],
        ],
    )


def blow_up() -> str:
    """Chart the number of clauses in the negation of m two-literal clauses."""
    left: int = 54
    bottom: int = 234
    parts: list[str] = [text(4, 14, "Clauses in the negation", "small", "start")]
    for tick in (0, 250, 500, 750, 1000):
        y: float = bottom - tick / 5
        parts.append(path([(left, y), (440, y)], "grid"))
        parts.append(text(left - 8, y + 4, f"{tick:,}", "small", "end"))
    for m in range(1, 11):
        x: float = left + 38 * m - 18
        height: float = 2**m / 5
        curve: float = min(4, height)
        parts.append(
            f'<path d="M{x - 11:g} {bottom} v{-(height - curve):g} q0 {-curve:g} {curve:g} '
            f'{-curve:g} h{22 - 2 * curve:g} q{curve:g} 0 {curve:g} {curve:g} '
            f'v{height - curve:g} z" class="f1"><title>{m} clauses: {2**m:,}</title></path>'
        )
        parts.append(text(x, bottom + 20, str(m), "small"))
        if m in (6, 8, 10):
            parts.append(text(x, bottom - height - 6, f"{2**m:,}", "small"))
    parts.append(text(247, bottom + 42, "Clauses in the CNF", "small"))
    return svg(
        450,
        284,
        "The negation of m clauses of 2 literals has 2 to the power m clauses: "
        "64 for 6 clauses, 256 for 8 and 1,024 for 10.",
        *parts,
    )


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
    "triangle": triangle,
}
"""The function that draws each figure, by file name."""


if __name__ == "__main__":
    for figure_name, draw in FIGURES.items():
        (HERE / f"{figure_name}.svg").write_text(draw())
