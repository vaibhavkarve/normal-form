"""Pictures of Cnfs, and of what an assignment or a solver's answer does to them.

* `plot_matrix` draws a grid with one row per Clause and one column per Variable. It is the
  clearest picture of most Cnfs, so start with it.
* `plot_incidence` draws a line from each Variable to each Clause that it is in.
* `plot_interaction` joins two Variables when they share a Clause.

The first two take the result of a solver as an optional second argument. Given an
assignment, they show which Lits and Clauses it makes true and false. Given ``False``, they
highlight a set of Clauses that can't all be true.

Each function returns a `Plot`, which a notebook shows by itself. Elsewhere, save it with
``plot.savefig("name.svg")``, or as a PNG or PDF.

There are no options for colours or sizes. People with colour blindness can tell the colours
apart, and a sign, a symbol or the style of a line always repeats what a colour says. The plots
get larger with the Cnf, up to a limit, and text that would be too small to read is left out.

Variables have the same names as in `trace`: 1 to 26 are the letters a to z, and 27 onwards are
x₂₇, x₂₈ and so on.

The plots are drawn with [matplotlib](https://matplotlib.org/), and
[networkx](https://networkx.org/) places the Variables in `plot_interaction`. Both are
optional: install them with ``pip install "normal-form[plot]"``.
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
    import networkx as nx
    from matplotlib.axes import Axes
    from matplotlib.collections import LineCollection, PatchCollection
    from matplotlib.figure import Figure
    from matplotlib.patches import Circle, FancyBboxPatch, Patch
    from matplotlib.text import Text
    from matplotlib.transforms import Bbox
except ImportError as error:
    raise ImportError(
        'normal_form.plotting needs matplotlib and networkx: pip install "normal-form[plot]"'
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
BLUE: str = "#1f69c4"
ORANGE: str = "#b8480a"
TEAL: str = "#0a7f5f"
RED: str = "#b3261e"
RED_TINT: str = "#fdecea"
ON: str = "#ffffff"

# Lengths are in inches, and font sizes in points.
CELL: float = 0.36
MIN_LABELLED_CELL: float = 0.2
MIN_NAMED_RADIUS: float = 0.1
MAX_HEIGHT: float = 16
MARGIN: float = 0.15
FONT: float = 11
SMALL_FONT: float = 10
MAX_FORMULA_LITS: int = 6


class Look(NamedTuple):
    """How to draw one kind of Lit, as a tile in a matrix or as a line in a graph."""

    label: str
    fill: str
    ink: str
    border: str
    line: str
    width: float


class Kind(Enum):
    """The kinds of Lit that the plots tell apart."""

    POSITIVE = Look("variable", BLUE, ON, BLUE, BLUE, 1.6)
    NEGATED = Look("negated variable", ORANGE, ON, ORANGE, ORANGE, 1.6)
    BOTH = Look("both", MUTED, ON, MUTED, MUTED, 1.6)
    TRUE = Look("true", TEAL, ON, TEAL, TEAL, 2.2)
    FALSE = Look("false", RED_TINT, RED, RED, RED, 0.8)
    OPEN = Look("no value", BLANK, INK, EDGE, EDGE, 1.2)
    BROKEN = Look("in a false clause", RED, ON, RED, RED, 2.2)
    FADED = Look("not in the conflict", BLANK, MUTED, GRID, GRID, 1.2)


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
    if view.core is not None and clause not in view.core:
        return Kind.FADED
    if view.values is None:
        negated: bool = isinstance(literal, int) and literal < 0
        return Kind.NEGATED if negated else Kind.POSITIVE
    match _lit_value(literal, view.values):
        case True:
            return Kind.TRUE
        case None:
            return Kind.OPEN
        case _:
            broken: bool = _clause_value(clause, view.values) is False
            return Kind.BROKEN if broken else Kind.FALSE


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


def _lines(
    axes: Axes, lines: Sequence[tuple[Point, Point]], color: str, width: float, dashed: bool
) -> None:
    """Draw lines that share their style. Coloured lines go on top of grey ones."""
    axes.add_collection(
        LineCollection(
            lines,
            colors=color,
            linewidths=width,
            linestyles=[(0, (4, 2))] if dashed else "solid",
            clip_on=False,
            zorder=1 if color in (GRID, EDGE) else 2,
        ),
        autolim=False,
    )


Key: TypeAlias = tuple[Callable[[Axes, float, float], None], str]
"""One entry of a legend: how to draw its sample at a point, and its label."""


def _tile_key(kind: Kind, sign: str) -> Key:
    """Explain a kind of tile."""
    look: Look = kind.value

    def draw(axes: Axes, x: float, y: float) -> None:
        _shapes(axes, [_square((x + 0.1, y), 0.2)], look.fill, look.border)
        _text(axes, (x + 0.1, y), sign, look.ink, SMALL_FONT, bold=True)

    return draw, look.label


def _line_key(kind: Kind, dashed: bool = False, label: str = "") -> Key:
    """Explain a kind of line."""
    look: Look = kind.value

    def draw(axes: Axes, x: float, y: float) -> None:
        _lines(axes, [((x, y), (x + 0.23, y))], look.line, look.width, dashed)

    return draw, label or look.label


def _header(axes: Axes, title: str, keys: Iterable[Key], corner: Point) -> None:
    """Write a title and a legend, so that they end just above the plot.

    Args:
       axes: where to draw.
       title: the title. It is left out if it is empty.
       keys: the entries of the legend, which go in one row.
       corner: the top left corner of the plot.
    """
    x: float = corner[0]
    y: float = corner[1] - 0.2
    pixels: float = axes.figure.dpi
    for draw, label in keys:
        draw(axes, x, y)
        words: Text = _text(axes, (x + 0.29, y), label, MUTED, SMALL_FONT, "left")
        x += 0.29 + words.get_window_extent().width / pixels + 0.3
    if title:
        _text(axes, (corner[0], y - 0.34), title, INK, FONT, "left", bold=True)


# Plots
# =====
def plot_matrix(cnf_instance: Cnf, result: Model | bool | None = None) -> Plot:
    """Draw a Cnf as a grid, with a row for each Clause and a column for each Variable.

    A cell has a ``+`` if the Variable is in the Clause, a ``−`` if its negation is, and a
    ``±`` if both are. The formula of each Clause is next to its row, unless some Clause has
    more than 6 Lits. If the Cnf holds ``TRUE`` or ``FALSE``, then they get columns of their
    own, named T and F.

    Args:
       cnf_instance: the Cnf to draw. Nothing is simplified first.
       result: what a solver from `sat` returned, or any assignment in a form that
          `oracle.is_model` takes. It can be partial.

          * An assignment colours each Lit by its value, and marks each Clause as true
            (``✓``), false (``✗``) or undecided (``?``).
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
    cell: float = min(CELL, MAX_HEIGHT / max(len(view.clauses), len(view.columns)))
    labelled: bool = cell >= MIN_LABELLED_CELL
    with matplotlib.style.context("default"):
        plot: Plot
        axes: Axes
        plot, axes = _new_plot()
        tiles: dict[Kind | None, list[Patch]] = defaultdict(list)
        for (row, clause), (number, column) in it.product(
            enumerate(view.clauses), enumerate(view.columns)
        ):
            at: Point = ((number + 0.5) * cell, (row + 0.5) * cell)
            tile: tuple[Kind, str] | None = _tile(view, clause, column)
            tiles[tile and tile[0]].append(_square(at, 0.9 * cell))
            if tile is not None and labelled:
                _text(axes, at, tile[1], tile[0].value.ink, 36 * cell, bold=True)
        for kind, shapes in tiles.items():
            if kind is None:
                _shapes(axes, shapes, BLANK)
            else:
                _shapes(axes, shapes, kind.value.fill, kind.value.border, min(1, 4 * cell))

        # Small cells have room for the names of only some Variables.
        for number in range(0, len(view.columns), math.ceil(0.3 / cell) if cell < 0.3 else 1):
            shown: Column = view.columns[number]
            x: float = (number + 0.5) * cell
            _text(axes, (x, -0.16), _column_name(shown), size=FONT + 1)
            _text(axes, (x, -0.38), _value_name(view, shown), MUTED, SMALL_FONT, bold=True)
        if labelled:
            _label_rows(axes, view, cell)
        kinds: set[Kind] = {kind for kind in tiles if kind is not None}
        _header(axes, _title(view), _matrix_keys(kinds), (0, -0.5 if view.values else -0.3))
        return _crop(plot, axes)


def _label_rows(axes: Axes, view: View, cell: float) -> None:
    """Write the value and the formula of each Clause next to its row."""
    x: float = len(view.columns) * cell + 0.15
    formulas: bool = max(map(len, view.clauses)) <= MAX_FORMULA_LITS
    for row, clause in enumerate(view.clauses):
        y: float = (row + 0.5) * cell
        left: float = x
        if view.values is not None:
            symbol: str
            color: str
            symbol, color = STATUS[_clause_value(clause, view.values)]
            _text(axes, (x + 0.07, y), symbol, color, FONT + 1, bold=True)
            left += 0.27
        if formulas:
            faded: bool = view.core is not None and clause not in view.core
            _text(axes, (left, y), _formula(clause), MUTED if faded else INK, FONT + 1, "left")


def _matrix_keys(kinds: Collection[Kind]) -> list[Key]:
    """Explain the kinds of tile that are in a matrix."""
    signs: dict[Kind, str] = {Kind.POSITIVE: "+", Kind.NEGATED: "−", Kind.BOTH: "±"}
    return [_tile_key(kind, signs.get(kind, "")) for kind in Kind if kind in kinds]


def plot_incidence(cnf_instance: Cnf, result: Model | bool | None = None) -> Plot:
    """Draw a Cnf as a graph, with Variables on the left and Clauses on the right.

    A line joins each Variable to each Clause that it is in. The line is solid, or dashed if
    the Variable is negated there. Clauses are placed close to their Variables, so that fewer
    lines cross. `plot_matrix` is easier to read when there are many lines.

    Args:
       cnf_instance: the Cnf to draw. Nothing is simplified first.
       result: what a solver returned, or an assignment, as in `plot_matrix`.

    Return:
       The plot.

    Raises:
       ValueError: as in `plot_matrix`.
       TypeError: as in `plot_matrix`.
    """
    view: View = _view(cnf_instance, result)
    place: dict[Column, int] = {column: i for i, column in enumerate(view.columns)}

    def mean_place(clause: Clause) -> float:
        return sum(place[_column(literal)] for literal in clause) / len(clause)

    clauses: list[Clause] = sorted(view.clauses, key=mean_place)
    pitch: float = min(0.45, MAX_HEIGHT / max(len(clauses), len(view.columns)))
    height: float = pitch * max(len(clauses), len(view.columns))
    right: float = min(5, max(2.4, 0.6 * height))
    left_ys: list[float] = _spread(len(view.columns), height)
    right_ys: list[float] = _spread(len(clauses), height)
    radius: float = min(0.17, 0.4 * pitch)
    left: float = -0.36 if view.values and pitch >= MIN_LABELLED_CELL else -radius
    thinner: float = min(1, max(0.4, pitch / 0.3))  # So that many lines don't become a blot.

    with matplotlib.style.context("default"):
        plot: Plot
        axes: Axes
        plot, axes = _new_plot()
        lines: dict[tuple[Kind, bool], list[tuple[Point, Point]]] = defaultdict(list)
        for clause, y in zip(clauses, right_ys, strict=True):
            for literal in clause:
                column: Column = _column(literal)
                dashed: bool = literal != column
                # Move the lines of a Variable and its negation apart.
                both: bool = isinstance(literal, int) and -literal in clause
                shift: float = (radius / 3 if dashed else -radius / 3) if both else 0
                start: Point = (0, left_ys[place[column]] + shift)
                lines[_kind(view, clause, literal), dashed].append((start, (right, y + shift)))
        for (kind, dashed), group in lines.items():
            _lines(axes, group, kind.value.line, thinner * kind.value.width, dashed)

        in_core: set[Column] = {_column(x) for clause in view.core or () for x in clause}
        for column, y in zip(view.columns, left_ys, strict=True):
            faded: bool = view.core is not None and column not in in_core
            _shapes(axes, [Circle((0, y), radius)], BLANK, GRID if faded else EDGE)
            if pitch >= MIN_LABELLED_CELL:
                _text(axes, (0, y), _column_name(column), MUTED if faded else INK)
                _text(axes, (-0.3, y), _value_name(view, column), MUTED, bold=True)
        for clause, y in zip(clauses, right_ys, strict=True):
            _draw_clause(axes, view, clause, (right, y), pitch)
        _header(axes, _title(view), _incidence_keys(lines), (left, -0.05))
        return _crop(plot, axes)


def _column(literal: Lit) -> Column:
    """Return the Variable or the constant that a Lit is about."""
    return abs(literal) if isinstance(literal, int) else literal


def _spread(count: int, height: float) -> list[float]:
    """Place a column of nodes evenly around the middle of ``height``."""
    pitch: float = min(height / count, 0.9)
    return [height / 2 + (i - (count - 1) / 2) * pitch for i in range(count)]


def _draw_clause(axes: Axes, view: View, clause: Clause, at: Point, pitch: float) -> None:
    """Draw the node of a Clause, with its formula if there is room."""
    faded: bool = view.core is not None and clause not in view.core
    symbol: str = ""
    color: str = GRID if faded else MUTED
    if view.values is not None:
        symbol, color = STATUS[_clause_value(clause, view.values)]
    size: float = min(0.24 if symbol else 0.16, 0.6 * pitch)
    _shapes(axes, [_square(at, size)], color)
    if pitch >= MIN_LABELLED_CELL:
        _text(axes, at, symbol, ON, SMALL_FONT, bold=True)
        if len(clause) <= MAX_FORMULA_LITS:
            ink: str = MUTED if faded else INK
            _text(axes, (at[0] + 0.22, at[1]), _formula(clause), ink, FONT + 1, "left")


def _incidence_keys(lines: Iterable[tuple[Kind, bool]]) -> list[Key]:
    """Explain the kinds of line that are in an incidence graph."""
    kinds: set[Kind] = {kind for kind, _ in lines}
    keys: list[Key] = [
        _line_key(kind, dashed=kind is Kind.NEGATED) for kind in Kind if kind in kinds
    ]
    if Kind.NEGATED not in kinds and any(dashed for _, dashed in lines):
        keys.append(_line_key(Kind.OPEN, dashed=True, label="negated"))
    return keys


def plot_interaction(cnf_instance: Cnf) -> Plot:
    """Draw a graph of the Variables of a Cnf, joined when they share a Clause.

    It shows how a Cnf is built. Variables that are joined are close together, and parts of
    the Cnf that share no Variables are drawn apart. The signs of the Lits play no role, and
    neither do ``TRUE`` and ``FALSE``.

    Args:
       cnf_instance: the Cnf to draw. Nothing is simplified first.

    Return:
       The plot.

    Raises:
       ValueError: if the Cnf has no Variables, or if it has more than 300 Clauses or
          Variables.
    """
    view: View = _view(cnf_instance, None)
    variables: list[int] = [column for column in view.columns if isinstance(column, int)]
    if not variables:
        raise ValueError("The Cnf has no variables to draw.")
    graph: nx.Graph = nx.Graph()
    graph.add_nodes_from(variables)
    for clause in view.clauses:
        names: set[int] = {abs(literal) for literal in clause if isinstance(literal, int)}
        graph.add_edges_from(it.combinations(sorted(names), 2))

    places: dict[int, Point] = _layout(graph)
    radius: float = min(0.19, 0.3 * _closest(list(places.values())))
    with matplotlib.style.context("default"):
        plot: Plot
        axes: Axes
        plot, axes = _new_plot()
        ends: list[tuple[Point, Point]] = [(places[a], places[b]) for a, b in graph.edges]
        if ends:
            width: float = 1.4 if radius > 0.1 else 0.6
            _lines(axes, ends, EDGE, width, dashed=False)
        circles: list[Patch] = [Circle(places[var], radius) for var in variables]
        _shapes(axes, circles, BLUE, SURFACE)
        for var in variables if radius >= MIN_NAMED_RADIUS else ():
            _text(axes, places[var], _column_name(var), ON, 60 * radius)
        return _crop(plot, axes)


def _layout(graph: nx.Graph) -> dict[int, Point]:
    """Place the nodes of a graph, with its connected components side by side in rows.

    In each component, the distance between two nodes is close to the number of steps between
    them along the edges (the Kamada-Kawai layout). The result depends only on the graph.
    """
    groups: list[dict[int, Point]] = [
        _place_component(graph.subgraph(sorted(nodes)))
        for nodes in sorted(nx.connected_components(graph), key=lambda c: (-len(c), min(c)))
    ]
    sizes: list[Point] = [
        (max(x for x, _ in group.values()), max(y for _, y in group.values()))
        for group in groups
    ]
    gap: float = 0.7
    area: float = sum((width + gap) * (height + gap) for width, height in sizes)
    row_width: float = max(sizes[0][0] + gap, 1.5 * math.sqrt(area))
    places: dict[int, Point] = {}
    left: float = 0
    top: float = 0
    row_height: float = 0
    for group, (width, height) in zip(groups, sizes, strict=True):
        if left and left + width + gap > row_width:
            left, top, row_height = 0, top + row_height + gap, 0
        places |= {node: (left + x, top + y) for node, (x, y) in group.items()}
        left += width + gap
        row_height = max(row_height, height)
    return places


def _place_component(graph: nx.Graph) -> dict[int, Point]:
    """Place the nodes of a connected graph, from the point (0, 0) to the right and down."""
    # Without weights, networkx takes every edge to have length 1.
    found: dict[int, Point] = {
        node: (float(x), float(y)) for node, (x, y) in nx.kamada_kawai_layout(graph).items()
    }
    left: float = min(x for x, _ in found.values())
    top: float = min(y for _, y in found.values())
    extent: float = max(max(x - left, y - top) for x, y in found.values())
    # Keep nodes 0.7 inches apart, unless that makes the plot too large.
    scale: float = min(0.7 / _closest(list(found.values())), 8 / extent) if extent else 1
    return {node: ((x - left) * scale, (y - top) * scale) for node, (x, y) in found.items()}


def _closest(points: Sequence[Point]) -> float:
    """Return the distance between the two closest points, or infinity if there is one."""
    return min(it.starmap(math.dist, it.combinations(points, 2)), default=math.inf)
