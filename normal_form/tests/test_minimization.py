"""Tests for minimization.py."""

import functools as ft
import itertools as it
import operator
import sys
from typing import TypeAlias

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from normal_form import isomorphism, minimization, oracle
from normal_form import strategies as nfst
from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Bool,
    Clause,
    Cnf,
    cnf,
    tautologically_reduce_cnf,
)
from normal_form.cnf_simplify import reduce_cnf
from normal_form.minimization import Cost, minimal_cnf, minimal_cnfs
from normal_form.sat import cnf_variables
from normal_form.tests.conftest import cnfs, lits_up_to, show_bars_at_once

COSTS: list[Cost] = ["clauses", "literals"]
Size: TypeAlias = tuple[int, int]

costs: st.SearchStrategy[Cost] = st.sampled_from(COSTS)
small_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(5), max_clause_size=4, max_clauses=8)


def size(cnf_instance: Cnf, cost: Cost) -> Size:
    """The cost of a Cnf, followed by the cost that breaks ties. TRUE has no Clauses."""
    if cnf_instance == TRUE_CNF:
        return (0, 0)
    n_clauses: int = len(cnf_instance)
    n_lits: int = sum(map(len, cnf_instance))
    return (n_clauses, n_lits) if cost == "clauses" else (n_lits, n_clauses)


def every_clause(n_vars: int) -> list[Clause]:
    """Every Clause on the Variables 1 to ``n_vars`` without a Variable and its negation."""
    signs: it.product[tuple[int, ...]] = it.product((0, 1, -1), repeat=n_vars)
    return [
        Clause(sign * var for var, sign in enumerate(row, start=1) if sign)
        for row in signs
        if any(row)
    ]


def zeros_of(cnf_instance: Cnf, n_vars: int) -> int:
    """The assignments that make a Cnf false, as the bits of an integer."""
    return sum(
        1 << number
        for number in range(1 << n_vars)
        if not oracle.is_model(
            cnf_instance, {v + 1: bool(number >> v & 1) for v in range(n_vars)}
        )
    )


def smallest_sizes(n_vars: int, cost: Cost) -> dict[int, Size]:
    """The size of a smallest Cnf for each function that isn't constant.

    This doesn't use prime implicates or a solver. It adds every Clause to every function
    found so far, until no function gets a smaller Cnf.
    """
    clauses: list[tuple[int, Size]] = [
        (zeros_of(Cnf([c]), n_vars), size(Cnf([c]), cost)) for c in every_clause(n_vars)
    ]
    best: dict[int, Size] = {0: (0, 0)}
    changed: dict[int, Size] = dict(best)
    while changed:
        found: dict[int, Size] = {}
        for (zeros, (main, tie)), (more, (added, added_tie)) in it.product(
            changed.items(), clauses
        ):
            union: int = zeros | more
            new: Size = (main + added, tie + added_tie)
            if new < found.get(union, best.get(union, (sys.maxsize, 0))):
                found[union] = new
        best |= found
        changed = found
    return best


@pytest.mark.parametrize("cost", COSTS)
@pytest.mark.parametrize("n_vars", [1, 2, 3])
def test_minimal_cnfs_are_the_smallest(n_vars: int, cost: Cost) -> None:
    listed: list[Cnf] = list(minimal_cnfs(n_vars, cost=cost))
    assert (listed[0], listed[-1]) == (TRUE_CNF, FALSE_CNF)
    by_function: dict[int, Cnf] = {zeros_of(x, n_vars): x for x in listed}
    everywhere: int = (1 << (1 << n_vars)) - 1
    assert len(listed) == len(by_function) == everywhere + 1
    expected: dict[int, Size] = smallest_sizes(n_vars, cost)
    # FALSE is a single constant, which is smaller than any Cnf without constants.
    expected[everywhere] = (1, 1)
    assert {zeros: size(x, cost) for zeros, x in by_function.items()} == expected


@pytest.mark.parametrize("cost", COSTS)
@pytest.mark.parametrize("n_vars", [1, 2, 3])
def test_one_function_from_each_class(n_vars: int, cost: Cost) -> None:
    def class_of(cnf_instance: Cnf) -> bytes:
        """The class of a function: the canonical key of its Clauses with all Variables."""
        zeros: int = zeros_of(cnf_instance, n_vars)
        full_clauses: list[Clause] = [c for c in every_clause(n_vars) if len(c) == n_vars]
        falsified: list[Clause] = [
            c for c in full_clauses if zeros_of(Cnf([c]), n_vars) & zeros
        ]
        return isomorphism.canonical_key(Cnf(falsified)) if falsified else b""

    sizes: dict[bytes, Size] = {
        class_of(x): size(x, cost) for x in minimal_cnfs(n_vars, cost=cost)
    }
    listed: list[Cnf] = list(minimal_cnfs(n_vars, cost=cost, up_to_renaming=True))
    assert (listed[0], listed[-1]) == (TRUE_CNF, FALSE_CNF)
    assert len(listed) == len(sizes) == {1: 3, 2: 6, 3: 22}[n_vars]
    assert {class_of(x): size(x, cost) for x in listed} == sizes


@given(small_cnfs, costs)
def test_minimal_cnf_is_equivalent_and_no_larger(target: Cnf, cost: Cost) -> None:
    smallest: Cnf = minimal_cnf(target, cost=cost)
    assert oracle.equivalent(smallest, target)
    assert cnf_variables(smallest) <= cnf_variables(target)
    assert size(smallest, cost) <= size(tautologically_reduce_cnf(target), cost)
    assert size(minimal_cnf(smallest, cost=cost), cost) == size(smallest, cost)


@given(nfst.cnfs(max_vars=7, max_clauses=20), costs)
def test_minimal_cnf_is_no_larger_than_reduce_cnf(formula: nfst.Formula, cost: Cost) -> None:
    smallest: Cnf = minimal_cnf(formula.cnf, cost=cost)
    assert oracle.equivalent(smallest, formula.cnf)
    assert size(smallest, cost) <= size(reduce_cnf(formula.cnf), cost)


@given(nfst.cnfs(max_vars=5, max_clauses=10), st.permutations([-9, 2, -30, 4, 7]), costs)
def test_renaming_keeps_the_smallest_size(
    formula: nfst.Formula, names: list[int], cost: Cost
) -> None:
    renamed: Cnf = oracle.rename_variables(formula.cnf, dict(enumerate(names, start=1)))
    assert size(minimal_cnf(renamed, cost=cost), cost) == size(
        minimal_cnf(formula.cnf, cost=cost), cost
    )


def test_costs_can_disagree() -> None:
    # The two costs agree on every function of up to 4 Variables, so this one has 5.
    target: Cnf = cnf(
        [
            [1, 3, 4, -5],
            [1, -2, 3, 5],
            [-1, 3, 4, 5],
            [-1, -2, 4, -5],
            [2, -3],
            [2, -4],
            [-3, -4],
        ]
    )
    fewest_clauses: Cnf = minimal_cnf(target, cost="clauses")
    fewest_literals: Cnf = minimal_cnf(target, cost="literals")
    assert (len(fewest_clauses), sum(map(len, fewest_clauses))) == (7, 22)
    assert (len(fewest_literals), sum(map(len, fewest_literals))) == (8, 21)
    assert oracle.equivalent(fewest_clauses, fewest_literals)


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        (TRUE_CNF, TRUE_CNF),
        (FALSE_CNF, FALSE_CNF),
        (cnf([[1, -1], [2, Bool.TRUE]]), TRUE_CNF),
        (cnf([[1], [-1, 2], [-2]]), FALSE_CNF),
        (cnf([[1, 2], [1, -2]]), cnf([[1]])),
        (cnf([[1], [-1, 2]]), cnf([[1], [2]])),
        (cnf([[7, Bool.FALSE], [-7, 9]]), cnf([[7], [9]])),
    ],
)
def test_known_answers(target: Cnf, expected: Cnf) -> None:
    for cost in COSTS:
        assert minimal_cnf(target, cost=cost) == expected


def test_parity_can_not_be_shortened() -> None:
    # Any two Clauses of a parity function are at least two signs apart.
    parity: Cnf = cnf(
        [sign * var for var, sign in enumerate(signs, start=1)]
        for signs in it.product((1, -1), repeat=6)
        if ft.reduce(operator.mul, signs) > 0
    )
    assert minimal_cnf(parity) == parity


# One Clause for each assignment that makes the function false is the longest way to write it.
@pytest.mark.parametrize("n_vars", [1, 2, 3])
def test_simplifiers_on_every_function(n_vars: int) -> None:
    full_clauses: list[Clause] = [c for c in every_clause(n_vars) if len(c) == n_vars]
    for chosen in it.product((False, True), repeat=len(full_clauses)):
        if any(chosen):
            target: Cnf = Cnf(it.compress(full_clauses, chosen))
            smallest: Cnf = minimal_cnf(target)
            for simplify in (reduce_cnf, tautologically_reduce_cnf):
                simplified: Cnf = simplify(target)
                assert oracle.equivalent(simplified, target)
                assert size(smallest, "clauses") <= size(simplified, "clauses")


def test_limits() -> None:
    limit: int = minimization.MAX_VARIABLES
    longest: Cnf = cnf([range(1, limit + 1)])
    assert minimal_cnf(longest) == longest
    with pytest.raises(oracle.TooManyVariablesError, match="limited to 14 Variables, not 15"):
        minimal_cnf(cnf([range(1, limit + 2)]))
    # Variables that tautological reduction removes don't count.
    assert minimal_cnf(cnf([[1], range(1, limit + 2)])) == cnf([[1]])
    with pytest.raises(oracle.TooManyVariablesError, match="limited to 4 "):
        minimal_cnfs(5)
    with pytest.raises(oracle.TooManyVariablesError, match="limited to 5 "):
        minimal_cnfs(6, up_to_renaming=True)
    assert next(minimal_cnfs(5, up_to_renaming=True)) == TRUE_CNF


def test_bad_arguments() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        minimal_cnfs(0)
    with pytest.raises(ValueError, match="cost must be one of"):
        minimal_cnf(cnf([[1]]), cost="variables")
    for up_to_renaming in (False, True):
        with pytest.raises(ValueError, match="cost must be one of"):
            minimal_cnfs(2, cost="variables", up_to_renaming=up_to_renaming)
    with pytest.raises(TypeError, match="positional"):
        minimal_cnfs(2, "clauses", True)  # ty: ignore[too-many-positional-arguments]


@settings(max_examples=max(10, settings().max_examples // 10))
@given(nfst.cnfs(max_vars=5, max_clauses=10))
def test_default_cost_is_clauses(formula: nfst.Formula) -> None:
    assert minimal_cnf(formula.cnf) == minimal_cnf(formula.cnf, cost="clauses")


def test_progress_bar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    show_bars_at_once(monkeypatch, minimization)
    list(minimal_cnfs(2))
    assert "functions" in capsys.readouterr().err
    list(minimal_cnfs(2, progress=False))
    assert capsys.readouterr().err == ""


def test_fewest_literals_breaks_a_tie_between_fewest_clauses() -> None:
    # Some Cnfs of 5 Clauses for this function have 15 Lits, and the smallest have 14.
    target: Cnf = cnf(
        [
            [1, 2, 3, 4],
            [1, -2, 3, 4],
            [-1, -2, 3, 4],
            [1, 2, -3, 4],
            [-1, 2, -3, 4],
            [1, -2, -3, 4],
            [1, 2, 3, -4],
            [1, -2, -3, -4],
            [-1, -2, -3, -4],
        ]
    )
    smallest: Cnf = minimal_cnf(target, cost="clauses")
    assert size(smallest, "clauses") == (5, 14)
    assert oracle.equivalent(smallest, target)
