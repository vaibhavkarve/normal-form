#! /usr/bin/env python3.8


from collections.abc import Callable
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from normal_form.cnf import (
    TRUE_CNF,
    Assignment,
    Bool,
    Cnf,
    assign,
    clause,
    cnf,
    lit,
    tauto_reduce,
)
from normal_form.sat import (
    cnf_bruteforce_satcheck,
    cnf_minisat_satcheck,
    cnf_pysat_satcheck,
    cnf_to_dimacs,
    cnf_variables,
    generate_assignments,
    minisat_executable,
    model_to_assignment,
)

Satchecker = Callable[[Cnf], Assignment | bool]
SATCHECKERS: list[Satchecker] = [
    cnf_bruteforce_satcheck,
    cnf_pysat_satcheck,
    cnf_minisat_satcheck,
]

# Cnfs on at most 5 Variables, small enough for the brute-force solver.
small_cnfs = st.frozensets(
    st.frozensets(
        st.one_of(
            st.integers(min_value=-5, max_value=5).filter(lambda x: x), st.sampled_from(Bool)
        ).map(lit),
        min_size=1,
        max_size=4,
    ).map(clause),
    min_size=1,
    max_size=8,
).map(cnf)


def test_generate_assignments() -> None:
    assert {1: Bool.TRUE} in list(generate_assignments(cnf([[1]])))
    assert {1: Bool.FALSE} in list(generate_assignments(cnf([[1]])))
    assert {1: Bool.TRUE} in list(generate_assignments(cnf([[-1]])))
    assert {1: Bool.FALSE} in list(generate_assignments(cnf([[-1]])))
    assert list(generate_assignments(cnf([[Bool.TRUE]]))) == [{}]
    assert list(generate_assignments(cnf([[Bool.FALSE]]))) == [{}]
    assert {1: Bool.TRUE, 2: Bool.TRUE} in list(generate_assignments(cnf([[1, -2]])))
    assert {1: Bool.TRUE, 2: Bool.FALSE} in list(generate_assignments(cnf([[1, -2]])))
    assert {1: Bool.FALSE, 2: Bool.TRUE} in list(generate_assignments(cnf([[1, -2]])))
    assert {1: Bool.FALSE, 2: Bool.FALSE} in list(generate_assignments(cnf([[1, -2]])))
    assert list(generate_assignments(cnf([[1, -1]]))) == [{}]
    assert list(generate_assignments(cnf([[1, -1]]))) == [{}]
    with pytest.raises(ValueError):
        list(generate_assignments(cnf([[]])))


@pytest.mark.parametrize("satchecker", SATCHECKERS)
def test_satcheck_examples(satchecker: Satchecker) -> None:
    # True only for a Cnf that reduces to TRUE.
    assert satchecker(cnf([[Bool.TRUE]])) is True
    assert satchecker(cnf([[1, -1]])) is True
    assert satchecker(cnf([[1, -1], [2, Bool.TRUE]])) is True
    assert satchecker(cnf([[Bool.FALSE]])) is False
    assert satchecker(cnf([[1]])) == {1: Bool.TRUE}
    assert satchecker(cnf([[-1]])) == {1: Bool.FALSE}
    assert satchecker(cnf([[1], [Bool.TRUE]])) == {1: Bool.TRUE}
    assert satchecker(cnf([[1], [Bool.FALSE]])) is False
    assert satchecker(cnf([[1, Bool.FALSE]])) == {1: Bool.TRUE}
    assert satchecker(cnf([[1, -2], [2]])) == {1: Bool.TRUE, 2: Bool.TRUE}
    # Variables that only occur in tautological Clauses are left out.
    assert satchecker(cnf([[1, -1], [-2]])) == {2: Bool.FALSE}
    # Solvers report every Variable up to the largest; only those in the Cnf are kept.
    assert satchecker(cnf([[5]])) == {5: Bool.TRUE}
    assert satchecker(cnf([[1], [-1]])) is False
    assert satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]])) is False
    assert satchecker(cnf([[1, 2], [-1, 2], [-2, 3], [-2, -3]])) is False
    assert satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, 3], [-2, -3]])) is False


@pytest.mark.parametrize("satchecker", SATCHECKERS)
@given(cnf_instance=small_cnfs)
@settings(max_examples=max(10, settings().max_examples // 2))
def test_satcheck_returns_satisfying_assignment(
    satchecker: Satchecker, cnf_instance: Cnf
) -> None:
    result = satchecker(cnf_instance)
    # All solvers agree on satisfiability, and the truth value of the result says it.
    assert bool(result) == bool(cnf_bruteforce_satcheck(cnf_instance))
    # True if and only if the Cnf reduces to TRUE.
    assert (result is True) == (tauto_reduce(cnf_instance) == TRUE_CNF)
    if not isinstance(result, bool):
        assert result
        assert assign(cnf_instance, result) == TRUE_CNF
        assert set(result) <= cnf_variables(cnf_instance)


@given(st.from_type(Cnf))
def test_pysat_and_minisat_agree(cnf_instance: Cnf) -> None:
    pysat_result = cnf_pysat_satcheck(cnf_instance)
    minisat_result = cnf_minisat_satcheck(cnf_instance)
    assert bool(pysat_result) == bool(minisat_result)
    assert (pysat_result is True) == (minisat_result is True)
    for result in (pysat_result, minisat_result):
        if not isinstance(result, bool):
            assert assign(cnf_instance, result) == TRUE_CNF


def test_model_to_assignment() -> None:
    assert model_to_assignment([1, -2, 3], frozenset({1, 2})) == {1: Bool.TRUE, 2: Bool.FALSE}
    assert model_to_assignment([], frozenset({1})) == {}


def test_cnf_variables() -> None:
    assert cnf_variables(cnf([[1, -2], [Bool.TRUE, 3]])) == {1, 2, 3}
    assert cnf_variables(cnf([[Bool.FALSE]])) == frozenset()


def test_cnf_to_dimacs() -> None:
    # Each clause is one line of space-separated literals ending in 0.
    assert sorted(cnf_to_dimacs(cnf([[1, -2]])).split()) == ["-2", "0", "1"]
    lines = cnf_to_dimacs(cnf([[1, 2], [-3]])).split("\n")
    assert sorted(sorted(line.split()) for line in lines) == [["-3", "0"], ["0", "1", "2"]]
    # Bool literals are reduced away first.
    assert cnf_to_dimacs(cnf([[1, Bool.FALSE]])) == "1 0"
    # A Cnf that reduces to TRUE is empty; one that reduces to FALSE is the empty clause.
    assert cnf_to_dimacs(cnf([[Bool.TRUE]])) == ""
    assert cnf_to_dimacs(cnf([[1, -1]])) == ""
    assert cnf_to_dimacs(cnf([[Bool.FALSE]])) == "0"
    assert cnf_to_dimacs(cnf([[1], [Bool.FALSE]])) == "0"


def test_minisat_executable() -> None:
    assert Path(minisat_executable()).name == "minisat"


def test_minisat_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("normal_form.sat.shutil.which", lambda _: None)
    with pytest.raises(FileNotFoundError, match="apt-get install minisat"):
        minisat_executable()
    with pytest.raises(FileNotFoundError):
        cnf_minisat_satcheck(cnf([[1, 2]]))
    # minisat is not needed for a Cnf that reduces to TRUE or FALSE.
    assert cnf_minisat_satcheck(cnf([[1, -1]])) is True
    assert cnf_minisat_satcheck(cnf([[Bool.FALSE]])) is False


def test_minisat_unexpected_exit_code(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_minisat = tmp_path / "minisat"
    fake_minisat.write_text("#!/bin/sh\necho 'ERROR! something broke' >&2\nexit 1\n")
    fake_minisat.chmod(0o755)
    monkeypatch.setattr("normal_form.sat.shutil.which", lambda _: str(fake_minisat))
    with pytest.raises(RuntimeError, match="exited with code 1.*something broke"):
        cnf_minisat_satcheck(cnf([[1, 2]]))
