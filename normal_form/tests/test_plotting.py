import importlib
import itertools as it
import struct
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from matplotlib.colors import to_hex
from matplotlib.transforms import Bbox

from normal_form import oracle, plotting
from normal_form.cnf import Bool, Clause, Cnf, clause, cnf
from normal_form.plotting import Plot, plot_interaction, plot_matrix
from normal_form.sat import cnf_bruteforce_satcheck, cnf_variables
from normal_form.tests.conftest import cnfs, lits_up_to
from normal_form.trace import clause_order

EXAMPLE: Cnf = cnf([[1, 2, -3], [-2, 3, -4], [-1, 4], [2, 3]])
UNSAT: Cnf = cnf([[1, 2], [1, -2], [-1, 2], [-1, -2], [1, -3], [3, 4]])
small_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(4), max_clause_size=4, max_clauses=5)
assignments: st.SearchStrategy[dict[int, bool]] = st.dictionaries(
    st.integers(1, 4), st.booleans()
)
# Drawing takes much longer than the rest of an example.
few_examples: settings = settings(max_examples=max(10, settings().max_examples // 5))


def words(plot: Plot) -> list[str]:
    """Every piece of text on a plot, in the order that it was drawn."""
    return [text.get_text() for text in plot.axes[0].texts if text.get_text()]


def fills(plot: Plot) -> set[str]:
    """The fill colours of the shapes and the colours of the lines on a plot."""
    return {
        to_hex(colour)
        for collection in plot.axes[0].collections
        for colour in (*collection.get_facecolor(), *collection.get_edgecolor())
    }


def cycle(length: int) -> Cnf:
    """A Cnf whose Variables form a cycle."""
    return cnf([[var, var % length + 1] for var in range(1, length + 1)])


def is_grey(colour: str) -> bool:
    """Whether the channels of a ``#rrggbb`` colour are close to each other."""
    channels: list[int] = [int(colour[i : i + 2], 16) for i in (1, 3, 5)]
    return max(channels) - min(channels) <= 32


# What the plots say
# ==================
def test_matrix_shows_signs_names_and_formulas() -> None:
    shown: list[str] = words(plot_matrix(EXAMPLE))
    assert shown.count("+") == 6 + 1  # One more in the legend.
    assert shown.count("−") == 4 + 1
    assert {"$a$", "$b$", "$c$", "$d$", r"$\neg a \vee d$"} <= set(shown)
    assert {"variable", "negated variable"} <= set(shown)


def test_each_clause_is_a_wide_band() -> None:
    bands: list[Bbox] = [
        path.get_extents() for path in plot_matrix(EXAMPLE).axes[0].collections[0].get_paths()
    ]
    assert len(bands) == len(EXAMPLE)
    assert all(band.width > 4 * band.height for band in bands)
    assert all(low.ymax < high.ymin for low, high in it.pairwise(bands))


def test_only_values_have_a_colour() -> None:
    assert all(map(is_grey, fills(plot_matrix(EXAMPLE))))
    assert all(map(is_grey, fills(plot_matrix(EXAMPLE, {}))))
    assert all(map(is_grey, fills(plot_matrix(UNSAT, False))))
    colours: set[str] = fills(plot_matrix(EXAMPLE, {1: True, 4: False}))
    assert {colour for colour in colours if not is_grey(colour)} == {
        plotting.TEAL,
        plotting.RED,
    }


def test_matrix_shows_a_variable_next_to_its_negation() -> None:
    always_true: Cnf = cnf([[1, -1, 2]])
    assert "both" in words(plot_matrix(always_true))
    assert "Clauses: 1 true" in words(plot_matrix(always_true, {}))
    assert "Clauses: 1 true" in words(plot_matrix(always_true, True))
    assert plotting.TEAL in fills(plot_matrix(always_true, {1: False}))


def test_constants_have_their_own_columns() -> None:
    constants: Cnf = cnf([[Bool.TRUE, 1], [Bool.FALSE, 30]])
    shown: list[str] = words(plot_matrix(constants))
    assert {r"$\mathrm{T}$", r"$\mathrm{F}$", "$x_{30}$"} <= set(shown)
    assert r"$\mathrm{F} \vee x_{30}$" in shown
    assert "Clauses: 1 true, 1 undecided" in words(plot_matrix(constants, {}))


def test_assignment_marks_each_clause() -> None:
    plot: Plot = plot_matrix(EXAMPLE, {1: Bool.TRUE, 4: Bool.FALSE})
    shown: list[str] = words(plot)
    assert "Clauses: 2 true, 1 false, 1 undecided" in shown
    assert [shown.count(symbol) for symbol in "✓✗?"] == [2, 1, 1]
    assert [shown.count(value) for value in "TF"] == [1, 1]
    assert {"true", "in a false clause", "no value"} <= set(shown)
    assert {plotting.TEAL, plotting.RED} <= fills(plot)
    assert "false" in words(plot_matrix(EXAMPLE, [1, 2, 3, 4]))


def test_false_highlights_a_conflict() -> None:
    shown: list[str] = words(plot_matrix(UNSAT, False))
    assert "Unsatisfiable: the highlighted clauses conflict" in shown
    assert "not in the conflict" in shown
    assert "Unsatisfiable: the highlighted clause is never true" in words(
        plot_matrix(cnf([[Bool.FALSE], [Bool.TRUE], [1]]), False)
    )


def test_wrong_results_are_rejected() -> None:
    with pytest.raises(ValueError, match="the Cnf is satisfiable"):
        plot_matrix(EXAMPLE, False)
    with pytest.raises(ValueError, match="some assignments don't satisfy"):
        plot_matrix(EXAMPLE, True)
    with pytest.raises(ValueError):
        plot_matrix(EXAMPLE, {0: True})


def test_interaction_joins_variables_that_share_a_clause() -> None:
    plot: Plot = plot_interaction(cnf([[1, -2, 3], [3, 4], [5, 6], [7], [Bool.TRUE, 8]]))
    lines: int = sum(len(c.get_paths()) for c in plot.axes[0].collections[:1])
    assert lines == 5
    assert sorted(words(plot)) == [f"${name}$" for name in "abcdefgh"]
    assert words(plot_interaction(cnf([[1]]))) == ["$a$"]
    with pytest.raises(ValueError, match="no variables"):
        plot_interaction(cnf([[Bool.TRUE]]))


# Values and conflicts
# ====================
@given(small_cnfs, assignments)
def test_clause_value_agrees_with_the_oracle(
    cnf_instance: Cnf, assignment: dict[int, bool]
) -> None:
    found: list[bool | None] = [
        plotting._clause_value(clause_instance, assignment) for clause_instance in cnf_instance
    ]
    assert all(found) == oracle.is_model(cnf_instance, assignment)
    if set(assignment) >= cnf_variables(cnf_instance):
        assert None not in found


@given(small_cnfs)
def test_unsat_core_is_minimal(cnf_instance: Cnf) -> None:
    clauses: list[Clause] = list(cnf_instance)
    if oracle.is_satisfiable(cnf_instance):
        with pytest.raises(ValueError, match="satisfiable"):
            plotting._unsat_core(clauses)
        return
    core: frozenset[Clause] = plotting._unsat_core(clauses)
    assert core <= cnf_instance
    assert not oracle.is_satisfiable(Cnf(core))
    assert all(len(core) == 1 or oracle.is_satisfiable(Cnf(core - {c})) for c in core)


def test_unsat_core_drops_clauses_that_the_solver_did_not_need() -> None:
    # MiniSat answers with all six Clauses, but five of them already conflict.
    clauses: list[Clause] = sorted(
        cnf([[-1, -2, -3], [1, -3], [-2, 3], [-1, 2], [-1, 3], [1, 2, 3]]), key=clause_order
    )
    assert len(plotting._unsat_core(clauses)) == 5


# Drawing
# =======
@few_examples
@given(small_cnfs)
def test_every_solver_result_can_be_drawn(cnf_instance: Cnf) -> None:
    result: object = cnf_bruteforce_satcheck(cnf_instance)
    title: str = next(
        word
        for word in words(plot_matrix(cnf_instance, result))
        if word.startswith(("Clauses", "Unsatisfiable"))
    )
    assert title.startswith("Clauses") == (result is not False)
    assert "false" not in title and "undecided" not in title


@few_examples
@given(cnfs(lits_up_to(100), max_clause_size=8, max_clauses=30))
def test_nothing_is_cut_off(cnf_instance: Cnf) -> None:
    plots: list[Plot] = [plot_matrix(cnf_instance)]
    if cnf_variables(cnf_instance):
        plots.append(plot_interaction(cnf_instance))
    for plot in plots:
        assert max(plot.get_size_inches()) < 25
        for text in plot.axes[0].texts:
            if text.get_text():
                assert plot.bbox.contains(*text.get_window_extent().min)
                assert plot.bbox.contains(*text.get_window_extent().max)


def test_large_plots_leave_out_small_text() -> None:
    large: Cnf = cycle(plotting.MAX_SIZE)
    assert "$a$" in words(plot_matrix(large))
    assert "$b$" not in words(plot_matrix(large))
    assert not words(plot_interaction(cycle(120)))
    for draw in (plot_matrix, plot_interaction):
        with pytest.raises(ValueError, match="at most 300 clauses and 300 variables"):
            draw(cycle(plotting.MAX_SIZE + 1))


def test_long_clauses_have_no_formula() -> None:
    long: Clause = clause(range(1, 8))
    assert not any("vee" in word for word in words(plot_matrix(cnf([long]))))


@pytest.mark.parametrize("draw", [plot_matrix, plot_interaction])
def test_plots_ignore_the_users_matplotlib_style(
    draw: Callable[..., Plot], tmp_path: Path
) -> None:
    usual: Plot = draw(EXAMPLE)
    with plotting.matplotlib.rc_context({"font.size": 30, "axes.facecolor": "black"}):
        styled: Plot = draw(EXAMPLE)
    assert tuple(styled.get_size_inches()) == tuple(usual.get_size_inches())
    usual.savefig(tmp_path / "plot.svg")
    assert (tmp_path / "plot.svg").stat().st_size > 0


def test_notebooks_get_a_sharp_png() -> None:
    image: bytes
    size: dict[str, int]
    image, size = plot_matrix(EXAMPLE)._repr_png_()
    width: int
    height: int
    width, height = struct.unpack(">II", image[16:24])
    assert width == pytest.approx(2 * size["width"], abs=2)
    assert height == pytest.approx(2 * size["height"], abs=2)


def test_import_without_matplotlib_says_how_to_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "matplotlib.style", None)
    monkeypatch.delitem(sys.modules, "normal_form.plotting")
    with pytest.raises(ImportError, match=r"normal-form\[plot\]"):
        importlib.import_module("normal_form.plotting")
