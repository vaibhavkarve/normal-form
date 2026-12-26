import importlib
import sys
from collections.abc import Collection

import pytest
from hypothesis import find, given, settings
from hypothesis import strategies as st
from hypothesis.errors import InvalidArgument

from normal_form import oracle
from normal_form import strategies as nfst
from normal_form.cnf import Bool, Cnf, cnf, int_repr
from normal_form.sat import cnf_pysat_satcheck, cnf_variables

few: settings = settings(max_examples=max(10, settings().max_examples // 4))


def check_shape(
    formula: nfst.Formula, max_vars: int, max_clauses: int, max_clause_size: int
) -> None:
    """The fields agree with each other and with the size limits."""
    assert formula.clauses == int_repr(formula.cnf)
    assert cnf(formula.clauses) == formula.cnf
    assert 1 <= formula.num_vars <= max_vars
    assert all(1 <= var <= formula.num_vars for var in cnf_variables(formula.cnf))
    assert 1 <= len(formula.clauses) <= max_clauses
    assert all(1 <= len(row) <= max_clause_size for row in formula.clauses)
    assert all(-literal not in row for row in formula.clauses for literal in row)


@given(nfst.cnfs(max_vars=7, max_clauses=12, max_clause_size=4))
def test_cnfs_respect_limits(formula: nfst.Formula) -> None:
    check_shape(formula, max_vars=7, max_clauses=12, max_clause_size=4)
    assert formula.satisfiable is None
    assert formula.model is None


@given(nfst.cnfs(min_vars=4, max_vars=4, min_clauses=3, min_clause_size=3))
def test_cnfs_respect_lower_bounds(formula: nfst.Formula) -> None:
    assert formula.num_vars == 4
    assert len(formula.clauses) >= 3
    assert all(len(row) == 3 for row in formula.clauses)


@given(nfst.satisfiable_cnfs(max_vars=12, max_clauses=40))
def test_satisfiable_cnfs_are_satisfied_by_their_model(formula: nfst.Formula) -> None:
    check_shape(formula, max_vars=12, max_clauses=40, max_clause_size=3)
    assert formula.satisfiable is True
    assert formula.model is not None
    assert [abs(value) for value in formula.model] == list(range(1, formula.num_vars + 1))
    assert oracle.is_model(formula.cnf, formula.model)
    assert cnf_pysat_satcheck(formula.cnf)


@given(nfst.unsatisfiable_cnfs(max_vars=12))
def test_unsatisfiable_cnfs_are_unsatisfiable(formula: nfst.Formula) -> None:
    check_shape(formula, max_vars=12, max_clauses=10_000, max_clause_size=12)
    assert formula.satisfiable is False
    assert formula.num_vars == 12
    assert not oracle.is_satisfiable(formula.cnf)
    assert not cnf_pysat_satcheck(formula.cnf)


@few
@given(st.data(), st.sampled_from(nfst.UNSAT_FAMILIES))
def test_each_family_is_unsatisfiable(data: st.DataObject, family: nfst.UnsatFamily) -> None:
    formula: nfst.Formula = data.draw(
        nfst.unsatisfiable_cnfs(max_vars=12, families=[family], max_extra_clauses=0)
    )
    assert not oracle.is_satisfiable(formula.cnf)


@pytest.mark.parametrize("holes", range(1, nfst.MAX_HOLES + 1))
def test_pigeonhole_sizes(holes: int) -> None:
    clauses: list[list[int]] = nfst.pigeonhole(holes)
    php: Cnf = cnf(clauses)
    assert len(cnf_variables(php)) == holes * (holes + 1)
    assert len(clauses) == (holes + 1) + holes * holes * (holes + 1) // 2
    assert not oracle.is_satisfiable(php)
    # Dropping a pigeon leaves a satisfiable Cnf: the family is minimal.
    assert oracle.is_satisfiable(cnf(clauses[1:]))


@pytest.mark.parametrize("count", range(1, nfst.MAX_FULL_TREE_VARIABLES + 1))
def test_full_tree_sizes(count: int) -> None:
    clauses: list[list[int]] = nfst.full_tree(count)
    assert len(clauses) == 2**count
    assert not oracle.is_satisfiable(cnf(clauses))
    assert oracle.is_satisfiable(cnf(clauses[1:]))


def test_complementary_units() -> None:
    assert not oracle.is_satisfiable(cnf(nfst.complementary_units()))


@given(nfst.unsatisfiable_cnfs(max_vars=1, max_extra_clauses=0))
def test_one_variable_unsatisfiable_cnfs(formula: nfst.Formula) -> None:
    assert formula.cnf == cnf([[1], [-1]])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_vars": 0},
        {"min_vars": 5, "max_vars": 4},
        {"min_clauses": 0},
        {"min_clauses": 3, "max_clauses": 2},
        {"min_clause_size": 0},
        {"min_clause_size": 4, "max_clause_size": 3},
        {"max_vars": 2, "min_clause_size": 3, "max_clause_size": 3},
    ],
)
def test_cnfs_reject_bad_bounds(kwargs: dict[str, int]) -> None:
    with pytest.raises(InvalidArgument):
        nfst.cnfs(**kwargs)
    with pytest.raises(InvalidArgument):
        nfst.satisfiable_cnfs(**kwargs)


@pytest.mark.parametrize(
    ("max_vars", "families", "max_extra_clauses", "max_clause_size"),
    [
        (0, nfst.UNSAT_FAMILIES, 5, 3),
        (8, nfst.UNSAT_FAMILIES, -1, 3),
        (8, nfst.UNSAT_FAMILIES, 5, 0),
        (8, ["no_such_family"], 5, 3),
        (1, ["pigeonhole"], 5, 3),
        (8, [], 5, 3),
    ],
)
def test_unsatisfiable_cnfs_reject_bad_arguments(
    max_vars: int,
    families: Collection[nfst.UnsatFamily],
    max_extra_clauses: int,
    max_clause_size: int,
) -> None:
    with pytest.raises(InvalidArgument):
        nfst.unsatisfiable_cnfs(
            max_vars=max_vars,
            families=families,
            max_extra_clauses=max_extra_clauses,
            max_clause_size=max_clause_size,
        )


def test_import_without_hypothesis_says_how_to_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "hypothesis", None)
    monkeypatch.delitem(sys.modules, "normal_form.strategies")
    with pytest.raises(ImportError, match=r"normal-form\[hypothesis\]"):
        importlib.import_module("normal_form.strategies")


def test_dimacs_clauses() -> None:
    assert nfst.dimacs_clauses(cnf([[2, -1], [3]])) == ((-1, 2), (3,))
    with pytest.raises(ValueError, match="TRUE or FALSE"):
        nfst.dimacs_clauses(cnf([[1, Bool.TRUE]]))


def test_clauses_may_need_every_variable() -> None:
    nfst.cnfs(max_vars=3, min_clause_size=3, max_clause_size=3)


# Each family's largest Cnf fits exactly in this many Variables: a pigeonhole Cnf with h holes
# needs h * (h + 1), and a full tree of n Variables needs n.
@pytest.mark.parametrize(
    ("family", "max_vars", "clauses"),
    [("pigeonhole", 2, 3), ("pigeonhole", 6, 9), ("full_tree", 3, 8)],
)
def test_families_reach_the_largest_size_that_fits(
    family: nfst.UnsatFamily, max_vars: int, clauses: int
) -> None:
    formula: nfst.Formula = find(
        nfst.unsatisfiable_cnfs(max_vars=max_vars, families=[family], max_extra_clauses=0),
        lambda drawn: len(drawn.cnf) == clauses,
    )
    assert cnf_variables(formula.cnf) <= set(range(1, max_vars + 1))


@pytest.mark.parametrize("family", ["pigeonhole", "full_tree"])
@pytest.mark.parametrize("max_vars", [2, 3, 4, 5, 6])
@settings(max_examples=max(10, settings().max_examples // 5))
@given(data=st.data())
def test_families_stay_within_max_vars(
    data: st.DataObject, family: nfst.UnsatFamily, max_vars: int
) -> None:
    formula: nfst.Formula = data.draw(
        nfst.unsatisfiable_cnfs(max_vars=max_vars, families=[family])
    )
    assert cnf_variables(formula.cnf) <= set(range(1, max_vars + 1))


def test_unsatisfiable_cnfs_refuse_an_unknown_family_among_known_ones() -> None:
    families: list[str] = ["pigeonhole", "no_such_family"]
    with pytest.raises(InvalidArgument, match="Unknown families"):
        nfst.unsatisfiable_cnfs(families=families)
