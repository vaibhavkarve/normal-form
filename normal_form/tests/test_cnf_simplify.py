"""Tests for cnf_simplify.py."""

import itertools as it
from random import Random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Bool,
    Clause,
    Cnf,
    Lit,
    Variable,
    assign,
    clause,
    cnf,
    lit,
    tauto_reduce,
    variable,
)
from normal_form.cnf_simplify import (
    absolute_literals_of_clause,
    differing_lits,
    equivalent_smaller_clause,
    group_clauses_by_variables,
    reduce_cnf,
    reduce_distance_one_clauses,
    subclause_reduction,
)
from normal_form.sat import cnf_pysat_satcheck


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


# Many clauses over few Variables, so that most examples have clauses to merge, often in
# chains where a merged clause merges again.
dense_int_cnfs: st.SearchStrategy[Cnf] = (
    st.frozensets(
        st.frozensets(
            st.integers(min_value=-4, max_value=4).filter(lambda x: x), min_size=1, max_size=4
        ),
        min_size=1,
        max_size=16,
    )
    .map(lambda clauses: tauto_reduce(cnf(clauses)))
    .filter(lambda x: x not in (TRUE_CNF, FALSE_CNF))
)


def is_logically_equivalent(cnf1: Cnf, cnf2: Cnf) -> bool:
    """Check that two Cnfs over Variables 1 to 5 agree on every assignment."""
    variables: list[Variable] = [variable(v) for v in range(1, 6)]
    return all(
        assign(cnf1, dict(zip(variables, values, strict=True)))
        == assign(cnf2, dict(zip(variables, values, strict=True)))
        for values in it.product([Bool.TRUE, Bool.FALSE], repeat=len(variables))
    )


def has_distance_one_pair(cnf_instance: Cnf) -> bool:
    """Check whether two clauses differ only in the sign of one variable."""
    return any(
        len(differing_lits(clause1, clause2)) == 2
        and absolute_literals_of_clause(clause1) == absolute_literals_of_clause(clause2)
        for clause1, clause2 in it.combinations(cnf_instance, 2)
    )


@given(st.one_of(int_cnfs, dense_int_cnfs))
def test_reduce_distance_one_clauses_is_equivalent(cnf_instance: Cnf) -> None:
    reduced: Cnf = reduce_distance_one_clauses(cnf_instance)
    assert is_logically_equivalent(reduced, cnf_instance)
    assert len(reduced) <= len(cnf_instance)


@given(st.one_of(int_cnfs, dense_int_cnfs))
def test_reduce_distance_one_clauses_leaves_no_pair(cnf_instance: Cnf) -> None:
    reduced: Cnf = reduce_distance_one_clauses(cnf_instance)
    if reduced != FALSE_CNF:
        assert not has_distance_one_pair(reduced)
        assert reduce_distance_one_clauses(reduced) == reduced


def test_reduce_distance_one_clauses_merged_clause_joins_existing_one() -> None:
    # (1 ∨ 2) ∧ (1 ∨ ¬2) merges into (1), which is already present.
    assert reduce_distance_one_clauses(cnf([[1, 2], [1, -2], [1]])) == cnf([[1]])


def merge_chain(n: int) -> Cnf:
    """(1 ∨ … ∨ n) and (1 ∨ … ∨ k-1 ∨ ¬k) for each k from 1 to n."""
    return cnf([range(1, n + 1), *([*range(1, k), -k] for k in range(1, n + 1))])


def test_reduce_distance_one_clauses_long_merge_chain() -> None:
    # (1 ∨ … ∨ n) merges with (1 ∨ … ∨ n-1 ∨ ¬n) into (1 ∨ … ∨ n-1), which merges with
    # (1 ∨ … ∨ n-2 ∨ ¬(n-1)), and so on down to (1) ∧ (¬1), i.e. FALSE. The old version
    # made one recursive call per merge, past Python's default limit of 1,000.
    assert reduce_distance_one_clauses(merge_chain(1100)) == FALSE_CNF
    # Without (¬1), the merges stop at (1).
    assert reduce_distance_one_clauses(cnf(merge_chain(20) - {clause([-1])})) == cnf([[1]])


def test_reduce_distance_one_clauses_merge_order() -> None:
    # Longest clauses go first, ties in order of their sorted Lits: (1 ∨ 2 ∨ ¬3) comes
    # before (1 ∨ ¬2 ∨ 3), so it merges with (1 ∨ 2 ∨ 3) and leaves (1 ∨ ¬2 ∨ 3) alone.
    x: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2, 3]])
    assert reduce_distance_one_clauses(x) == cnf([[1, 2], [1, -2, 3]])
    # (1 ∨ 2 ∨ 3) has partners on Variables 1 and 2; it merges on the higher one, 2.
    y: Cnf = cnf([[1, 2, 3], [-1, 2, 3], [1, -2, 3]])
    assert reduce_distance_one_clauses(y) == cnf([[-1, 2, 3], [1, 3]])


@pytest.mark.parametrize("num_vars", [1, 2, 5, 10])
def test_reduce_distance_one_clauses_every_clause_collapses(num_vars: int) -> None:
    # All 2ⁿ clauses over n Variables are unsatisfiable. Eliminating the highest Variable
    # first halves them each round, down to (1) ∧ (¬1), i.e. FALSE.
    every_clause: Cnf = cnf(
        [sign * v for sign, v in zip(signs, range(1, num_vars + 1), strict=True)]
        for signs in it.product([1, -1], repeat=num_vars)
    )
    assert reduce_distance_one_clauses(every_clause) == FALSE_CNF


@given(dense_int_cnfs, st.randoms(use_true_random=False))
def test_reduce_distance_one_clauses_ignores_iteration_order(
    cnf_instance: Cnf, random: Random
) -> None:
    clauses: list[Clause] = sorted(cnf_instance, key=sorted)
    random.shuffle(clauses)
    assert reduce_distance_one_clauses(cnf(clauses)) == reduce_distance_one_clauses(
        cnf_instance
    )


def test_group_clauses_by_variables() -> None:
    instance: Cnf = cnf([[1, 2], [-1, 2], [1, 3]])
    groups: dict[frozenset[Lit], set[Clause]] = group_clauses_by_variables(instance)
    assert groups == {
        frozenset({lit(1), lit(2)}): {clause([1, 2]), clause([-1, 2])},
        frozenset({lit(1), lit(3)}): {clause([1, 3])},
    }


def test_subclause_reduction() -> None:
    x: Cnf = cnf([[1, 2, 3], [1, 2, 3, -4], [1, 3], [1, 2]])
    assert subclause_reduction(x) == cnf([[1, 2], [1, 3]])


@given(st.from_type(Cnf))
def test_subclause_reduction_results_in_equisatisfiable_clauses(cnf_instance: Cnf) -> None:
    assert bool(cnf_pysat_satcheck(cnf_instance)) == bool(
        cnf_pysat_satcheck(subclause_reduction(cnf_instance))
    )
