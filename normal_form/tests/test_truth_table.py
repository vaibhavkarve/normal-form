"""Tests for truth_table.py."""

import itertools as it
from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from normal_form import minimization, oracle
from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Assignment,
    Bool,
    Cnf,
    Variable,
    cnf,
    tauto_reduce,
)
from normal_form.minimization import minimal_cnf
from normal_form.sat import cnf_variables, generate_assignments
from normal_form.tests.conftest import cnfs, lits_up_to
from normal_form.truth_table import (
    MAX_PRINTED_ROWS,
    TruthTable,
    cnf_from_truth_table,
    truth_table,
    truth_table_from_rule,
    truth_table_from_values,
)

EXACTLY_ONE: Cnf = cnf([[1, 2], [-1, -2]])
small_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(5), max_clause_size=4, max_clauses=8)
variable_sets: st.SearchStrategy[list[int]] = st.lists(
    st.integers(1, 100), max_size=5, unique=True
).map(sorted)


@st.composite
def tables(draw: st.DrawFn) -> TruthTable:
    """Truth tables of up to 5 Variables, with any values."""
    variables: list[int] = draw(variable_sets)
    size: int = 1 << len(variables)
    return truth_table_from_values(
        draw(st.lists(st.booleans(), min_size=size, max_size=size)), variables
    )


# From Cnfs
# =========
@given(small_cnfs, st.none() | st.frozensets(st.integers(1, 6)))
def test_values_are_those_of_the_cnf(target: Cnf, extra: frozenset[int] | None) -> None:
    table: TruthTable
    if extra is None:
        table = truth_table(target)
        assert table.variables == tuple(sorted(cnf_variables(target)))
    else:
        table = truth_table(target, cnf_variables(target) | extra)
        assert table.variables == tuple(sorted(cnf_variables(target) | extra))
    for assignment, value in table.rows():
        assert oracle.is_model(target, assignment) == (value is Bool.TRUE)


@given(small_cnfs)
def test_rows_are_in_the_order_of_generate_assignments(target: Cnf) -> None:
    reduced: Cnf = tauto_reduce(target)
    listed: list[Assignment] = [assignment for assignment, _ in truth_table(reduced).rows()]
    assert listed == list(generate_assignments(target))


@given(small_cnfs, small_cnfs)
def test_equal_tables_mean_equivalent_cnfs(cnf1: Cnf, cnf2: Cnf) -> None:
    variables: frozenset[Variable] = cnf_variables(cnf1) | cnf_variables(cnf2)
    same: bool = truth_table(cnf1, variables) == truth_table(cnf2, variables)
    assert same == oracle.equivalent(cnf1, cnf2)


def test_variables_of_the_table() -> None:
    assert truth_table(EXACTLY_ONE, [3, 2, 1, 3]).variables == (1, 2, 3)
    with pytest.raises(ValueError, match=r"leaves out Variables of the Cnf: \[2\]"):
        truth_table(EXACTLY_ONE, [1, 3])
    with pytest.raises(ValueError, match="positive"):
        truth_table(EXACTLY_ONE, [0, 1, 2])


@pytest.mark.parametrize(("target", "value"), [(TRUE_CNF, Bool.TRUE), (FALSE_CNF, Bool.FALSE)])
def test_constants_have_one_row(target: Cnf, value: Bool) -> None:
    table: TruthTable = truth_table(target)
    assert table == TruthTable((), (value,))
    assert list(table.rows()) == [({}, value)]
    assert str(table) == f"value\n{value.name.lower()}"


# From Rules and Values
# =====================
@given(tables())
def test_rule_and_values_agree(table: TruthTable) -> None:
    by_row: dict[tuple[bool, ...], Bool] = {
        tuple(cell is Bool.TRUE for cell in assignment.values()): value
        for assignment, value in table.rows()
    }
    from_rule: TruthTable = truth_table_from_rule(
        lambda values: by_row[tuple(values[var] for var in table.variables)],
        reversed(table.variables),
    )
    assert from_rule == truth_table_from_values(table.values, table.variables) == table


def test_rule_gets_python_bools() -> None:
    table: TruthTable = truth_table_from_rule(lambda v: v[1] and not v[2], [1, 2])
    assert table == truth_table_from_values([False, True, False, False], [1, 2])


def test_bad_values() -> None:
    with pytest.raises(TypeError, match="Bools or bools"):
        truth_table_from_rule(lambda v: sum(v.values()), [1, 2])
    with pytest.raises(TypeError, match="must be Bools"):
        TruthTable((), (True,))


@given(variable_sets, st.integers(0, 40))
def test_a_table_has_every_row(variables: list[int], size: int) -> None:
    values: list[bool] = [True] * size
    if size == 1 << len(variables):
        assert len(truth_table_from_values(values, variables).values) == size
    else:
        with pytest.raises(ValueError, match=f"values, not {size}"):
            truth_table_from_values(values, variables)


@pytest.mark.parametrize(
    ("variables", "message"),
    [([2, 1], "increasing"), ([1, 1], "distinct"), ([-1, 2], "positive")],
)
def test_bad_variables(variables: list[int], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        truth_table_from_values([True] * 4, variables)


# To Cnfs
# =======
@given(tables())
def test_table_to_cnf_and_back(table: TruthTable) -> None:
    n_false: int = table.values.count(Bool.FALSE)
    direct: Cnf = cnf_from_truth_table(table)
    smallest: Cnf = cnf_from_truth_table(table, smallest=True)
    for built in (direct, smallest):
        assert truth_table(built, table.variables) == table
        assert (built == TRUE_CNF) == (n_false == 0)
        assert (built == FALSE_CNF) == (n_false == len(table.values))
    if direct not in (TRUE_CNF, FALSE_CNF):
        assert len(direct) == n_false
        assert {len(clause) for clause in direct} == {len(table.variables)}
    minimal: Cnf = minimal_cnf(direct)
    assert len(smallest) == len(minimal)
    assert sum(map(len, smallest)) == sum(map(len, minimal))


def test_smallest_is_keyword_only() -> None:
    with pytest.raises(TypeError, match="positional"):
        cnf_from_truth_table(truth_table(EXACTLY_ONE), True)  # ty: ignore[too-many-positional-arguments]


# Printing and Limits
# ===================
@settings(max_examples=max(10, settings().max_examples // 10))
@given(tables())
def test_printed_table(table: TruthTable) -> None:
    header: str
    lines: list[str]
    header, *lines = str(table).splitlines()
    assert header.split() == [*map(str, table.variables), "value"]
    assert [line.split() for line in lines] == [
        [cell.name.lower() for cell in (*assignment.values(), value)]
        for assignment, value in table.rows()
    ]


def test_printing_a_long_table_stops_early() -> None:
    lines: list[str] = str(truth_table(cnf([range(1, 8)]))).splitlines()
    assert len(lines) == MAX_PRINTED_ROWS + 2
    assert lines[-1] == "... and 64 more rows"


def test_limits() -> None:
    too_many: range = range(1, oracle.MAX_VARIABLES + 2)
    with pytest.raises(oracle.TooManyVariablesError):
        truth_table(EXACTLY_ONE, too_many)
    with pytest.raises(oracle.TooManyVariablesError):
        truth_table_from_rule(lambda _: True, too_many)
    with pytest.raises(oracle.TooManyVariablesError):
        truth_table_from_values([], too_many)
    limit: int = minimization.MAX_VARIABLES
    at_limit: TruthTable = truth_table(cnf([[1]]), range(1, limit + 1))
    assert cnf_from_truth_table(at_limit, smallest=True) == cnf([[1]])
    above: TruthTable = truth_table(cnf([[1]]), range(1, limit + 2))
    with pytest.raises(oracle.TooManyVariablesError, match="limited to 14 Variables, not 15"):
        cnf_from_truth_table(above, smallest=True)


def test_largest_table() -> None:
    clause: range = range(1, oracle.MAX_VARIABLES + 1)
    table: TruthTable = truth_table(cnf([clause]))
    assert table.values[-1] is Bool.FALSE
    assert table.values.count(Bool.TRUE) == len(table.values) - 1
    assert cnf_from_truth_table(table) == cnf([clause])
    assert next(it.islice(table.rows(), 1, None))[0][Variable(clause[-1])] is Bool.FALSE


def test_table_refuses_repeated_variables() -> None:
    values: tuple[Bool, ...] = (Bool.TRUE,) * 8
    with pytest.raises(ValueError, match="distinct"):
        TruthTable((Variable(1), Variable(1), Variable(2)), values)


def test_tables_cannot_be_changed() -> None:
    table: TruthTable = truth_table(EXACTLY_ONE)
    with pytest.raises(FrozenInstanceError):
        setattr(table, "values", ())  # noqa: B010
    assert table in {table}


def test_printing_a_table_that_just_fits_hides_no_rows() -> None:
    lines: list[str] = str(truth_table(cnf([range(1, 7)]))).splitlines()
    assert len(lines) == MAX_PRINTED_ROWS + 1
    assert "more rows" not in lines[-1]
