import functools as ft
import importlib
import itertools as it
import math
import operator
import sys
from collections.abc import Callable, Iterator

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from normal_form import _orderly, isomorphism, oracle
from normal_form.cnf import Bool, Clause, Cnf, cnf, int_repr
from normal_form.sat import cnf_variables
from normal_form.tests.conftest import cnfs, lits_up_to, show_bars_at_once

small_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(3), max_clause_size=3, max_clauses=4)


def signed_permutations(names: list[int]) -> list[dict[int, int]]:
    """Every renaming of ``names`` among themselves, with every choice of flips."""
    return [
        {old: sign * new for old, new, sign in zip(names, image, signs, strict=True)}
        for image in it.permutations(names)
        for signs in it.product((1, -1), repeat=len(names))
    ]


renamings: st.SearchStrategy[dict[int, int]] = st.sampled_from(signed_permutations([1, 2, 3]))


def pure_cnfs_on(n_vars: int, sizes: set[int]) -> list[Cnf]:
    """Every Cnf on exactly ``n_vars`` Variables with Clauses of the given sizes."""
    literals: list[int] = [sign * v for v in range(1, n_vars + 1) for sign in (1, -1)]
    clauses: list[Clause] = [
        Clause(chosen)
        for size in sizes
        for chosen in it.combinations(literals, size)
        if len(set(map(abs, chosen))) == size
    ]
    return [
        candidate
        for count in range(1, len(clauses) + 1)
        for candidate in map(Cnf, it.combinations(clauses, count))
        if len(cnf_variables(candidate)) == n_vars
    ]


def is_minimally_unsat(cnf_instance: Cnf) -> bool:
    return not oracle.is_satisfiable(cnf_instance) and all(
        len(cnf_instance) == 1 or oracle.is_satisfiable(Cnf(cnf_instance - {clause}))
        for clause in cnf_instance
    )


# Canonical forms
# ===============
@given(small_cnfs, renamings)
def test_canonical_form_ignores_renaming(cnf_instance: Cnf, renaming: dict[int, int]) -> None:
    renamed: Cnf = oracle.rename_variables(cnf_instance, renaming)
    assert isomorphism.canonical_form(renamed) == isomorphism.canonical_form(cnf_instance)
    assert isomorphism.canonical_key(renamed) == isomorphism.canonical_key(cnf_instance)
    assert isomorphism.isomorphic(renamed, cnf_instance)
    assert isomorphism.automorphism_count(renamed) == isomorphism.automorphism_count(
        cnf_instance
    )


@given(st.from_type(Cnf))
def test_canonical_form_is_idempotent_and_compact(cnf_instance: Cnf) -> None:
    canonical: Cnf = isomorphism.canonical_form(cnf_instance)
    assert isomorphism.canonical_form(canonical) == canonical
    count: int = len(cnf_variables(cnf_instance))
    assert cnf_variables(canonical) == set(range(1, count + 1))
    for var in cnf_variables(canonical):
        positive: int = sum(var in clause for clause in canonical)
        assert positive >= sum(-var in clause for clause in canonical)


@given(small_cnfs, small_cnfs)
def test_isomorphic_agrees_with_trying_every_renaming(cnf1: Cnf, cnf2: Cnf) -> None:
    expected: bool = any(
        oracle.rename_variables(cnf1, renaming) == cnf2
        for renaming in signed_permutations([1, 2, 3])
    )
    # Renaming within {1, 2, 3} is enough, since both Cnfs only use those Variables.
    assert isomorphism.isomorphic(cnf1, cnf2) == expected
    assert (isomorphism.canonical_key(cnf1) == isomorphism.canonical_key(cnf2)) == expected


def test_canonical_form_separates_all_classes_on_two_variables() -> None:
    # Random pairs are rarely isomorphic or nearly so, so check every pair of a small set.
    everything: list[Cnf] = pure_cnfs_on(2, {1, 2})
    group: list[dict[int, int]] = signed_permutations([1, 2])
    orbits: set[frozenset[Cnf]] = {
        frozenset(oracle.rename_variables(f, renaming) for renaming in group)
        for f in everything
    }
    forms: list[set[Cnf]] = [set(map(isomorphism.canonical_form, orbit)) for orbit in orbits]
    assert all(len(form) == 1 for form in forms)
    assert all(form <= orbit for form, orbit in zip(forms, orbits, strict=True))


def test_canonical_key_is_readable_and_stable() -> None:
    assert isomorphism.canonical_key(cnf([[-5], [-7], [5, 7]])) == b"-2,-1,1 2"
    assert isomorphism.canonical_key(cnf([[Bool.TRUE, -4], [Bool.FALSE]])) == b"F,T 1"


def test_example_from_the_issue() -> None:
    a: Cnf = cnf([[1, 2], [-1, 3]])
    b: Cnf = cnf([[-3, 1], [2, -1]])
    assert isomorphism.isomorphic(a, b)
    assert not isomorphism.isomorphic(a, cnf([[1, 2], [1, 3]]))
    assert not isomorphism.isomorphic(a, cnf([[1, 2], [3]]))
    assert not isomorphism.isomorphic(cnf([[Bool.TRUE]]), cnf([[Bool.FALSE]]))


# Symmetries
# ==========
@given(small_cnfs)
def test_automorphisms_are_the_renamings_that_change_nothing(cnf_instance: Cnf) -> None:
    group: list[dict[int, int]] = signed_permutations(sorted(cnf_variables(cnf_instance)))
    expected: set[tuple[tuple[int, int], ...]] = {
        tuple(sorted(renaming.items()))
        for renaming in group
        if oracle.rename_variables(cnf_instance, renaming) == cnf_instance
    }
    symmetries: list[tuple[tuple[int, int], ...]] = [
        tuple(sorted(symmetry.items())) for symmetry in isomorphism.automorphisms(cnf_instance)
    ]
    assert len(symmetries) == len(expected) == isomorphism.automorphism_count(cnf_instance)
    assert set(symmetries) == expected


# Enumeration
# ===========
@pytest.mark.parametrize(
    ("n_vars", "k", "minimally_unsat"),
    [
        (1, None, False),
        (1, None, True),
        (2, None, False),
        (2, None, True),
        (3, 2, False),
        (3, 2, True),
        (3, 3, False),
        (3, 3, True),
    ],
)
def test_enumeration_agrees_with_listing_every_cnf(
    n_vars: int, k: int | None, minimally_unsat: bool
) -> None:
    sizes: set[int] = set(range(1, n_vars + 1)) if k is None else {k}
    everything: list[Cnf] = pure_cnfs_on(n_vars, sizes)
    expected: set[Cnf] = {
        isomorphism.canonical_form(f)
        for f in everything
        if not minimally_unsat or is_minimally_unsat(f)
    }
    found: list[Cnf] = list(
        isomorphism.enumerate_cnfs(n_vars, k=k, minimally_unsat=minimally_unsat)
    )
    assert len(found) == len(expected)
    assert set(found) == expected
    assert [len(f) for f in found] == sorted(len(f) for f in found)


def test_enumeration_counts_every_labeled_cnf_once() -> None:
    # By the orbit-stabilizer theorem, a class has 2^n n! / (number of symmetries) Cnfs.
    # Inclusion-exclusion counts the sets of m Clauses that use all of 3 Variables.
    found: list[Cnf] = list(isomorphism.enumerate_cnfs(3, max_clauses=4))
    for m in range(1, 5):
        labeled: int = sum(
            48 // isomorphism.automorphism_count(cnf_instance)
            for cnf_instance in found
            if len(cnf_instance) == m
        )
        assert labeled == sum(
            (-1) ** (3 - j) * math.comb(3, j) * math.comb(3**j - 1, m) for j in range(4)
        )


def test_minimally_unsatisfiable_cnfs_on_three_variables() -> None:
    found: list[Cnf] = list(isomorphism.enumerate_cnfs(3, minimally_unsat=True))
    assert all(map(is_minimally_unsat, found))
    assert len(set(map(isomorphism.canonical_key, found))) == len(found) == 39
    # A separate search over sets of falsified assignments, without canonical forms,
    # found 839 of these Cnfs on the Variables 1, 2 and 3.
    assert sum(48 // isomorphism.automorphism_count(f) for f in found) == 839


def test_max_clauses_cuts_the_list_short() -> None:
    everything: list[Cnf] = list(isomorphism.enumerate_cnfs(3, minimally_unsat=True))
    short: list[Cnf] = list(isomorphism.enumerate_cnfs(3, max_clauses=5, minimally_unsat=True))
    assert short == [f for f in everything if len(f) <= 5]


@settings(max_examples=max(10, settings().max_examples // 5))
@given(
    n_vars=st.integers(1, 3),
    k=st.none() | st.integers(1, 3),
    max_clause_size=st.integers(1, 4),
    minimally_unsat=st.booleans(),
)
def test_max_clause_size_drops_only_the_cnfs_with_longer_clauses(
    n_vars: int, k: int | None, max_clause_size: int, minimally_unsat: bool
) -> None:
    listed: Callable[..., Iterator[Cnf]] = ft.partial(
        isomorphism.enumerate_cnfs,
        n_vars,
        k=k,
        max_clauses=5,
        minimally_unsat=minimally_unsat,
    )
    assert list(listed(max_clause_size=max_clause_size)) == [
        f for f in listed() if all(len(clause) <= max_clause_size for clause in f)
    ]


def test_minimally_unsatisfiable_cnfs_with_at_most_three_literals() -> None:
    found: list[Cnf] = list(
        isomorphism.enumerate_cnfs(4, max_clause_size=3, minimally_unsat=True)
    )
    assert max(len(clause) for f in found for clause in f) == 3
    assert len(set(found)) == len(found) == 3759


def by_growing_levels(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make `enumerate_cnfs` behave as it does when the tables don't fit in memory."""
    monkeypatch.setattr(_orderly, "MAX_TABLE_BYTES", 0)


@settings(max_examples=max(10, settings().max_examples // 5))
@given(
    n_vars=st.integers(1, 3),
    k=st.none() | st.integers(1, 3),
    max_clause_size=st.none() | st.integers(1, 3),
    max_clauses=st.integers(1, 5),
    minimally_unsat=st.booleans(),
)
def test_both_searches_find_the_same_cnfs(
    n_vars: int,
    k: int | None,
    max_clause_size: int | None,
    max_clauses: int,
    minimally_unsat: bool,
) -> None:
    options: dict[str, int | bool | None] = {
        "k": k,
        "max_clause_size": max_clause_size,
        "max_clauses": max_clauses,
        "minimally_unsat": minimally_unsat,
    }
    orderly: list[Cnf] = list(isomorphism.enumerate_cnfs(n_vars, **options))
    with pytest.MonkeyPatch.context() as patch:
        by_growing_levels(patch)
        levels: list[Cnf] = list(isomorphism.enumerate_cnfs(n_vars, **options))
    assert len(orderly) == len(levels) == len(set(orderly))
    assert set(orderly) == set(levels)
    assert list(map(len, orderly)) == list(map(len, levels))


def test_minimally_unsatisfiable_cnfs_without_the_tables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    by_growing_levels(monkeypatch)
    assert len(list(isomorphism.enumerate_cnfs(3, minimally_unsat=True))) == 39


@pytest.mark.parametrize("minimally_unsat", [True, False])
def test_enumeration_is_the_same_in_several_processes(minimally_unsat: bool) -> None:
    listed: list[list[Cnf]] = [
        list(
            isomorphism.enumerate_cnfs(
                3, max_clauses=5, minimally_unsat=minimally_unsat, processes=processes
            )
        )
        for processes in (1, 3)
    ]
    assert listed[0] == listed[1]


def test_enumeration_with_clauses_longer_than_n_vars_is_empty() -> None:
    assert list(isomorphism.enumerate_cnfs(2, k=3)) == []
    assert list(isomorphism.enumerate_cnfs(2, k=3, minimally_unsat=True)) == []


@pytest.mark.parametrize(
    ("n_vars", "k", "max_clause_size", "max_clauses", "processes"),
    [
        (0, None, None, None, 1),
        (2, 0, None, None, 1),
        (2, None, 0, None, 1),
        (2, None, None, 0, 1),
        (2, None, None, None, 0),
    ],
)
def test_enumeration_refuses_limits_below_one(
    n_vars: int,
    k: int | None,
    max_clause_size: int | None,
    max_clauses: int | None,
    processes: int,
) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        isomorphism.enumerate_cnfs(
            n_vars,
            k=k,
            max_clause_size=max_clause_size,
            max_clauses=max_clauses,
            processes=processes,
        )


def test_enumeration_refuses_too_many_variables() -> None:
    with pytest.raises(oracle.TooManyVariablesError):
        isomorphism.enumerate_cnfs(oracle.MAX_VARIABLES + 1)


def test_import_without_canonaut_says_how_to_install(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "canonaut", None)
    monkeypatch.delitem(sys.modules, "normal_form.isomorphism")
    with pytest.raises(ImportError, match=r"normal-form\[isomorphism\]"):
        importlib.import_module("normal_form.isomorphism")


@pytest.mark.parametrize("progress", [True, False])
def test_enumeration_progress_bar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], progress: bool
) -> None:
    show_bars_at_once(monkeypatch, _orderly)
    listed: list[Cnf] = list(isomorphism.enumerate_cnfs(3, max_clauses=5, progress=progress))
    assert listed == list(isomorphism.enumerate_cnfs(3, max_clauses=5, progress=False))
    assert ("Searching Cnfs" in capsys.readouterr().err) is progress


@pytest.mark.parametrize("progress", [True, False])
def test_enumeration_progress_bar_without_the_tables(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], progress: bool
) -> None:
    by_growing_levels(monkeypatch)
    show_bars_at_once(monkeypatch, isomorphism)
    list(isomorphism.enumerate_cnfs(2, progress=progress))
    assert ("Clauses" in capsys.readouterr().err) is progress


def test_enumeration_options_are_keyword_only() -> None:
    with pytest.raises(TypeError, match="positional argument"):
        isomorphism.enumerate_cnfs(2, None, None, False, False)  # ty: ignore[too-many-positional-arguments]


def test_enumeration_shows_progress_by_default(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    show_bars_at_once(monkeypatch, _orderly)
    list(isomorphism.enumerate_cnfs(2))
    assert "Searching Cnfs" in capsys.readouterr().err


def every_renaming(cnf_instance: Cnf) -> list[Cnf]:
    """Rename and flip a Cnf onto the Variables 1 to n in every possible way."""
    variables: list[int] = sorted(cnf_variables(cnf_instance))
    return [
        oracle.rename_variables(
            cnf_instance,
            dict(zip(variables, map(operator.mul, order, signs), strict=True)),
        )
        for order in it.permutations(range(1, len(variables) + 1))
        for signs in it.product((1, -1), repeat=len(variables))
    ]


@given(cnfs(lits_up_to(4), max_clause_size=4, max_clauses=6))
def test_first_form_is_the_first_of_all_renamings(cnf_instance: Cnf) -> None:
    renamed: list[Cnf] = every_renaming(cnf_instance)
    first: Cnf = min(renamed, key=int_repr)
    assert isomorphism.first_form(cnf_instance) == (first, renamed.count(first))


@given(st.lists(cnfs(lits_up_to(4), max_clause_size=3, max_clauses=5), max_size=4))
def test_first_forms_is_first_form_of_each(cnf_instances: list[Cnf]) -> None:
    assert list(isomorphism.first_forms(cnf_instances)) == list(
        map(isomorphism.first_form, cnf_instances)
    )


@pytest.mark.parametrize("n_vars", [5, 6])
def test_first_form_counts_automorphisms_on_more_variables(n_vars: int) -> None:
    # A cycle of implications, which can be turned around and rotated.
    cycle: Cnf = cnf([-var, var % n_vars + 1] for var in range(1, n_vars + 1))
    first: Cnf
    count: int
    first, count = isomorphism.first_form(cycle)
    assert count == isomorphism.automorphism_count(cycle)
    assert isomorphism.isomorphic(first, cycle)


def test_first_form_refuses_too_many_variables() -> None:
    too_many: int = isomorphism.MAX_FIRST_FORM_VARIABLES + 1
    with pytest.raises(oracle.TooManyVariablesError):
        isomorphism.first_form(cnf([range(1, too_many + 1)]))


@settings(max_examples=max(10, settings().max_examples // 5))
@given(
    n_vars=st.integers(1, 3),
    k=st.none() | st.integers(1, 3),
    max_clause_size=st.none() | st.integers(1, 3),
    max_clauses=st.integers(1, 5),
    minimally_unsat=st.booleans(),
    tables_fit=st.booleans(),
)
def test_enumerate_first_forms_is_the_sorted_first_forms_of_enumerate_cnfs(
    n_vars: int,
    k: int | None,
    max_clause_size: int | None,
    max_clauses: int,
    minimally_unsat: bool,
    tables_fit: bool,
) -> None:
    options: dict[str, int | bool | None] = {
        "k": k,
        "max_clause_size": max_clause_size,
        "max_clauses": max_clauses,
        "minimally_unsat": minimally_unsat,
    }
    expected: list[tuple[Cnf, int]] = sorted(
        isomorphism.first_forms(isomorphism.enumerate_cnfs(n_vars, **options)),
        key=lambda pair: (len(pair[0]), int_repr(pair[0])),
    )
    with pytest.MonkeyPatch.context() as patch:
        if not tables_fit:
            by_growing_levels(patch)
        assert list(isomorphism.enumerate_first_forms(n_vars, **options)) == expected


def test_enumerate_first_forms_is_sorted_in_several_processes() -> None:
    found: list[tuple[Cnf, int]] = list(
        isomorphism.enumerate_first_forms(4, max_clauses=7, minimally_unsat=True)
    )
    assert found == sorted(found, key=lambda pair: (len(pair[0]), int_repr(pair[0])))
    assert found == list(
        isomorphism.enumerate_first_forms(4, max_clauses=7, minimally_unsat=True, processes=3)
    )


def test_enumerate_first_forms_refuses_limits_below_one() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        isomorphism.enumerate_first_forms(2, max_clauses=0)


def test_enumerate_first_forms_refuses_too_many_variables() -> None:
    with pytest.raises(oracle.TooManyVariablesError):
        isomorphism.enumerate_first_forms(isomorphism.MAX_FIRST_FORM_VARIABLES + 1)


def test_enumerate_first_forms_options_are_keyword_only() -> None:
    with pytest.raises(TypeError, match="positional argument"):
        isomorphism.enumerate_first_forms(2, None, None, None, False)  # ty: ignore[too-many-positional-arguments]
