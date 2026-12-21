"""Tests for cnf_simplify.py."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Bool,
    Clause,
    Cnf,
    clause,
    cnf,
    lit,
    tauto_reduce,
)
from normal_form.cnf_simplify import (
    absolute_literals_of_clause,
    differing_lits,
    equivalent_smaller_clause,
    reduce_cnf,
    reduce_distance_one_clauses,
    subclause_reduction,
)
from normal_form.sat import cnf_bruteforce_satcheck, cnf_pysat_satcheck


def test_absolute_literals_of_clause() -> None:
    assert absolute_literals_of_clause(clause([1, -2, 3])) == {lit(1), lit(2), lit(3)}
    assert absolute_literals_of_clause(clause([1, -1])) == {lit(1)}
    with pytest.raises(ValueError, match="not defined for Bool"):
        absolute_literals_of_clause(clause([1, Bool.TRUE]))


def test_differing_lits() -> None:
    c1: Clause = clause([1, 2, -3])
    c2: Clause = clause([-1, -2, -3])
    assert not differing_lits(c1, c1)
    assert not differing_lits(c2, c2)
    assert differing_lits(c1, c2) == {lit(1), lit(2), lit(-1), lit(-2)}
    assert differing_lits(c1, c2) == differing_lits(c2, c1)


def test_equivalent_smaller_clause() -> None:
    c1: Clause = clause([1, 2, -3])
    c2: Clause = clause([1, 2, 3])
    assert equivalent_smaller_clause(c1, c2) == clause([1, 2])


@given(st.sets(st.integers(1, 20), min_size=1, max_size=5), st.integers(21, 30), st.booleans())
def test_equivalent_smaller_clause_drops_the_differing_variable(
    variables: set[int], variable: int, negate_rest: bool
) -> None:
    rest: list[int] = [-v if negate_rest else v for v in variables]
    smaller: Clause = equivalent_smaller_clause(
        clause([*rest, variable]), clause([*rest, -variable])
    )
    assert smaller == clause(rest)


@pytest.mark.parametrize(
    ("clause1", "clause2"),
    [
        ([1, 2], [1, 2]),  # Identical clauses.
        ([1, 2], [1, 3]),  # Differ in two variables, not in a sign.
        ([1, 2, 3], [1]),  # One clause contains the other.
        ([1, 2], [-1, -2]),  # Differ in the signs of two variables.
    ],
)
def test_equivalent_smaller_clause_raises(clause1: list[int], clause2: list[int]) -> None:
    with pytest.raises(ValueError, match="sign of one variable"):
        equivalent_smaller_clause(clause(clause1), clause(clause2))


def test_reduce_cnf() -> None:
    x: Cnf = cnf([[1, 2, -3], [1, 2, 3], [-1, -2, 3], [4, 5]])
    x_red: Cnf = cnf([[1, 2], [-1, -2, 3], [4, 5]])
    assert reduce_cnf(x) == x_red


def test_reduce_distance_one_clauses() -> None:
    # (1 ∨ 2 ∨ ¬3) ∧ (1 ∨ 2 ∨ 3) merge into (1 ∨ 2); the rest is untouched.
    x: Cnf = cnf([[1, 2, -3], [1, 2, 3], [-1, -2, 3], [4, 5]])
    assert reduce_distance_one_clauses(x) == cnf([[1, 2], [-1, -2, 3], [4, 5]])
    # Merging repeats until no pair is left: four clauses collapse to (1).
    y: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2, 3], [1, -2, -3]])
    assert reduce_distance_one_clauses(y) == cnf([[1]])
    # Clauses over different variables, or two signs apart, are left alone.
    z: Cnf = cnf([[1, 2], [1, 3], [-1, -2]])
    assert reduce_distance_one_clauses(z) == z
    # (1) ∧ (¬1) merges into the empty clause, i.e. FALSE.
    assert reduce_distance_one_clauses(cnf([[1], [-1], [2]])) == FALSE_CNF
    with pytest.raises(ValueError, match="not defined for Bool"):
        reduce_distance_one_clauses(cnf([[1, Bool.FALSE], [2]]))


# Tautologically reduced Cnfs over a few Variables with no Bool literals, which is what
# reduce_distance_one_clauses needs.
int_cnfs: st.SearchStrategy[Cnf] = (
    st.frozensets(
        st.frozensets(
            st.integers(min_value=-5, max_value=5).filter(lambda x: x), min_size=1, max_size=4
        ),
        min_size=1,
        max_size=5,
    )
    .map(lambda clauses: tauto_reduce(cnf(clauses)))
    .filter(lambda x: x not in (TRUE_CNF, FALSE_CNF))
)


@given(int_cnfs)
def test_reduce_distance_one_clauses_is_equivalent(cnf_instance: Cnf) -> None:
    reduced: Cnf = reduce_distance_one_clauses(cnf_instance)
    assert bool(cnf_bruteforce_satcheck(reduced)) == bool(
        cnf_bruteforce_satcheck(cnf_instance)
    )
    assert len(reduced) <= len(cnf_instance)


def test_subclause_reduction() -> None:
    x: Cnf = cnf([[1, 2, 3], [1, 2, 3, -4], [1, 3], [1, 2]])
    assert subclause_reduction(x) == cnf([[1, 2], [1, 3]])


@given(st.from_type(Cnf))
def test_subclause_reduction_results_in_equisatisfiable_clauses(cnf_instance: Cnf) -> None:
    assert bool(cnf_pysat_satcheck(cnf_instance)) == bool(
        cnf_pysat_satcheck(subclause_reduction(cnf_instance))
    )
