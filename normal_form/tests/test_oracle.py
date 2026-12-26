import itertools as it
import random

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from normal_form import oracle
from normal_form import strategies as nfst
from normal_form.cnf import (
    TRUE_CNF,
    Assignment,
    Bool,
    Cnf,
    Lit,
    Variable,
    assign,
    cnf,
    tauto_reduce,
)
from normal_form.cnf_simplify import reduce_cnf
from normal_form.sat import (
    SatResult,
    cnf_bruteforce_satcheck,
    cnf_pysat_satcheck,
    cnf_variables,
)
from normal_form.tests.conftest import cnfs, lits_up_to

# Small Cnfs over Variables 1 to 6, with and without TRUE/FALSE Lits.
small_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(6), max_clause_size=4, max_clauses=6)
pure_cnfs: st.SearchStrategy[Cnf] = cnfs(
    lits_up_to(6, bools=False), max_clause_size=4, max_clauses=6
)
variables: st.SearchStrategy[Variable] = st.integers(1, 6).map(Variable)


def full_assignments(*cnf_instances: Cnf) -> list[dict[Variable, Bool]]:
    """Every assignment of all the Variables 1 to 6 (and those of the Cnfs)."""
    union: list[Variable] = sorted(
        frozenset(map(Variable, range(1, 7))).union(*map(cnf_variables, cnf_instances))
    )
    return [
        dict(zip(union, values, strict=True))
        for values in it.product(list(Bool), repeat=len(union))
    ]


def holds(cnf_instance: Cnf, assignment: Assignment) -> bool:
    """The reference semantics: assigning every Variable reduces the Cnf to TRUE."""
    return assign(cnf_instance, assignment) == TRUE_CNF


# is_model
# ========
@given(small_cnfs, st.data())
def test_is_model_agrees_with_assign(cnf_instance: Cnf, data: st.DataObject) -> None:
    assignment: dict[Variable, Bool] = data.draw(st.sampled_from(full_assignments()))
    expected: bool = holds(cnf_instance, assignment)
    assert oracle.is_model(cnf_instance, assignment) == expected
    as_bools: dict[int, bool] = {k: v is Bool.TRUE for k, v in assignment.items()}
    assert oracle.is_model(cnf_instance, as_bools) == expected
    as_ints: list[int] = [k if v is Bool.TRUE else -k for k, v in assignment.items()]
    assert oracle.is_model(cnf_instance, as_ints) == expected


@given(small_cnfs)
def test_is_model_accepts_bruteforce_models(cnf_instance: Cnf) -> None:
    result: SatResult = cnf_bruteforce_satcheck(cnf_instance)
    if result:
        assert oracle.is_model(cnf_instance, result.sat_assignment)


@given(small_cnfs, st.dictionaries(variables, st.sampled_from(Bool)))
def test_partial_model_holds_iff_every_completion_does(
    cnf_instance: Cnf, partial: dict[Variable, Bool]
) -> None:
    completions: list[dict[Variable, Bool]] = [
        full for full in full_assignments() if partial.items() <= full.items()
    ]
    expected: bool = all(holds(cnf_instance, full) for full in completions)
    assert oracle.is_model(cnf_instance, partial) == expected


def test_is_model_fixed_examples() -> None:
    assert oracle.is_model(cnf([[1, -1]]), {})
    assert oracle.is_model(cnf([[Bool.TRUE]]), [])
    assert not oracle.is_model(cnf([[Bool.FALSE]]), [])
    assert not oracle.is_model(cnf([[1, 2]]), [-1])
    assert oracle.is_model(cnf([[1, 2]]), [-1, 2, 3])


@pytest.mark.parametrize(
    ("model", "error"),
    [
        ([0], ValueError),
        ([1, -1], ValueError),
        ({0: True}, ValueError),
        ({1: 1}, TypeError),
    ],
)
def test_is_model_rejects_malformed_models(
    model: oracle.Model, error: type[Exception]
) -> None:
    with pytest.raises(error):
        oracle.is_model(cnf([[1]]), model)


def test_model_values_converts_every_form() -> None:
    expected: dict[Variable, bool] = {Variable(1): True, Variable(2): False}
    assert oracle.model_values({1: Bool.TRUE, 2: Bool.FALSE}) == expected
    assert oracle.model_values({1: True, 2: False}) == expected
    assert oracle.model_values((1, -2, 1)) == expected


# Brute force
# ===========
@given(small_cnfs)
def test_is_satisfiable_agrees_with_pysat(cnf_instance: Cnf) -> None:
    assert oracle.is_satisfiable(cnf_instance) == bool(cnf_pysat_satcheck(cnf_instance))


@given(small_cnfs, small_cnfs)
def test_equivalent_agrees_with_every_assignment(cnf1: Cnf, cnf2: Cnf) -> None:
    expected: bool = all(
        holds(cnf1, full) == holds(cnf2, full) for full in full_assignments(cnf1, cnf2)
    )
    assert oracle.equivalent(cnf1, cnf2) == expected


@given(small_cnfs)
def test_tauto_reduce_is_equivalent(cnf_instance: Cnf) -> None:
    assert oracle.equivalent(cnf_instance, tauto_reduce(cnf_instance))


# reduce_cnf rejects TRUE and FALSE Lits, so test it on Cnfs without them.
@given(nfst.cnfs(max_vars=6, max_clauses=8))
def test_reduce_cnf_is_equivalent(formula: nfst.Formula) -> None:
    assert oracle.equivalent(formula.cnf, reduce_cnf(formula.cnf))


# `nfst.cnfs` never puts a Variable twice in a Clause, so add Clauses `v ∨ ¬v ∨ ...` to its
# Cnfs. They are always true, so they must not change the result (#156).
@given(
    nfst.cnfs(max_vars=4, max_clauses=8),
    st.lists(
        st.tuples(st.integers(1, 4), st.frozensets(lits_up_to(4, bools=False), max_size=2)),
        min_size=1,
        max_size=4,
    ),
)
def test_reduce_cnf_ignores_clauses_with_a_lit_and_its_negation(
    formula: nfst.Formula, extra: list[tuple[int, frozenset[Lit]]]
) -> None:
    tautologies: Cnf = cnf([{v, -v} | rest for v, rest in extra])
    assert reduce_cnf(tautologies) == TRUE_CNF
    padded: Cnf = cnf([*formula.cnf, *tautologies])
    reduced: Cnf = reduce_cnf(padded)
    assert oracle.equivalent(padded, reduced)
    assert reduced == reduce_cnf(formula.cnf)


@given(pure_cnfs)
@example(cnf([[-5, 5, 6], [-6, 5, 6]]))  # The Cnf reported in #156.
def test_reduce_cnf_is_equivalent_on_any_clauses(cnf_instance: Cnf) -> None:
    assert oracle.equivalent(cnf_instance, reduce_cnf(cnf_instance))


@given(small_cnfs, small_cnfs)
def test_equisatisfiable_compares_answers(cnf1: Cnf, cnf2: Cnf) -> None:
    expected: bool = bool(cnf_pysat_satcheck(cnf1)) == bool(cnf_pysat_satcheck(cnf2))
    assert oracle.equisatisfiable(cnf1, cnf2) == expected


def test_brute_force_limits() -> None:
    at_limit: Cnf = cnf([range(1, oracle.MAX_VARIABLES + 1)])
    assert oracle.is_satisfiable(at_limit)
    assert oracle.equivalent(at_limit, at_limit)
    over: Cnf = cnf([[oracle.MAX_VARIABLES + 1]])
    with pytest.raises(oracle.TooManyVariablesError, match="limit is 20"):
        oracle.equivalent(at_limit, over)
    with pytest.raises(oracle.TooManyVariablesError):
        oracle.equisatisfiable(cnf([range(1, 22)]), over)


def test_full_clause_set_is_unsatisfiable() -> None:
    assert not oracle.is_satisfiable(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]]))
    assert oracle.is_satisfiable(cnf([[1, 2], [1, -2], [-1, 2]]))


# Metamorphic helpers
# ===================
@given(pure_cnfs, st.permutations(range(1, 9)), st.frozensets(variables))
def test_rename_variables_maps_models(
    cnf_instance: Cnf, names: list[int], flipped: frozenset[Variable]
) -> None:
    renaming: dict[int, int] = {
        old: -new if old in flipped else new for old, new in enumerate(names, start=1)
    }
    renamed: Cnf = oracle.rename_variables(cnf_instance, renaming)
    assert oracle.equisatisfiable(cnf_instance, renamed)
    assert cnf_variables(renamed) == {abs(renaming[v]) for v in cnf_variables(cnf_instance)}
    result: SatResult = cnf_bruteforce_satcheck(cnf_instance)
    if result:
        new_model: dict[int, bool] = {
            abs(renaming[k]): (v is Bool.TRUE) != (k in flipped)
            for k, v in result.sat_assignment.items()
        }
        assert oracle.is_model(renamed, new_model)


def test_rename_variables_keeps_bools_and_unnamed_variables() -> None:
    renamed: Cnf = oracle.rename_variables(cnf([[1, -2, Bool.FALSE]]), {1: 3})
    assert renamed == cnf([[3, -2, Bool.FALSE]])


def test_rename_variables_flips_negative_names() -> None:
    assert oracle.rename_variables(cnf([[1, 2], [-1, 3]]), {1: -4}) == cnf([[-4, 2], [4, 3]])


@pytest.mark.parametrize("name", [2, -2])
def test_rename_variables_rejects_collisions(name: int) -> None:
    with pytest.raises(ValueError, match="same name"):
        oracle.rename_variables(cnf([[1, 2]]), {1: name})


def test_rename_variables_rejects_zero() -> None:
    with pytest.raises(ValueError):
        oracle.rename_variables(cnf([[1, 2]]), {1: 0})


@given(small_cnfs, st.frozensets(variables))
def test_flip_polarities_maps_models(cnf_instance: Cnf, flipped: frozenset[Variable]) -> None:
    flipped_cnf: Cnf = oracle.flip_polarities(cnf_instance, flipped)
    assert oracle.flip_polarities(flipped_cnf, flipped) == cnf_instance
    assert oracle.equisatisfiable(cnf_instance, flipped_cnf)
    result: SatResult = cnf_bruteforce_satcheck(cnf_instance)
    if result:
        new_model: dict[Variable, bool] = {
            k: (v is Bool.TRUE) != (k in flipped) for k, v in result.sat_assignment.items()
        }
        assert oracle.is_model(flipped_cnf, new_model)


@given(small_cnfs, st.integers())
def test_shuffle_clauses_keeps_the_cnf(cnf_instance: Cnf, seed: int) -> None:
    shuffled: list[list[Lit]] = oracle.shuffle_clauses(cnf_instance, random.Random(seed))
    assert cnf(shuffled) == cnf_instance
    assert shuffled == oracle.shuffle_clauses(cnf_instance, random.Random(seed))
    assert cnf(oracle.shuffle_clauses(shuffled, random.Random(seed + 1))) == cnf_instance


@given(small_cnfs, st.frozensets(lits_up_to(6), min_size=1, max_size=4))
def test_add_clause_only_removes_models(cnf_instance: Cnf, new_clause: frozenset[Lit]) -> None:
    bigger: Cnf = oracle.add_clause(cnf_instance, new_clause)
    for full in full_assignments(cnf_instance, bigger):
        if holds(bigger, full):
            assert holds(cnf_instance, full)
    if not oracle.is_satisfiable(cnf_instance):
        assert not oracle.is_satisfiable(bigger)


@pytest.mark.parametrize(
    ("model", "message"),
    [([0], "nonzero"), ([1, -1], "gives both"), ([-1, 1], "gives both")],
)
def test_model_values_refuses_bad_integers(model: list[int], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        oracle.model_values(model)
