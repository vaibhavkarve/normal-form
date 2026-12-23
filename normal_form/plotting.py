"""Pictures of Cnfs, and of what an assignment or a solver's answer does to them.

* `plot_matrix` draws a grid with one row per Clause and one column per Variable. It is the
  clearest picture of most Cnfs, so start with it.
* `plot_interaction` joins two Variables when they share a Clause.

`plot_matrix` takes the result of a solver as an optional second argument. Given an assignment,
it shows which Lits and Clauses the assignment makes true and false. Given ``False``, it
highlights a set of Clauses that can't all be true.

Each function returns a `Plot`, which a notebook shows by itself. Elsewhere, save it with
``plot.savefig("name.svg")``, or as a PNG or PDF.

There are no options for colours or sizes. People with colour blindness can tell the colours
apart, and a sign, a symbol or a label always repeats what a colour says. The plots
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
TEAL: str = "#0a7f5f"
RED: str = "#b3261e"
RED_TINT: str = "#fdecea"
ON: str = "#ffffff"

# Lengths are in inches, and font sizes in points.
CELL: float = 0.36
ROW_PITCH: float = 1.36  # The height of a row of a matrix, as a multiple of its columns.
MIN_LABELLED_CELL: float = 0.2
MIN_NAMED_RADIUS: float = 0.1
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

    A Lit without a value is grey, so the only colours on a matrix are green for true and red
    for false.
    """

    POSITIVE = Look("variable", MUTED, ON, MUTED)
    NEGATED = Look("negated variable", GRID, INK, MUTED)
    BOTH = Look("both", MUTED, ON, MUTED)
    TRUE = Look("true", TEAL, ON, TEAL)
    FALSE = Look("false", RED_TINT, RED, RED)
    BROKEN = Look("in a false clause", RED, ON, RED)
    FADED = Look("not in the conflict", BLANK, MUTED, GRID)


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
    if view.core is not None and clause not in view.core:
        return Kind.FADED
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


def _legend(view: View, kinds: Collection[Kind]) -> list[tuple[list[Kind], str]]:
    """Choose the entries of the legend of a matrix.

    Args:
       view: what the matrix shows.
       kinds: the kinds of tile that are in the matrix.

    Return:
       The sample tiles and the label of each entry. Under an assignment, the grey tiles
       share one entry, which says that they have no value.
    """
    shown: list[Kind] = [kind for kind in Kind if kind in kinds]
    if view.values is None:
        return [([kind], kind.value.label) for kind in shown]
    grey: list[Kind] = [kind for kind in shown if kind in SIGNS]
    valued: list[Kind] = [kind for kind in shown if kind not in SIGNS]
    return [([kind], kind.value.label) for kind in valued] + (
        [(grey, "no value")] if grey else []
    )


def _header(
    axes: Axes, title: str, legend: Iterable[tuple[list[Kind], str]], bottom: float
) -> None:
    """Write a title and a legend, so that they end just above ``bottom``.

    Args:
       axes: where to draw.
       title: the title. It is left out if it is empty.
       legend: the sample tiles and the label of each entry, which go in one row.
       bottom: where the plot starts.
    """
    x: float = 0
    y: float = bottom - 0.2
    pixels: float = axes.figure.dpi
    for kinds, label in legend:
        for kind in kinds:
            look: Look = kind.value
            _shapes(axes, [_square((x + 0.1, y), 0.2)], look.fill, look.border)
            _text(axes, (x + 0.1, y), SIGNS.get(kind, ""), look.ink, SMALL_FONT, bold=True)
            x += 0.23
        words: Text = _text(axes, (x + 0.06, y), label, MUTED, SMALL_FONT, "left")
        x += 0.06 + words.get_window_extent().width / pixels + 0.3
    if title:
        _text(axes, (0, y - 0.34), title, INK, FONT, "left", bold=True)


# Plots
# =====
def plot_matrix(cnf_instance: Cnf, result: Model | bool | None = None) -> Plot:
    """Draw a Cnf as a grid, with a row for each Clause and a column for each Variable.

    Read it from left to right, one Clause at a time. Each Clause is a band that holds its
    Lits and its formula. The formulas are left out if some Clause has more than 6 Lits.

    A cell has a ``+`` if the Variable is in the Clause, a ``−`` if its negation is, and a
    ``±`` if both are. If the Cnf holds ``TRUE`` or ``FALSE``, then they get columns of their
    own, named T and F.

    Args:
       cnf_instance: the Cnf to draw. Nothing is simplified first.
       result: what a solver from `sat` returned, or any assignment in a form that
          `oracle.is_model` takes. It can be partial.

          * An assignment colours each Lit that it gives a value: green for true and red
            for false. The others stay grey. Each Clause is marked as true (``✓``), false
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
        _draw_bands(axes, view, cell, _label_rows(axes, view, cell) if labelled else 0)
        tiles: dict[Kind, list[Patch]] = defaultdict(list)
        blanks: list[Patch] = []
        for (row, clause), (number, column) in it.product(
            enumerate(view.clauses), enumerate(view.columns)
        ):
            at: Point = ((number + 0.5) * cell, _row_middle(row, cell))
            tile: tuple[Kind, str] | None = _tile(view, clause, column)
            if tile is None:
                blanks.append(Circle(at, 0.05 * cell))
                continue
            tiles[tile[0]].append(_square(at, 0.86 * cell))
            if labelled:
                _text(axes, at, tile[1], tile[0].value.ink, 36 * cell, bold=True)
        if labelled and blanks:
            _shapes(axes, blanks, EDGE)
        for kind, shapes in tiles.items():
            _shapes(axes, shapes, kind.value.fill, kind.value.border, min(1, 4 * cell))

        # Small cells have room for the names of only some Variables.
        for number in range(0, len(view.columns), math.ceil(0.3 / cell) if cell < 0.3 else 1):
            shown: Column = view.columns[number]
            x: float = (number + 0.5) * cell
            _text(axes, (x, -0.16), _column_name(shown), size=FONT + 1)
            _text(axes, (x, -0.38), _value_name(view, shown), MUTED, SMALL_FONT, bold=True)
        legend: list[tuple[list[Kind], str]] = _legend(view, tiles)
        _header(axes, _title(view), legend, -0.5 if view.values else -0.3)
        return _crop(plot, axes)


def _row_middle(row: int, cell: float) -> float:
    """Return the height at which a row of the matrix is centred."""
    return (row + 0.5) * ROW_PITCH * cell


def _draw_bands(axes: Axes, view: View, cell: float, labels_end: float) -> None:
    """Draw a band behind each row, so that the matrix is read one Clause at a time.

    Args:
       axes: where to draw.
       view: what the matrix shows. Clauses that aren't in the conflict get no band.
       cell: the width of a column.
       labels_end: where the labels of the rows end, or 0 if there are none.
    """
    left: float = -0.1 * cell
    right: float = max(len(view.columns) * cell, labels_end) - left
    height: float = 1.06 * cell
    bands: list[Patch] = [
        FancyBboxPatch(
            (left, _row_middle(row, cell) - height / 2),
            right - left,
            height,
            boxstyle=f"round,pad=0,rounding_size={0.2 * cell}",
        )
        for row, clause in enumerate(view.clauses)
        if view.core is None or clause in view.core
    ]
    _shapes(axes, bands, BLANK)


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
            faded: bool = view.core is not None and clause not in view.core
            ink: str = MUTED if faded else INK
            words: Text = _text(axes, (left, y), _formula(clause), ink, FONT + 1, "left")
            end = max(end, left + words.get_window_extent().width / axes.figure.dpi + 0.1)
    return end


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
            axes.add_collection(
                LineCollection(ends, colors=EDGE, linewidths=width, clip_on=False),
                autolim=False,
            )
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
