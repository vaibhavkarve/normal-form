"""Pictures of Cnfs, and of what an assignment or a solver's answer does to them.

`plot_matrix` draws a grid with one row per Clause and one column per Variable. It takes the
result of a solver as an optional second argument. Given an assignment, it shows which Lits and
Clauses the assignment makes true and false. Given ``False``, it highlights a set of Clauses
that can't all be true.

It returns a `Plot`, which a notebook shows by itself. Elsewhere, save it with
``plot.savefig("name.svg")``, or as a PNG or PDF.

There are no options for colours or sizes. People with colour blindness can tell the colours
apart, and a sign, a symbol or a label always repeats what a colour says. The plot gets larger
with the Cnf, up to a limit, and names and formulas that would be too small to read are left
out.

Variables have the same names as in `trace`: 1 to 26 are the letters a to z, and 27 onwards are
x₂₇, x₂₈ and so on.

The plot is drawn with [matplotlib](https://matplotlib.org/), which is optional: install it
with ``pip install "normal-form[plot]"``.
"""

import io
import itertools as it
import math
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from enum import Enum
from typing import NamedTuple, TypeAlias

try:
    import matplotlib.style
    from matplotlib.axes import Axes
    from matplotlib.collections import LineCollection, PatchCollection
    from matplotlib.figure import Figure
    from matplotlib.patches import FancyBboxPatch, Patch
    from matplotlib.text import Text
    from matplotlib.transforms import Bbox
except ImportError as error:
    raise ImportError(
        'normal_form.plotting needs matplotlib: pip install "normal-form[plot]"'
    ) from error

from pysat.solvers import Solver

from normal_form import trace
from normal_form.cnf import FALSE_LIT, TRUE_LIT, Bool, Clause, Cnf, Lit
from normal_form.oracle import Model, model_values
from normal_form.sat import cnf_variables

MAX_SIZE: int = 300
"""The most Clauses, and the most Variables, that a plot can have."""

Point: TypeAlias = tuple[float, float]
Column: TypeAlias = int | Bool
"""What a Lit is about: a Variable, or one of the constants."""


# Style
# =====
# These are the light-mode colours of the docs' figures. Text has a contrast of at least 4.5:1
# with what it is on, and shapes that carry meaning have at least 3:1 (WCAG 2.2, level AA).
SURFACE: str = "#ffffff"
BLANK: str = "#f1f4f8"
INK: str = "#1f2933"
MUTED: str = "#52606d"
EDGE: str = "#7b8794"
GRID: str = "#dde2e8"
TEAL: str = "#0a7f5f"
RED: str = "#b3261e"
RED_TINT: str = "#fdecea"
ON: str = "#ffffff"

# Lengths are in inches, and font sizes in points.
CELL: float = 0.36
ROW_PITCH: float = 1.36  # The height of a row of a matrix, as a multiple of its columns.
MIN_LABELLED_CELL: float = 0.2
MAX_HEIGHT: float = 16
MARGIN: float = 0.15
FONT: float = 11
SMALL_FONT: float = 10
MAX_FORMULA_LITS: int = 6


class Look(NamedTuple):
    """How to draw the tile of one kind of Lit."""

    label: str
    fill: str
    ink: str
    border: str


class Kind(Enum):
    """The kinds of Lit that `plot_matrix` tells apart.

    A Lit without a value is light grey, and only its sign says whether it is negated. So the
    only colours on a matrix are green for true and red for false.
    """

    POSITIVE = Look("variable", GRID, INK, EDGE)
    NEGATED = Look("negated variable", GRID, INK, EDGE)
    BOTH = Look("both", GRID, INK, EDGE)
    TRUE = Look("true", TEAL, ON, TEAL)
    FALSE = Look("false", RED_TINT, RED, RED)
    BROKEN = Look("in a false clause", RED, ON, RED)


SIGNS: dict[Kind, str] = {Kind.POSITIVE: "+", Kind.NEGATED: "−", Kind.BOTH: "±"}
"""The kinds of Lit without a value, and the sign in their tiles."""

STATUS: dict[bool | None, tuple[str, str]] = {
    True: ("✓", TEAL),
    False: ("✗", RED),
    None: ("?", MUTED),
}
"""The symbol and colour of a Clause that is true, false or undecided."""


class Plot(Figure):
    """A matplotlib figure that a notebook shows without any setup."""

    def _repr_png_(self) -> tuple[bytes, dict[str, int]]:
        """Return a PNG with twice the usual resolution, and the size to show it at."""
        image: io.BytesIO = io.BytesIO()
        self.savefig(image, format="png", dpi=192)
        width: float
        height: float
        width, height = self.get_size_inches()
        return image.getvalue(), {"width": round(96 * width), "height": round(96 * height)}


# Reading a Cnf
# =============
class View(NamedTuple):
    """A Cnf, and what a solver's result says about it.

    Attributes:
       clauses: the Clauses, in the order that `trace` shows them.
       columns: the Variables in increasing order, and then the constants in the Cnf.
       values: the value of each Variable, or ``None`` if there is no assignment.
       core: Clauses that can't all be true, or ``None`` if the Cnf isn't known to be
          unsatisfiable.
    """

    clauses: list[Clause]
    columns: list[Column]
    values: Mapping[int, bool] | None
    core: frozenset[Clause] | None


def _view(cnf_instance: Cnf, result: Model | bool | None) -> View:
    """Work out what to show for a Cnf and a solver's result.

    Args:
       cnf_instance: the Cnf.
       result: what a solver returned, or ``None``.

    Return:
       The view.

    Raises:
       ValueError: if the Cnf is too large, or if ``result`` is wrong for it.
    """
    clauses: list[Clause] = sorted(cnf_instance, key=trace.clause_order)
    variables: list[int] = sorted(cnf_variables(cnf_instance))
    if max(len(clauses), len(variables)) > MAX_SIZE:
        raise ValueError(
            f"A plot can show at most {MAX_SIZE} clauses and {MAX_SIZE} variables, and this "
            f"Cnf has {len(clauses)} and {len(variables)}."
        )
    constants: list[Bool] = [
        constant
        for constant in (TRUE_LIT, FALSE_LIT)
        if isinstance(constant, Bool) and any(constant in clause for clause in clauses)
    ]
    values: Mapping[int, bool] | None = None
    core: frozenset[Clause] | None = None
    if result is False:
        core = _unsat_core(clauses)
    elif result is True:
        values = {}
        if not all(_clause_value(clause, values) for clause in clauses):
            raise ValueError("The result is True, but some assignments don't satisfy the Cnf.")
    elif result is not None:
        values = {int(var): value for var, value in model_values(result).items()}
    return View(clauses, [*variables, *constants], values, core)


def _unsat_core(clauses: Sequence[Clause]) -> frozenset[Clause]:
    """Find Clauses that can't all be true, such that any fewer of them can.

    Each Clause gets a Variable of its own that switches it on. The solver says which
    switches clash, and then each of them is dropped if the rest still clash.

    Args:
       clauses: the Clauses of a Cnf.

    Return:
       A minimal unsatisfiable set of Clauses. It need not be the smallest one.

    Raises:
       ValueError: if the Clauses are satisfiable.
    """
    first_switch: int = 1 + max(
        (abs(literal) for clause in clauses for literal in clause if isinstance(literal, int)),
        default=0,
    )
    switched: dict[int, Clause] = dict(enumerate(clauses, first_switch))
    with Solver(name="minisat22") as solver:
        for switch, clause in switched.items():
            if TRUE_LIT not in clause:
                solver.add_clause([-switch, *(x for x in clause if isinstance(x, int))])
        if solver.solve(assumptions=list(switched)):
            raise ValueError("The result is False, but the Cnf is satisfiable.")
        core: list[int] = sorted(solver.get_core())
        for switch in tuple(core):
            rest: list[int] = [other for other in core if other != switch]
            if not solver.solve(assumptions=rest):
                core = rest
    return frozenset(switched[switch] for switch in core)


def _lit_value(literal: Lit, values: Mapping[int, bool]) -> bool | None:
    """Return the value of a Lit, or ``None`` if its Variable has none."""
    if isinstance(literal, Bool):
        return literal is TRUE_LIT
    value: bool | None = values.get(abs(literal))
    return value if value is None or literal > 0 else not value


def _clause_value(clause: Clause, values: Mapping[int, bool]) -> bool | None:
    """Return the value of a Clause, or ``None`` if it depends on Variables without one."""
    found: set[bool | None] = {_lit_value(literal, values) for literal in clause}
    always_true: bool = any(
        isinstance(literal, int) and -literal in clause and abs(literal) not in values
        for literal in clause
    )
    if True in found or always_true:
        return True
    return None if None in found else False


def _kind(view: View, clause: Clause, literal: Lit) -> Kind:
    """Say how to draw a Lit of a Clause."""
    value: bool | None = None if view.values is None else _lit_value(literal, view.values)
    if view.values is None or value is None:
        negated: bool = isinstance(literal, int) and literal < 0
        return Kind.NEGATED if negated else Kind.POSITIVE
    if value:
        return Kind.TRUE
    return Kind.BROKEN if _clause_value(clause, view.values) is False else Kind.FALSE


def _tile(view: View, clause: Clause, column: Column) -> tuple[Kind, str] | None:
    """Say what is in one cell of the matrix.

    Return:
       How to draw the cell, and its sign. ``None`` if ``column`` isn't in ``clause``.
    """
    present: list[tuple[Lit, str]] = [(column, "+")] if column in clause else []
    if isinstance(column, int) and -column in clause:
        present.append((-column, "−"))
    if not present:
        return None
    kinds: set[Kind] = {_kind(view, clause, literal) for literal, _ in present}
    sign: str = "±" if len(present) == 2 else present[0][1]
    if Kind.TRUE in kinds:  # Of a Variable and its negation, the true one matters.
        return Kind.TRUE, sign
    return (Kind.BOTH if len(kinds) == 2 else kinds.pop()), sign


def _title(view: View) -> str:
    """Say in words what the solver's result does to the Clauses."""
    if view.core is not None:
        if len(view.core) == 1:
            return "Unsatisfiable: the highlighted clause is never true"
        return "Unsatisfiable: the highlighted clauses conflict"
    if view.values is None:
        return ""
    found: list[bool | None] = [_clause_value(clause, view.values) for clause in view.clauses]
    counts: list[tuple[int, str]] = [
        (found.count(True), "true"),
        (found.count(False), "false"),
        (found.count(None), "undecided"),
    ]
    return "Clauses: " + ", ".join(f"{count} {word}" for count, word in counts if count)


def _column_name(column: Column) -> str:
    """Return the name of a Variable or constant, as math."""
    if isinstance(column, Bool):
        return rf"$\mathrm{{{column.value}}}$"
    return f"${trace.latex_variable(column)}$"


def _formula(clause: Clause) -> str:
    """Return a Clause as math, with T and F for the constants as in the rest of a plot."""
    formula: str = trace.latex_clause(clause)
    return f"${formula}$".replace(r"\top", r"\mathrm{T}").replace(r"\bot", r"\mathrm{F}")


def _value_name(view: View, column: Column) -> str:
    """Return T or F for a Variable that the assignment gives a value, and nothing if not."""
    value: bool | None = (view.values or {}).get(column) if isinstance(column, int) else None
    return "" if value is None else "T" if value else "F"


# Drawing
# =======
# Everything is drawn in inches, with y pointing down, on axes that cover the whole figure. The
# figure is cropped to its contents at the end, so labels of any length fit.
def _new_plot() -> tuple[Plot, Axes]:
    """Start an empty plot where one unit is one inch."""
    plot: Plot = Plot(figsize=(10, 10), dpi=100, facecolor=SURFACE)
    axes: Axes = plot.add_axes((0, 0, 1, 1))
    axes.set(xlim=(0, 10), ylim=(10, 0))
    axes.set_axis_off()
    return plot, axes


def _crop(plot: Plot, axes: Axes) -> Plot:
    """Fit the figure to what is drawn on it, with a margin."""
    to_inches: Callable[[Bbox], Bbox] = axes.transData.inverted().transform_bbox
    boxes: list[Bbox] = [
        *(to_inches(text.get_window_extent()) for text in axes.texts if text.get_text()),
        *(collection.get_datalim(axes.transData) for collection in axes.collections),
    ]
    box: Bbox = Bbox.union(boxes).padded(MARGIN)
    left: float
    right: float
    top: float
    bottom: float
    left, right = sorted(box.intervalx)
    top, bottom = sorted(box.intervaly)
    plot.set_size_inches(right - left, bottom - top)
    axes.set(xlim=(left, right), ylim=(bottom, top))
    return plot


def _text(
    axes: Axes,
    at: Point,
    words: str,
    color: str = INK,
    size: float = FONT,
    align: str = "center",
    bold: bool = False,
) -> Text:
    """Write text that is centred vertically on a point. Math is in TeX's font."""
    return axes.text(
        *at,
        words,
        color=color,
        fontsize=size,
        ha=align,
        va="center_baseline",
        fontweight="bold" if bold else "normal",
        math_fontfamily="cm",
        zorder=4,
    )


def _square(at: Point, size: float) -> Patch:
    """Make a square with rounded corners, centred on a point."""
    corner: Point = (at[0] - size / 2, at[1] - size / 2)
    return FancyBboxPatch(
        corner, size, size, boxstyle=f"round,pad=0,rounding_size={size * 0.14}"
    )


def _shapes(
    axes: Axes, shapes: Sequence[Patch], fill: str, border: str = "none", width: float = 1
) -> None:
    """Draw shapes that share their colours."""
    axes.add_collection(
        PatchCollection(
            shapes, facecolor=fill, edgecolor=border, linewidth=width, clip_on=False, zorder=3
        ),
        autolim=False,
    )


def _lines(axes: Axes, lines: Sequence[tuple[Point, Point]], width: float) -> None:
    """Draw grey lines."""
    axes.add_collection(
        LineCollection(lines, colors=EDGE, linewidths=width, clip_on=False, zorder=3),
        autolim=False,
    )


def _legend(view: View, kinds: Collection[Kind]) -> list[tuple[Kind, str, str]]:
    """Choose the entries of the legend of a matrix.

    Args:
       view: what the matrix shows.
       kinds: the kinds of tile that are in the matrix.

    Return:
       The kind of tile, the sign and the label of each entry. Under an assignment, the grey
       tiles share one entry, which says that they have no value.
    """
    shown: list[Kind] = [kind for kind in Kind if kind in kinds]
    if view.values is None:
        return [(kind, SIGNS[kind], kind.value.label) for kind in shown]
    entries: list[tuple[Kind, str, str]] = [
        (kind, "", kind.value.label) for kind in shown if kind not in SIGNS
    ]
    if not SIGNS.keys().isdisjoint(shown):
        entries.append((Kind.POSITIVE, "", "no value"))
    return entries


def _header(
    axes: Axes, title: str, legend: Iterable[tuple[Kind, str, str]], bottom: float
) -> None:
    """Write a title and a legend, so that they end just above ``bottom``.

    Args:
       axes: where to draw.
       title: the title. It is left out if it is empty.
       legend: the kind of tile, sign and label of each entry, which go in one row.
       bottom: where the plot starts.
    """
    x: float = 0
    y: float = bottom - 0.2
    pixels: float = axes.figure.dpi
    for kind, sign, label in legend:
        look: Look = kind.value
        _shapes(axes, [_square((x + 0.1, y), 0.2)], look.fill, look.border)
        _text(axes, (x + 0.1, y), sign, look.ink, SMALL_FONT, bold=True)
        words: Text = _text(axes, (x + 0.29, y), label, MUTED, SMALL_FONT, "left")
        x += 0.29 + words.get_window_extent().width / pixels + 0.3
    if title:
        _text(axes, (0, y - 0.34), title, INK, FONT, "left", bold=True)


# Plots
# =====
def plot_matrix(cnf_instance: Cnf, result: Model | bool | None = None) -> Plot:
    """Draw a Cnf as a grid, with a row for each Clause and a column for each Variable.

    Read it from left to right, one Clause at a time. A line runs through the Lits of each
    Clause to its formula. The formulas are left out if some Clause has more than 6 Lits.

    A cell has a ``+`` if the Variable is in the Clause, a ``−`` if its negation is, and a
    ``±`` if both are. If the Cnf holds ``TRUE`` or ``FALSE``, then they get columns of their
    own, named T and F.

    Args:
       cnf_instance: the Cnf to draw. Nothing is simplified first.
       result: what a solver from `sat` returned, or any assignment in a form that
          `oracle.is_model` takes. It can be partial.

          * An assignment colours each Lit that it gives a value: green for true and red
            for false. The others stay light grey. Each Clause is marked as true (``✓``), false
            (``✗``) or undecided (``?``).
          * ``False`` highlights Clauses that can't all be true. There are no more of them
            than needed: without any one of them, the others can all be true.
          * ``True`` means that every assignment satisfies the Cnf.

    Return:
       The plot.

    Raises:
       ValueError: if the Cnf has more than 300 Clauses or Variables, if ``result`` is
          ``True`` or ``False`` and that is wrong, or if the assignment is malformed.
       TypeError: if the assignment is malformed.
    """
    view: View = _view(cnf_instance, result)
    cell: float = min(CELL, MAX_HEIGHT / max(ROW_PITCH * len(view.clauses), len(view.columns)))
    labelled: bool = cell >= MIN_LABELLED_CELL
    with matplotlib.style.context("default"):
        plot: Plot
        axes: Axes
        plot, axes = _new_plot()
        _draw_rows(axes, view, cell, _label_rows(axes, view, cell) if labelled else 0)
        tiles: dict[Kind, list[Patch]] = defaultdict(list)
        for (row, clause), (number, column) in it.product(
            enumerate(view.clauses), enumerate(view.columns)
        ):
            at: Point = ((number + 0.5) * cell, _row_middle(row, cell))
            tile: tuple[Kind, str] | None = _tile(view, clause, column)
            if tile is not None:
                tiles[tile[0]].append(_square(at, 0.86 * cell))
                _text(axes, at, tile[1], tile[0].value.ink, 36 * cell, bold=True)
        for kind, shapes in tiles.items():
            _shapes(axes, shapes, kind.value.fill, kind.value.border, min(1, 4 * cell))

        # Small cells have room for the names of only some Variables.
        for number in range(0, len(view.columns), math.ceil(0.3 / cell) if cell < 0.3 else 1):
            shown: Column = view.columns[number]
            x: float = (number + 0.5) * cell
            _text(axes, (x, -0.16), _column_name(shown), size=FONT + 1)
            _text(axes, (x, -0.38), _value_name(view, shown), MUTED, SMALL_FONT, bold=True)
        legend: list[tuple[Kind, str, str]] = _legend(view, tiles)
        _header(axes, _title(view), legend, -0.5 if view.values else -0.3)
        return _crop(plot, axes)


def _row_middle(row: int, cell: float) -> float:
    """Return the height at which a row of the matrix is centred."""
    return (row + 0.5) * ROW_PITCH * cell


def _draw_rows(axes: Axes, view: View, cell: float, labels_end: float) -> None:
    """Draw a line behind each row, so that the matrix is read one Clause at a time.

    Clauses that conflict are highlighted with a band too.

    Args:
       axes: where to draw.
       view: what the matrix shows.
       cell: the width of a column.
       labels_end: where the labels of the rows end, or 0 if there are none.
    """
    left: float = -0.12 * cell
    columns_end: float = len(view.columns) * cell - left
    right: float = max(columns_end, labels_end)
    height: float = 1.12 * cell
    bands: list[Patch] = [
        FancyBboxPatch(
            (left, _row_middle(row, cell) - height / 2),
            right - left,
            height,
            boxstyle=f"round,pad=0,rounding_size={0.2 * cell}",
        )
        for row, clause in enumerate(view.clauses)
        if view.core is not None and clause in view.core
    ]
    if bands:
        _shapes(axes, bands, BLANK, MUTED, min(1.2, 4 * cell))
    middles: list[float] = [_row_middle(row, cell) for row in range(len(view.clauses))]
    _lines(axes, [((0, y), (len(view.columns) * cell, y)) for y in middles], min(1, 4 * cell))


def _label_rows(axes: Axes, view: View, cell: float) -> float:
    """Write the value and the formula of each Clause next to its row.

    Return:
       Where the longest label ends.
    """
    x: float = len(view.columns) * cell + 0.15
    end: float = 0
    formulas: bool = max(map(len, view.clauses)) <= MAX_FORMULA_LITS
    for row, clause in enumerate(view.clauses):
        y: float = _row_middle(row, cell)
        left: float = x
        if view.values is not None:
            symbol: str
            color: str
            symbol, color = STATUS[_clause_value(clause, view.values)]
            _text(axes, (x + 0.07, y), symbol, color, FONT + 1, bold=True)
            left += 0.27
            end = max(end, left)
        if formulas:
            words: Text = _text(axes, (left, y), _formula(clause), INK, FONT + 1, "left")
            end = max(end, left + words.get_window_extent().width / axes.figure.dpi + 0.1)
    return end
