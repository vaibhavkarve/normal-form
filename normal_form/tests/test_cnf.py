import functools as ft
import itertools as it
import os
import subprocess
import sys
from collections.abc import Collection
from random import Random
from typing import cast

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from normal_form.cnf import (
    FALSE_CLAUSE,
    FALSE_CNF,
    TRUE_CLAUSE,
    TRUE_CNF,
    Assignment,
    Bool,
    Clause,
    Cnf,
    Lit,
    Variable,
    absolute_value,
    assign,
    assign_variable_in_clause,
    assign_variable_in_cnf,
    assign_variable_in_lit,
    clause,
    cnf,
    int_repr,
    lit,
    lits,
    neg,
    tauto_reduce,
    tautologically_reduce_clause,
    tautologically_reduce_cnf,
    variable,
)
from normal_form.tests.conftest import lit_strategy


@given(st.sampled_from(Bool))
def test_Bool(instance: Bool) -> None:
    assert instance in Bool
    assert not issubclass(Bool, int)  # Bool is not a subclass of int.
    assert not issubclass(Bool, bool)  # Bool != bool.
    assert not issubclass(Bool, str)  # Bool is not a subclass of str.
    assert instance in (Bool.TRUE, Bool.FALSE)  # Bool comparison with itself.
    assert hasattr(instance, "__hash__")  # Bool is hashable.
    assert instance < 1  # every Bool member is less than every int.
    assert Bool.FALSE < Bool.TRUE
    with pytest.raises(TypeError):
        assert instance < "T"
    assert not instance == 1
    assert instance != "T"


def test_Bool_truthiness() -> None:
    assert bool(Bool.TRUE) is True
    assert bool(Bool.FALSE) is False
    # FALSE is falsy, like zero, but unlike zero it is a valid Lit.
    assert lit(Bool.FALSE) is Bool.FALSE
    assert clause([Bool.FALSE]) == {Bool.FALSE}
    assert cnf([[1, Bool.FALSE]]) == {frozenset([1, Bool.FALSE])}


@given(st.integers())
def test_variable(instance: int) -> None:
    # Check that ValueError is raised on invalid input.
    assert pytest.raises(ValueError, variable, 0)
    assert pytest.raises(ValueError, variable, -1)

    # Assume that input is valid.
    assume(instance > 0)

    # Check for equality comparison between Variable and the underlying int.
    assert variable(instance) == instance
    # Check for idempotence.
    result: Variable = variable(instance)
    assert variable(result) == result


@given(st.from_type(Bool | int))
def test_lit_on_int_and_bool_input(instance: Lit) -> None:
    pytest.raises(ValueError, lit, 0)
    pytest.raises(TypeError, lit, "T")
    assume(instance != 0)
    # A Lit is the int or Bool itself, not a wrapper around it.
    assert lit(instance) is instance
    assert lit(lit(instance)) == lit(instance)  # Check for idempotence.


@given(lit_strategy)
def test_lit_on_lit_input(instance: Lit) -> None:
    assert lit(instance) == instance  # Check that lit does not modify Lit instances.
    assert lit(instance) is instance
    assert lit(lit(instance)) == lit(instance)  # Check for idempotence.


@given(
    st.lists(
        st.from_type(Bool | int),
        min_size=1,
    )
)
def test_clause(instance: list[Lit]) -> None:
    pytest.raises(ValueError, clause, [])
    # Invalid input: zero value in collection.
    assume(0 not in instance)

    assert clause(instance) == frozenset(map(lit, instance))  # Check type and value of output.
    assert clause(clause(instance)) == clause(instance)  # Check for idempotence.


@given(
    st.lists(lit_strategy),
    st.sampled_from([(0, ValueError), ("T", TypeError), (1.5, TypeError)]),
    st.lists(lit_strategy),
)
def test_clause_rejects_non_lits(
    before: list[Lit], bad: tuple[object, type[Exception]], after: list[Lit]
) -> None:
    # The same error as `lit` raises, wherever the bad element is.
    bad_value: object
    error: type[Exception]
    bad_value, error = bad
    with pytest.raises(error):
        clause([*before, bad_value, *after])
    with pytest.raises(error):
        cnf([[1], [*before, bad_value, *after]])


@given(st.from_type(Clause))
def test_clause_on_clause_input(instance: Clause) -> None:
    assert clause(instance) == frozenset(map(lit, instance))  # Check type and value of output.
    assert clause(clause(instance)) == clause(instance)  # Check for idempotence.


@given(
    st.lists(
        st.lists(
            st.from_type(Bool | int),
            min_size=1,
        ),
        min_size=1,
    )
)
def test_cnf_on_collection_input(instance: Collection[Collection[Lit]]) -> None:
    pytest.raises(ValueError, cnf, [])
    # Invalid input: empty collection.
    assume(instance)
    # Invalid input: at least one of the sub-collections is empty.
    assume(all(instance))
    # Invalid input: at least element in at least one sub-collection is zero.
    assume(all(0 not in lit_values for lit_values in instance))

    # Check type and value of output.
    assert cnf(instance) == frozenset(map(clause, instance))
    # Check for idempotence.
    assert cnf(cnf(instance)) == cnf(instance)


@given(st.from_type(Cnf))
def test_cnf_on_cnf_input(instance: Cnf) -> None:
    # Check type and value of output.
    assert cnf(instance) == frozenset(map(clause, instance))
    # Check for idempotence.
    assert cnf(cnf(instance)) == cnf(instance)


def test_cnf_string_on_example() -> None:
    x: Cnf = cnf([[1, -2], [3, Bool.TRUE]])
    assert str(x) == "Cnf({Clause({Bool.TRUE, 3}), Clause({-2, 1})})"
    # Clauses are ordered by their sorted values, not by `<` (which means proper subset).
    assert str(cnf([[3], [1, 2], [-1, 4], [2, -5, 6], [7]])) == (
        "Cnf({Clause({-5, 2, 6}), Clause({-1, 4}), Clause({1, 2}), Clause({3}), Clause({7})})"
    )


@given(lit_strategy)
def test_neg(instance: Lit) -> None:
    # Check for involution.
    assert neg(instance) != instance
    assert neg(neg(instance)) == instance

    # Check result on Bool-valued literals.
    assert neg(lit(Bool.TRUE)) == lit(Bool.FALSE)
    assert neg(lit(Bool.FALSE)) == lit(Bool.TRUE)

    # Check result on int-valued literals.
    if isinstance(instance, int):
        assert neg(instance) == -instance


@given(lit_strategy)
def test_absolute_value(instance: Lit) -> None:
    if isinstance(instance, Bool):
        # Not defined for Bool-valued Lits.
        with pytest.raises(ValueError, match="not defined for Bool"):
            absolute_value(instance)
        return
    # Check return value.
    assert absolute_value(instance) == abs(instance)
    # Check for idempotence.
    assert absolute_value(absolute_value(instance)) == absolute_value(instance)
    # A Lit and its negation have the same absolute value.
    assert absolute_value(neg(instance)) == absolute_value(instance)


@given(st.from_type(Cnf))
def test_lits(instance: Cnf) -> None:
    assert lits(instance) == {
        lit_collection
        for clause_collection in instance
        for lit_collection in clause_collection
    }


@given(st.from_type(Clause))
def test_tautologically_reduce_clause(instance: Clause) -> None:
    # Check for idempotence.
    assert tautologically_reduce_clause(
        tautologically_reduce_clause(instance)
    ) == tautologically_reduce_clause(instance)


@pytest.mark.parametrize(
    "lit_collection,output",
    [
        ({1, Bool.TRUE}, [Bool.TRUE]),
        ({Bool.FALSE}, [Bool.FALSE]),
        ({1, Bool.FALSE}, [1]),
        ({1, -1}, [Bool.TRUE]),
    ],
)
def test_tautologically_reduce_clause_with_examples(
    lit_collection: Collection[Lit], output: Collection[Lit]
) -> None:
    assert tautologically_reduce_clause(clause(lit_collection)) == clause(output)


@given(st.from_type(Cnf))
def test_tautologically_reduce_cnf(instance: Cnf) -> None:
    # Check for idempotence.
    assert tautologically_reduce_cnf(
        tautologically_reduce_cnf(instance)
    ) == tautologically_reduce_cnf(instance)


@given(arg=st.one_of(st.from_type(Clause), st.from_type(Cnf)))
def test_tauto_reduce(arg: Clause | Cnf) -> None:
    # Check that reduction does not error out.
    result: Clause | Cnf = tauto_reduce(arg)
    assert isinstance(result, type(arg))
    # Check idempotence.
    assert tauto_reduce(result) == result
    # Cannot reduce just literals.
    pytest.raises(AssertionError, tauto_reduce, lit(1))
    # Cannot reduce lists of literals that have not been converted into a Clause first.
    pytest.raises(AssertionError, tauto_reduce, [lit(1)])
    # Cannot reduce lists of lists of literals that have not been converted into a Cnf first.
    pytest.raises(AssertionError, tauto_reduce, [[lit(1)]])


@pytest.mark.parametrize(
    "clause_collection,output",
    [
        # Cases where Clause reductions appear within Cnf reductions.
        ([[1, Bool.TRUE], [1, 2]], [[1, 2]]),
        ([[Bool.FALSE], [1, 2]], [[Bool.FALSE]]),
        ([[1, Bool.FALSE], [1, 2]], [[1]]),
        ([[1, -1], [1, 2]], [[1, 2]]),
        # Cases where we might have two simultaneous clause reductions
        ([[1, Bool.TRUE], [Bool.FALSE]], [[Bool.FALSE]]),
        ([[1, Bool.TRUE], [1, Bool.FALSE]], [[1]]),
        ([[1, Bool.TRUE], [1, -1]], [[Bool.TRUE]]),
        ([[Bool.FALSE], [1, Bool.FALSE]], [[Bool.FALSE]]),
        ([[Bool.FALSE], [1, -1]], [[Bool.FALSE]]),
        ([[1, Bool.FALSE], [1, -1]], [[1]]),
        # Cases where we might have a cnf-related tautology
        ([[1], [Bool.FALSE]], [[Bool.FALSE]]),
        ([[Bool.TRUE]], [[Bool.TRUE]]),
        ([[1], [Bool.TRUE]], [[1]]),
        # Cases where one Clause subsumes another
        ([[1], [1, 2]], [[1]]),
        ([[1], [1, 2], [1, 2, 3], [2, 3]], [[1], [2, 3]]),
        ([[1, 2], [2, 3], [1, 2, 3]], [[1, 2], [2, 3]]),
        ([[1, 2], [-1, 2], [3]], [[1, 2], [-1, 2], [3]]),
        ([[1, Bool.FALSE], [1, 2, Bool.FALSE], [Bool.TRUE, 3]], [[1]]),
    ],
)
def test_tautologically_reduce_cnf_with_examples(
    clause_collection: Collection[Collection[Lit]],
    output: Collection[Collection[Lit]],
) -> None:
    assert tautologically_reduce_cnf(cnf(clause_collection)) == cnf(output)


def _recursive_reduce_cnf(cnf_instance: Cnf) -> Cnf:
    """Reference copy of the old recursive `tautologically_reduce_cnf`, kept for comparison."""
    clause_set_reduced: set[Clause] = set(map(tautologically_reduce_clause, cnf_instance))
    if FALSE_CLAUSE in clause_set_reduced:
        return FALSE_CNF
    if clause_set_reduced == set(TRUE_CNF):
        return TRUE_CNF
    if TRUE_CLAUSE in clause_set_reduced:
        return _recursive_reduce_cnf(cnf(clause_set_reduced - TRUE_CNF))
    for clause1, clause2 in it.permutations(clause_set_reduced, 2):
        if clause1 < clause2:
            return _recursive_reduce_cnf(cnf(clause_set_reduced - {clause2}))
    return cnf(clause_set_reduced)


@given(st.from_type(Cnf))
def test_tautologically_reduce_cnf_matches_recursive_version(instance: Cnf) -> None:
    assert tautologically_reduce_cnf(instance) == _recursive_reduce_cnf(instance)


def test_tautologically_reduce_returns_clauses_for_plain_frozensets() -> None:
    # Clauses that are plain frozensets of Lits still come back as Clauses.
    plain: Clause = cast(Clause, frozenset({lit(1), lit(2)}))
    assert type(tautologically_reduce_clause(plain)) is Clause
    result: Cnf = tautologically_reduce_cnf(cast(Cnf, frozenset({plain})))
    assert all(type(clause_instance) is Clause for clause_instance in result)
    assert result == cnf([[1, 2]])


@given(st.from_type(Cnf))
def test_tautologically_reduce_cnf_keeps_reduced_cnf(instance: Cnf) -> None:
    # Reducing an already reduced Cnf gives back the same Clauses.
    reduced: Cnf = tautologically_reduce_cnf(instance)
    assert tautologically_reduce_cnf(reduced) == reduced


@given(st.from_type(Cnf))
def test_tautologically_reduce_cnf_has_no_subsumed_clauses(instance: Cnf) -> None:
    result: Cnf = tautologically_reduce_cnf(instance)
    assert not any(clause1 < clause2 for clause1, clause2 in it.permutations(result, 2))
    assert result == FALSE_CNF or result == TRUE_CNF or TRUE_CLAUSE not in result


def test_tautologically_reduce_cnf_long_subsumption_chain() -> None:
    # Each clause subsumes every later one. The old recursive version made one recursive
    # call per removed clause (1,498 here, past Python's default limit of 1,000).
    chain: Cnf = cnf([range(1, size + 1) for size in range(1, 1500)])
    assert tautologically_reduce_cnf(chain) == cnf([[1]])


@given(st.integers(min_value=1), st.from_type(Bool))
def test_assign_variable_in_lit(positive_int: int, boolean: Bool) -> None:
    assert assign_variable_in_lit(lit(positive_int), variable(positive_int), boolean) == lit(
        boolean
    )
    assert assign_variable_in_lit(lit(-positive_int), variable(positive_int), boolean) == neg(
        lit(boolean)
    )
    assert assign_variable_in_lit(
        lit(positive_int + 1), variable(positive_int), boolean
    ) == lit(positive_int + 1)


@given(lit_strategy, st.from_type(Variable), st.from_type(Bool))
def test_assign_variable_in_lit_idempotence(
    literal: Lit, variable_instance: Variable, boolean: Bool
) -> None:
    assign_once: Lit = assign_variable_in_lit(literal, variable_instance, boolean)
    assert assign_variable_in_lit(assign_once, variable_instance, boolean) == assign_once


@pytest.mark.parametrize(
    "lit_collection,positive_integer,boolean,output",
    [
        ([1, -2], 1, Bool.TRUE, {Bool.TRUE}),
        ([1, -2], 1, Bool.FALSE, {-2}),
        ([1, -2, -1], 1, Bool.TRUE, {Bool.TRUE}),
        ([1, -2, -1], 1, Bool.FALSE, {Bool.TRUE}),
        ([1, -2], 2, Bool.TRUE, {1}),
        ([1, -2], 2, Bool.FALSE, {Bool.TRUE}),
        ([1, -2, -1], 2, Bool.TRUE, {Bool.TRUE}),
        ([1, -2, -1], 2, Bool.FALSE, {Bool.TRUE}),
    ],
)
def test_assign_variable_in_clause_with_example_cases(
    lit_collection: Collection[Lit],
    positive_integer: int,
    boolean: Bool,
    output: set[Bool],
) -> None:
    assert assign_variable_in_clause(
        clause(lit_collection), variable(positive_integer), boolean
    ) == frozenset(map(lit, output))


@given(st.from_type(Clause), st.from_type(Variable), st.from_type(Bool))
def test_assign_variable_in_clause(
    clause_instance: Clause, variable_instance: Variable, boolean: Bool
) -> None:
    assign_once: Clause = assign_variable_in_clause(
        clause_instance, variable_instance, boolean
    )
    assert assign_variable_in_clause(assign_once, variable_instance, boolean) == assign_once


@pytest.mark.parametrize(
    "clause_collection,positive_int,boolean,output",
    [
        ([[1, -2], [-1, 3]], 1, Bool.TRUE, [[3]]),
        ([[1, -2], [-1, 3]], 1, Bool.FALSE, [[-2]]),
    ],
)
def test_assign_variable_in_cnf(
    clause_collection: Collection[Collection[Lit]],
    positive_int: int,
    boolean: Bool,
    output: Collection[Collection[Lit]],
) -> None:
    assert assign_variable_in_cnf(
        cnf(clause_collection), variable(positive_int), boolean
    ) == cnf(output)


@given(st.from_type(Cnf), st.from_type(Variable), st.from_type(Bool))
def test_assign_variable_in_cnf_idempotence(
    cnf_instance: Cnf, variable_instance: Variable, boolean: Bool
) -> None:
    assign_once: Cnf = assign_variable_in_cnf(cnf_instance, variable_instance, boolean)
    assert assign_variable_in_cnf(assign_once, variable_instance, boolean) == assign_once


@given(st.from_type(Cnf), st.dictionaries(st.from_type(Variable), st.from_type(Bool)))
def test_assign(cnf_instance: Cnf, assignment: Assignment) -> None:
    assign_once: Cnf = assign(cnf_instance, assignment)
    assert assign(assign_once, assignment) == assign_once
    assert assign(cnf_instance, {}) == tautologically_reduce_cnf(cnf_instance)


@given(st.from_type(Cnf), st.dictionaries(st.from_type(Variable), st.from_type(Bool)))
def test_assign_matches_substitution(cnf_instance: Cnf, assignment: Assignment) -> None:
    """`assign` equals substituting every Lit, then reducing the whole Cnf once."""
    substituted: list[list[Lit]] = [
        [
            ft.reduce(
                lambda literal, item: assign_variable_in_lit(literal, *item),
                assignment.items(),
                literal,
            )
            for literal in clause_instance
        ]
        for clause_instance in cnf_instance
    ]
    assert assign(cnf_instance, assignment) == tautologically_reduce_cnf(cnf(substituted))


@pytest.mark.parametrize(
    "clause_collection,assignment_dict,output",
    [
        ([[1, -2], [-1, 3]], {1: Bool.TRUE}, [[3]]),
        ([[1, -2], [-1, 3]], {1: Bool.TRUE, 2: Bool.FALSE}, [[3]]),
        ([[1, -2], [-1, 3]], {1: Bool.TRUE, 2: Bool.FALSE, 3: Bool.FALSE}, [[Bool.FALSE]]),
        ([[Bool.TRUE]], {1: Bool.TRUE}, [[Bool.TRUE]]),
        ([[Bool.TRUE]], {}, [[Bool.TRUE]]),
        ([[Bool.FALSE]], {}, [[Bool.FALSE]]),
        ([[Bool.FALSE, 1], [2, -1]], {1: Bool.TRUE}, [[2]]),
        ([[Bool.FALSE, 1], [2]], {1: Bool.FALSE}, [[Bool.FALSE]]),
        ([[1]], {}, [[1]]),
    ],
)
def test_assign_with_examples(
    clause_collection: Collection[Collection[Lit]],
    assignment_dict: dict[int, Bool],
    output: Collection[Collection[Lit]],
) -> None:
    assert assign(
        cnf(clause_collection), {variable(k): v for k, v in assignment_dict.items()}
    ) == cnf(output)


def test_int_repr() -> None:
    assert int_repr(cnf([[1], [Bool.TRUE]])) == ((Bool.TRUE,), (1,))
    assert int_repr(cnf([[3, 1], [-2], [1, 2]])) == ((-2,), (1, 2), (1, 3))


@given(st.lists(st.from_type(Clause), min_size=1, max_size=6), st.randoms())
def test_int_repr_ignores_iteration_order(clauses: list[Clause], random: Random) -> None:
    shuffled: list[Clause] = random.sample(clauses, len(clauses))
    assert int_repr(cnf(shuffled)) == int_repr(cnf(clauses))
    assert list(int_repr(cnf(clauses))) == sorted(int_repr(cnf(clauses)))


def test_output_does_not_depend_on_hash_seed() -> None:
    # Lit and Bool hashes depend on Python's hash seed, so sets iterate in a different
    # order in each run. The printed and DIMACS forms must not.
    script: str = (
        "from normal_form.cnf import Bool, cnf, int_repr\n"
        "from normal_form.sat import cnf_to_dimacs\n"
        "x = cnf([[3, 1], [1, 2], [-1, 4], [2, -5, 6], [7], [-8, 9, 10], [1, Bool.TRUE]])\n"
        "print(str(x), int_repr(x), cnf_to_dimacs(x))\n"
    )
    outputs: set[str] = {
        subprocess.run(
            [sys.executable, "-c", script],
            env={**os.environ, "PYTHONHASHSEED": str(seed)},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for seed in range(4)
    }
    assert len(outputs) == 1


def test_bools_are_not_less_than_themselves() -> None:
    assert not Bool.TRUE < Bool.TRUE
    assert not Bool.FALSE < Bool.FALSE


@given(st.from_type(Cnf))
def test_cnf_returns_a_cnf_as_is(cnf_instance: Cnf) -> None:
    assert cnf(cnf_instance) is cnf_instance
    assert all(clause(x) is x for x in cnf_instance)
