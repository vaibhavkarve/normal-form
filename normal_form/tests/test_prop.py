import functools as ft
import itertools as it

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from normal_form import oracle
from normal_form.cnf import (
    FALSE_CLAUSE,
    FALSE_CNF,
    TRUE_CLAUSE,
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
    neg,
    tauto_reduce,
)
from normal_form.minimization import MAX_VARIABLES, minimal_cnf
from normal_form.prop import (
    clause_and_clause,
    clause_and_literal,
    clause_or_clause,
    clause_or_literal,
    cnf_and_clause,
    cnf_and_cnf,
    cnf_and_literal,
    cnf_or_clause,
    cnf_or_cnf,
    cnf_or_cnf_equisat,
    cnf_or_literal,
    literal_and_literal,
    literal_or_literal,
    neg_clause,
    neg_cnf,
    neg_cnf_equisat,
)
from normal_form.sat import cnf_bruteforce_satcheck, cnf_variables, generate_assignments
from normal_form.tests.conftest import cnfs, lit_strategy, lits_up_to


@given(lit_strategy, lit_strategy)
def test_literal_and_literal(lit1: Lit, lit2: Lit) -> None:
    # Check the definition.
    assert literal_and_literal(lit1, lit2) == cnf([[lit1], [lit2]])
    # Check commutativity.
    assert literal_and_literal(lit1, lit2) == literal_and_literal(lit2, lit1)
    # Check l ∧ l = l.
    assert literal_and_literal(lit1, lit1) == cnf([[lit1]])
    # Check l ∧ ⊤ = l (after simplification).
    assert tauto_reduce(literal_and_literal(lit1, lit(Bool.TRUE))) == cnf([[lit1]])
    # Check l ∧ ⊥ = ⊥ (after simplification)
    assert tauto_reduce(literal_and_literal(lit1, lit(Bool.FALSE))) == FALSE_CNF


@given(st.from_type(Clause), lit_strategy)
def test_clause_and_literal(clause_instance: Clause, literal: Lit) -> None:
    # Check the definition.
    assert clause_and_literal(clause_instance, literal) == cnf([clause_instance, [literal]])
    # Check commutativity.
    assert clause_and_literal(clause([literal]), literal) == cnf([[literal]])
    # Check c ∧ ⊤ = c (after simplification).
    assert tauto_reduce(clause_and_literal(clause_instance, lit(Bool.TRUE))) == tauto_reduce(
        cnf([clause_instance])
    )
    # Check c ∧ ⊥ = ⊥ (after simplification).
    assert tauto_reduce(clause_and_literal(clause_instance, lit(Bool.FALSE))) == FALSE_CNF
    # Check ⊤ ∧ l = l (after simplification).
    assert tauto_reduce(clause_and_literal(TRUE_CLAUSE, literal)) == cnf([[literal]])
    # Check ⊥ ∧ l = ⊥ (after simplification).
    assert tauto_reduce(clause_and_literal(FALSE_CLAUSE, literal)) == FALSE_CNF


@given(st.from_type(Clause), st.from_type(Clause))
def test_clause_and_clause(cl1: Clause, cl2: Clause) -> None:
    # Check the definition.
    assert clause_and_clause(cl1, cl2) == cnf([cl1, cl2])
    # Check commutativity.
    assert clause_and_clause(cl1, cl2) == clause_and_clause(cl2, cl1)
    # Check c ∧ c = c.
    assert clause_and_clause(cl1, cl1) == cnf([cl1])
    # Check c ∧ ⊤ = c (with simplification).
    assert tauto_reduce(clause_and_clause(cl1, TRUE_CLAUSE)) == tauto_reduce(cnf([cl1]))
    # Check c ∧ ⊥ = ⊥ (after simplification).
    assert tauto_reduce(clause_and_clause(cl1, FALSE_CLAUSE)) == FALSE_CNF


@given(st.from_type(Cnf), lit_strategy)
def test_cnf_and_literal(cnf_instance: Cnf, literal: Lit) -> None:
    # Check the definition.
    assert cnf_and_literal(cnf_instance, literal) == cnf(cnf_instance | cnf([[literal]]))
    # Check commutativity.
    assert cnf_and_literal(cnf([[literal]]), literal) == cnf([[literal]])
    # Check x ∧ ⊤ = x (with simplification).
    assert tauto_reduce(cnf_and_literal(cnf_instance, lit(Bool.TRUE))) == tauto_reduce(
        cnf_instance
    )
    # Check x ∧ ⊥ = ⊥ (with simplification).
    assert tauto_reduce(cnf_and_literal(cnf_instance, lit(Bool.FALSE))) == FALSE_CNF
    # Check ⊤ ∧ l = l (with simplification).
    assert tauto_reduce(cnf_and_literal(TRUE_CNF, literal)) == cnf([[literal]])
    # Check ⊥ ∧ l = ⊥ (with simplification).
    assert tauto_reduce(cnf_and_literal(FALSE_CNF, literal)) == FALSE_CNF


@given(st.from_type(Cnf), st.from_type(Clause))
def test_cnf_and_clause(cnf_instance: Cnf, clause_instance: Clause) -> None:
    # Check the definition.
    assert cnf_and_clause(cnf_instance, clause_instance) == cnf(
        cnf_instance | cnf([clause_instance])
    )
    # Check commutativity.
    assert cnf_and_clause(cnf([clause_instance]), clause_instance) == cnf([clause_instance])
    # Check x ∧ ⊤ = x (with simplification).
    assert tauto_reduce(cnf_and_clause(cnf_instance, TRUE_CLAUSE)) == tauto_reduce(
        cnf_instance
    )
    # Check x ∧ ⊥ = ⊥ (with simplification).
    assert tauto_reduce(cnf_and_clause(cnf_instance, FALSE_CLAUSE)) == FALSE_CNF
    # Check ⊤ ∧ c = c (with simplification).
    assert tauto_reduce(cnf_and_clause(TRUE_CNF, clause_instance)) == tauto_reduce(
        cnf([clause_instance])
    )
    # Check ⊥ ∧ c = ⊥ (with simplification).
    assert tauto_reduce(cnf_and_clause(FALSE_CNF, clause_instance)) == FALSE_CNF


@given(st.from_type(Cnf), st.from_type(Cnf))
def test_cnf_and_cnf(cnf1: Cnf, cnf2: Cnf) -> None:
    # Check the definition.
    assert cnf_and_cnf(cnf1, cnf2) == cnf(cnf1 | cnf2)
    # Check commutativity.
    assert cnf_and_cnf(cnf1, cnf2) == cnf_and_cnf(cnf2, cnf1)
    # Check x ∧ x = x.
    assert cnf_and_cnf(cnf1, cnf1) == cnf1
    # Check x ∧ ⊤ = x (with simplification).
    assert tauto_reduce(cnf_and_cnf(cnf1, TRUE_CNF)) == tauto_reduce(cnf1)
    # Check x ∧ ⊥ = ⊥ (with simplification).
    assert tauto_reduce(cnf_and_cnf(cnf1, FALSE_CNF)) == FALSE_CNF


@given(lit_strategy, lit_strategy)
def test_literal_or_literal(lit1: Lit, lit2: Lit) -> None:
    # Check the definition.
    assert literal_or_literal(lit1, lit2) == clause([lit1, lit2])
    # Check commutativity.
    assert literal_or_literal(lit1, lit2) == literal_or_literal(lit2, lit1)
    # Check l ∨ l = l.
    assert literal_or_literal(lit1, lit1) == clause([lit1])
    # Check l ∨ ⊤ = ⊤ (after simplification).
    assert tauto_reduce(literal_or_literal(lit1, lit(Bool.TRUE))) == TRUE_CLAUSE
    # Check l ∨ ⊥ = l (after simplification)
    assert tauto_reduce(literal_or_literal(lit1, lit(Bool.FALSE))) == clause([lit1])


@given(st.from_type(Clause), lit_strategy)
def test_clause_or_literal(clause_instance: Clause, literal: Lit) -> None:
    # Check the definition.
    assert clause_or_literal(clause_instance, literal) == clause(clause_instance | {literal})
    # Check commutativity.
    assert clause_or_literal(clause([literal]), literal) == clause([literal])
    # Check c ∨ ⊤ = ⊤ (after simplification).
    assert tauto_reduce(clause_or_literal(clause_instance, lit(Bool.TRUE))) == TRUE_CLAUSE
    # Check c ∨ ⊥ = c (after simplification).
    assert tauto_reduce(clause_or_literal(clause_instance, lit(Bool.FALSE))) == tauto_reduce(
        clause_instance
    )
    # Check ⊤ ∨ l = ⊤ (after simplification).
    assert tauto_reduce(clause_or_literal(TRUE_CLAUSE, literal)) == TRUE_CLAUSE
    # Check ⊥ ∨ l = l (after simplification).
    assert tauto_reduce(clause_or_literal(FALSE_CLAUSE, literal)) == clause([literal])


@given(st.from_type(Clause), st.from_type(Clause))
def test_clause_or_clause(cl1: Clause, cl2: Clause) -> None:
    # Check the definition.
    assert clause_or_clause(cl1, cl2) == clause(cl1 | cl2)
    # Check commutativity.
    assert clause_or_clause(cl1, cl2) == clause_or_clause(cl2, cl1)
    # Check c ∨ c = c.
    assert clause_or_clause(cl1, cl1) == cl1
    # Check c ∨ ⊤ = ⊤ (with simplification).
    assert tauto_reduce(clause_or_clause(cl1, TRUE_CLAUSE)) == TRUE_CLAUSE
    # Check c ∨ ⊥ = c (after simplification).
    assert tauto_reduce(clause_or_clause(cl1, FALSE_CLAUSE)) == tauto_reduce(cl1)


@given(st.from_type(Cnf), lit_strategy)
def test_cnf_or_literal(cnf_instance: Cnf, literal: Lit) -> None:
    # Check the definition.
    assert cnf_or_literal(cnf_instance, literal) == cnf(
        [clause | {literal} for clause in cnf_instance]
    )
    # Check commutativity.
    assert cnf_or_literal(cnf([[literal]]), literal) == cnf([[literal]])
    # Check x ∨ ⊤ = ⊤ (with simplification).
    assert tauto_reduce(cnf_or_literal(cnf_instance, lit(Bool.TRUE))) == TRUE_CNF
    # Check x ∨ ⊥ = x (with simplification).
    assert tauto_reduce(cnf_or_literal(cnf_instance, lit(Bool.FALSE))) == tauto_reduce(
        cnf_instance
    )
    # Check ⊤ ∨ l = ⊤ (with simplification).
    assert tauto_reduce(cnf_or_literal(TRUE_CNF, literal)) == TRUE_CNF
    # Check ⊥ ∨ l = l (with simplification).
    assert tauto_reduce(cnf_or_literal(FALSE_CNF, literal)) == cnf([[literal]])


@given(st.from_type(Cnf), st.from_type(Clause))
def test_cnf_or_clause(cnf_instance: Cnf, clause_instance: Clause) -> None:
    # Check the definition.
    assert cnf_or_clause(cnf_instance, clause_instance) == cnf(
        [clause | clause_instance for clause in cnf_instance]
    )
    # Check commutativity.
    assert cnf_or_clause(cnf([clause_instance]), clause_instance) == cnf([clause_instance])
    # Check x ∨ ⊤ = ⊤ (with simplification).
    assert tauto_reduce(cnf_or_clause(cnf_instance, TRUE_CLAUSE)) == TRUE_CNF
    # Check x ∨ ⊥ = x (with simplification).
    assert tauto_reduce(cnf_or_clause(cnf_instance, FALSE_CLAUSE)) == tauto_reduce(
        cnf_instance
    )
    # Check ⊤ ∨ c = ⊤ (with simplification).
    assert tauto_reduce(cnf_or_clause(TRUE_CNF, clause_instance)) == TRUE_CNF
    # Check ⊥ ∨ c = c (with simplification).
    assert tauto_reduce(cnf_or_clause(FALSE_CNF, clause_instance)) == tauto_reduce(
        cnf([clause_instance])
    )


@given(st.from_type(Cnf), st.from_type(Cnf))
def test_cnf_or_cnf(cnf1: Cnf, cnf2: Cnf) -> None:
    # Check the definition.
    assert cnf_or_cnf(cnf1, cnf2) == cnf(
        [clause1 | clause2 for clause1, clause2 in it.product(cnf1, cnf2)]
    )
    # Check commutativity.
    assert cnf_or_cnf(cnf1, cnf2) == cnf_or_cnf(cnf1=cnf2, cnf2=cnf1)
    # Check x ∨ x = x (with simplification).
    assert tauto_reduce(cnf_or_cnf(cnf1, cnf1)) == tauto_reduce(cnf1)
    # Check x ∨ ⊤ = ⊤ (with simplification).
    assert tauto_reduce(cnf_or_cnf(cnf1, TRUE_CNF)) == TRUE_CNF
    # Check x ∨ ⊥ = x (with simplification).
    assert tauto_reduce(cnf_or_cnf(cnf1, FALSE_CNF)) == tauto_reduce(cnf1)


def equivalent(cnf1: Cnf, cnf2: Cnf) -> bool:
    """Check that two Cnfs agree under every assignment of their Variables."""
    both: Cnf = cnf_and_cnf(cnf1, cnf2)
    return all(
        assign(cnf1, assignment) == assign(cnf2, assignment)
        for assignment in generate_assignments(both)
    )


# Small Cnfs over a few Variables, so that every assignment can be checked.
small_cnfs: st.SearchStrategy[Cnf] = st.frozensets(
    st.frozensets(
        st.integers(min_value=-4, max_value=4).filter(lambda x: x), min_size=1, max_size=3
    ),
    min_size=1,
    max_size=3,
).map(cnf)


@given(small_cnfs, small_cnfs, small_cnfs)
@settings(max_examples=max(10, settings().max_examples // 10))
def test_distributivity(cnf1: Cnf, cnf2: Cnf, cnf3: Cnf) -> None:
    # Conjunction distributes over disjunction.
    assert equivalent(
        cnf_and_cnf(cnf1, cnf_or_cnf(cnf2, cnf3)),
        cnf_or_cnf(cnf_and_cnf(cnf1, cnf2), cnf_and_cnf(cnf1, cnf3)),
    )
    # Disjunction distributes over conjunction.
    assert equivalent(
        cnf_or_cnf(cnf1, cnf_and_cnf(cnf2, cnf3)),
        cnf_and_cnf(cnf_or_cnf(cnf1, cnf2), cnf_or_cnf(cnf1, cnf3)),
    )


@given(st.from_type(Clause))
@settings(max_examples=10)
def test_neg_clause(clause_instance: Clause) -> None:
    # Check the definition.
    assert neg_clause(clause_instance) == cnf(
        [clause([neg(literal)]) for literal in clause_instance]
    )


@pytest.mark.parametrize(
    "cnf_instance",
    [
        cnf([[1]]),
        cnf([[1, -2]]),
        cnf([[1], [-2]]),
        cnf([[1, -2], [2, -3]]),
        cnf([[1, 2, 3], [-1, 4]]),
    ],
)
def test_neg_cnf(cnf_instance: Cnf) -> None:
    negation: Cnf = neg_cnf(cnf_instance)
    # Check the definition.
    assert negation == ft.reduce(cnf_or_cnf, map(neg_clause, cnf_instance))
    # A Cnf and its negation are never true together, and one of them is always true.
    assert not cnf_bruteforce_satcheck(cnf_and_cnf(cnf_instance, negation))
    assert not cnf_bruteforce_satcheck(neg_cnf(cnf_or_cnf(cnf_instance, negation)))


@given(cnfs(lits_up_to(5), max_clause_size=4, max_clauses=5))
def test_smallest_negation(cnf_instance: Cnf) -> None:
    negation: Cnf = neg_cnf(cnf_instance)
    smallest: Cnf = neg_cnf(cnf_instance, smallest=True)
    assert oracle.equivalent(smallest, negation)
    assert cnf_variables(smallest) <= cnf_variables(cnf_instance)
    composed: Cnf = minimal_cnf(negation)
    assert len(smallest) == len(composed)
    assert sum(map(len, smallest)) == sum(map(len, composed))


def test_smallest_negation_limit() -> None:
    clause_instance: Clause = clause(range(1, MAX_VARIABLES + 1))
    assert neg_cnf(cnf([clause_instance]), smallest=True) == neg_clause(clause_instance)
    # Variables that tautological reduction removes don't count.
    longer: Clause = clause(range(1, MAX_VARIABLES + 2))
    assert neg_cnf(cnf([[1], longer]), smallest=True) == cnf([[-1]])
    with pytest.raises(oracle.TooManyVariablesError, match="limited to 14 Variables, not 15"):
        neg_cnf(cnf([longer]), smallest=True)
    # Variable 1 makes no difference, but tautological reduction can't tell. Multiplying the
    # negation out shows it.
    hidden: Cnf = cnf([[1, *range(2, MAX_VARIABLES + 2)], [-1, *range(2, MAX_VARIABLES + 2)]])
    with pytest.raises(oracle.TooManyVariablesError, match="limited to 14 Variables, not 15"):
        neg_cnf(hidden, smallest=True)
    assert minimal_cnf(neg_cnf(hidden)) == cnf([-v] for v in range(2, MAX_VARIABLES + 2))


def test_smallest_is_keyword_only() -> None:
    with pytest.raises(TypeError, match="positional"):
        neg_cnf(cnf([[1]]), True)  # ty: ignore[too-many-positional-arguments]


# Cnfs that also hold TRUE and FALSE, small enough to check every assignment.
tiny_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(3), max_clause_size=3, max_clauses=3)


def extends_the_same_assignments(equisat: Cnf, equivalent_cnf: Cnf) -> bool:
    """Check that an assignment of 1, 2 and 3 satisfies one Cnf iff it extends to the other."""
    return all(
        bool(cnf_bruteforce_satcheck(assign(equisat, assignment), progress=False))
        == (assign(equivalent_cnf, assignment) == TRUE_CNF)
        for assignment in generate_assignments(cnf([[1, 2, 3]]))
    )


@given(tiny_cnfs, tiny_cnfs)
@settings(max_examples=max(10, settings().max_examples // 2))
def test_cnf_or_cnf_equisat(cnf1: Cnf, cnf2: Cnf) -> None:
    # Avoid 3, so that the helpers stay apart from the variables that are assigned.
    result: Cnf = cnf_or_cnf_equisat(cnf1, cnf2, avoid=cnf([[3]]))
    assert len(result) == len(cnf1) + len(cnf2) + 1
    assert extends_the_same_assignments(result, cnf_or_cnf(cnf1, cnf2))


@given(tiny_cnfs)
@settings(max_examples=max(10, settings().max_examples // 2))
def test_neg_cnf_equisat(cnf1: Cnf) -> None:
    result: Cnf = neg_cnf_equisat(cnf1, avoid=cnf([[3]]))
    assert len(result) == sum(map(len, cnf1)) + 1
    assert extends_the_same_assignments(result, neg_cnf(cnf1))
    # Its own negation is always satisfiable, as its docstring warns.
    assert cnf_bruteforce_satcheck(neg_cnf_equisat(result), progress=False)


@given(tiny_cnfs, tiny_cnfs, st.from_type(Cnf))
def test_equisat_helpers_are_new(cnf1: Cnf, cnf2: Cnf, avoid: Cnf) -> None:
    disjunction: Cnf = cnf_or_cnf_equisat(cnf1, cnf2, avoid=avoid)
    old: frozenset[Variable] = cnf_variables(cnf1) | cnf_variables(avoid)
    assert len(cnf_variables(disjunction) - old - cnf_variables(cnf2)) == 2
    negation: Cnf = neg_cnf_equisat(cnf1, avoid=avoid)
    assert len(cnf_variables(negation) - old) == len(cnf1)


def test_equisat_avoid_keeps_a_conjunction_satisfiable() -> None:
    other: Cnf = cnf([[1], [-2], [-3]])
    # Without `avoid`, the helpers are 2 and 3, which `other` makes false.
    assert not cnf_bruteforce_satcheck(
        cnf_and_cnf(other, cnf_or_cnf_equisat(cnf([[1]]), cnf([[-1]])))
    )
    assert cnf_bruteforce_satcheck(
        cnf_and_cnf(other, cnf_or_cnf_equisat(cnf([[1]]), cnf([[-1]]), avoid=other))
    )
