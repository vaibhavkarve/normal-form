import functools as ft
import itertools as it
import sys
from collections.abc import Callable
from dataclasses import FrozenInstanceError
from importlib.metadata import version
from pathlib import Path
from typing import TypeAlias

import pytest
import z3
from hypothesis import example, given, settings
from hypothesis import strategies as st
from pysat.solvers import NoSuchSolverError

import normal_form.sat
from normal_form import oracle
from normal_form.cnf import (
    TRUE_CNF,
    Bool,
    Clause,
    Cnf,
    assign,
    cnf,
    tauto_reduce,
)
from normal_form.sat import (
    SatCnf,
    SatResult,
    SolverInfo,
    UnsatCnf,
    _packaged_solver,
    _reduced_cnf_to_dimacs,
    cnf_bruteforce_satcheck,
    cnf_from_dimacs,
    cnf_from_dimacs_file,
    cnf_minisat_satcheck,
    cnf_pysat_satcheck,
    cnf_to_dimacs,
    cnf_variables,
    cnf_z3_satcheck,
    generate_assignments,
    is_minimally_unsat,
    is_saturated,
    minisat_executable,
    model_to_assignment,
)
from normal_form.tests.conftest import cnfs, lit_strategy, lits_up_to, show_bars_at_once

Satchecker: TypeAlias = Callable[[Cnf], SatResult]
SATCHECKERS: list[Satchecker] = [
    cnf_bruteforce_satcheck,
    cnf_pysat_satcheck,
    cnf_minisat_satcheck,
    cnf_z3_satcheck,
]

# Cnfs on at most 5 Variables, small enough for the brute-force solver.
small_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(5), max_clause_size=4, max_clauses=8)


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
    # Variables in increasing order, assignments in it.product order.
    assert [list(a.items()) for a in generate_assignments(cnf([[3, -1], [2]]))] == [
        [(1, b1), (2, b2), (3, b3)]
        for b1, b2, b3 in it.product([Bool.TRUE, Bool.FALSE], repeat=3)
    ]
    with pytest.raises(ValueError):
        list(generate_assignments(cnf([[]])))


@pytest.mark.parametrize("satchecker", SATCHECKERS)
def test_satcheck_examples(satchecker: Satchecker) -> None:
    # If every assignment works, the result still holds one, even without any Variables.
    assert satchecker(cnf([[Bool.TRUE]])) == SatCnf(cnf([[Bool.TRUE]]), {1: Bool.TRUE})
    assert satchecker(cnf([[1, -1]])) == SatCnf(cnf([[1, -1]]), {1: Bool.TRUE})
    assert satchecker(cnf([[1, -1], [-2, Bool.TRUE]])) == SatCnf(
        cnf([[1, -1], [-2, Bool.TRUE]]), {1: Bool.TRUE, 2: Bool.TRUE}
    )
    assert satchecker(cnf([[Bool.FALSE]])) == UnsatCnf(cnf([[Bool.FALSE]]))
    assert satchecker(cnf([[1]])) == SatCnf(cnf([[1]]), {1: Bool.TRUE})
    assert satchecker(cnf([[-1]])) == SatCnf(cnf([[-1]]), {1: Bool.FALSE})
    assert satchecker(cnf([[1], [Bool.TRUE]])) == SatCnf(
        cnf([[1], [Bool.TRUE]]), {1: Bool.TRUE}
    )
    assert satchecker(cnf([[1], [Bool.FALSE]])) == UnsatCnf(cnf([[1], [Bool.FALSE]]))
    assert satchecker(cnf([[1, Bool.FALSE]])) == SatCnf(cnf([[1, Bool.FALSE]]), {1: Bool.TRUE})
    assert satchecker(cnf([[1, -2], [2]])) == SatCnf(
        cnf([[1, -2], [2]]), {1: Bool.TRUE, 2: Bool.TRUE}
    )
    # Variables that only occur in tautological Clauses are left out.
    assert satchecker(cnf([[1, -1], [-2]])) == SatCnf(cnf([[1, -1], [-2]]), {2: Bool.FALSE})
    # Solvers report every Variable up to the largest; only those in the Cnf are kept.
    assert satchecker(cnf([[5]])) == SatCnf(cnf([[5]]), {5: Bool.TRUE})
    assert satchecker(cnf([[1], [-1]])) == UnsatCnf(cnf([[1], [-1]]))
    assert satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]])) == UnsatCnf(
        cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]])
    )
    assert satchecker(cnf([[1, 2], [-1, 2], [-2, 3], [-2, -3]])) == UnsatCnf(
        cnf([[1, 2], [-1, 2], [-2, 3], [-2, -3]])
    )
    assert satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, 3], [-2, -3]])) == UnsatCnf(
        cnf([[1, 2], [1, -2], [-1, 2], [-1, 3], [-2, -3]])
    )


@pytest.mark.parametrize("satchecker", SATCHECKERS)
@given(cnf_instance=small_cnfs)
@settings(max_examples=max(10, settings().max_examples // 2))
def test_satcheck_returns_satisfying_assignment(
    satchecker: Satchecker, cnf_instance: Cnf
) -> None:
    result: SatResult = satchecker(cnf_instance)
    # All solvers agree on satisfiability, and the truth value of the result says it.
    assert bool(result) == bool(cnf_bruteforce_satcheck(cnf_instance))
    if result:
        assert result.cnf == cnf_instance
        assert result.sat_assignment
        assert assign(cnf_instance, result.sat_assignment) == TRUE_CNF
        assert set(result.sat_assignment) <= (cnf_variables(cnf_instance) or {1})
    else:
        assert result == UnsatCnf(cnf_instance)


@given(st.from_type(Cnf))
def test_pysat_and_minisat_agree(cnf_instance: Cnf) -> None:
    pysat_result: SatResult = cnf_pysat_satcheck(cnf_instance)
    minisat_result: SatResult = cnf_minisat_satcheck(cnf_instance)
    assert bool(pysat_result) == bool(minisat_result)
    for result in (pysat_result, minisat_result):
        if result:
            assert assign(cnf_instance, result.sat_assignment) == TRUE_CNF


PYSAT_SOLVERS: list[str] = ["minisat22", "cadical195", "glucose4", "lingeling", "maplesat"]


@pytest.mark.parametrize("solver", PYSAT_SOLVERS)
@given(cnf_instance=small_cnfs)
@settings(max_examples=max(10, settings().max_examples // 5))
def test_pysat_solvers_agree(solver: str, cnf_instance: Cnf) -> None:
    result: SatResult = cnf_pysat_satcheck(cnf_instance, solver=solver)
    default_result: SatResult = cnf_pysat_satcheck(cnf_instance)
    assert bool(result) == bool(default_result)
    if result:
        assert assign(cnf_instance, result.sat_assignment) == TRUE_CNF
        assert set(result.sat_assignment) <= (cnf_variables(cnf_instance) or {1})


def test_pysat_unknown_solver() -> None:
    with pytest.raises(NoSuchSolverError):
        cnf_pysat_satcheck(cnf([[1]]), solver="no-such-solver")
    # A Cnf that reduces to TRUE or FALSE never reaches the solver.
    assert cnf_pysat_satcheck(cnf([[Bool.TRUE]]), solver="no-such-solver")
    assert cnf_pysat_satcheck(cnf([[Bool.FALSE]]), solver="no-such-solver") == UnsatCnf(
        cnf([[Bool.FALSE]])
    )


def test_results_have_a_truth_value() -> None:
    assert bool(SatCnf(cnf([[1, -1]]), {1: Bool.FALSE})) is True
    assert bool(UnsatCnf(cnf([[1], [-1]]))) is False


@pytest.mark.parametrize(
    ("satchecker", "name", "solver_version"),
    [
        (cnf_bruteforce_satcheck, "bruteforce", f"normal-form {version('normal-form')}"),
        (cnf_pysat_satcheck, "minisat22", f"python-sat {version('python-sat')}"),
        (
            ft.partial(cnf_pysat_satcheck, solver="cadical195"),
            "cadical195",
            f"python-sat {version('python-sat')}",
        ),
        (cnf_minisat_satcheck, "minisat", "minisat 2.2"),
        (cnf_z3_satcheck, "z3", f"z3-solver {version('z3-solver')}"),
    ],
)
def test_results_name_the_solver(
    satchecker: Satchecker, name: str, solver_version: str
) -> None:
    solver: SolverInfo = SolverInfo(name, solver_version)
    assert satchecker(cnf([[1]])).solver == solver
    assert satchecker(cnf([[1], [-1]])).solver == solver
    # Reducing these Cnfs is enough, so no solver runs.
    assert satchecker(cnf([[1, -1]])).solver is None
    assert satchecker(cnf([[Bool.FALSE]])).solver is None


def test_solver_of_a_package_that_is_not_installed() -> None:
    assert _packaged_solver("some-solver", "no-such-package") == SolverInfo(
        "some-solver", None
    )


def test_results_from_different_solvers_are_equal() -> None:
    for instance in (cnf([[1]]), cnf([[1], [-1]])):
        assert cnf_pysat_satcheck(instance) == cnf_z3_satcheck(instance)
    assert cnf_pysat_satcheck(cnf([[1]])) != cnf_pysat_satcheck(cnf([[1], [1, 2]]))


def test_results_cannot_be_changed() -> None:
    with pytest.raises(FrozenInstanceError):
        setattr(SatCnf(cnf([[1, -1]]), {1: Bool.TRUE}), "sat_assignment", {})  # noqa: B010
    with pytest.raises(FrozenInstanceError):
        setattr(UnsatCnf(cnf([[1], [-1]])), "cnf", TRUE_CNF)  # noqa: B010


def test_results_are_shown_in_a_fixed_order() -> None:
    result: SatResult = cnf_pysat_satcheck(cnf([[2], [Bool.FALSE, 1], [-2, 1], [-1]]))
    assert repr(result) == (
        "UnsatCnf(cnf=Cnf({Clause({Bool.FALSE, 1}), Clause({-2, 1}), Clause({-1}), "
        "Clause({2})}))"
    )
    assert (
        repr(SatCnf(cnf([[1, -1]]), {1: Bool.TRUE}))
        == "SatCnf(sat_assignment={1: <Bool.TRUE: 'T'>})"
    )


# Unsatisfiable cores
# ===================
def is_minimal_core(core: Cnf, cnf_instance: Cnf) -> bool:
    """Whether a core is part of a Cnf, unsatisfiable, and needs each of its Clauses."""
    return (
        core <= cnf_instance
        and not oracle.is_satisfiable(core)
        and all(len(core) == 1 or oracle.is_satisfiable(Cnf(core - {c})) for c in core)
    )


def smallest_core_size(cnf_instance: Cnf) -> int:
    """The size of the smallest unsatisfiable set of Clauses, by trying every set."""
    return next(
        size
        for size in it.count(1)
        for clauses in it.combinations(cnf_instance, size)
        if not oracle.is_satisfiable(Cnf(clauses))
    )


# Few Variables and many short Clauses, with TRUE and FALSE among the Lits, so that most of
# these Cnfs are unsatisfiable and have several cores.
unsat_cnfs: st.SearchStrategy[Cnf] = cnfs(
    st.one_of(lits_up_to(3), lits_up_to(3), lit_strategy), max_clause_size=3, max_clauses=9
).filter(lambda cnf_instance: not oracle.is_satisfiable(cnf_instance))


@given(unsat_cnfs)
def test_unsat_core_is_minimal(cnf_instance: Cnf) -> None:
    core: Cnf = UnsatCnf(cnf_instance).unsat_core()
    assert is_minimal_core(core, cnf_instance)
    # A minimal core is its own only core.
    assert UnsatCnf(core).unsat_core() == core
    assert UnsatCnf(core).unsat_core(smallest_core=True) == core


@given(unsat_cnfs)
@settings(max_examples=max(10, settings().max_examples // 2))
def test_smallest_core_is_the_smallest(cnf_instance: Cnf) -> None:
    core: Cnf = UnsatCnf(cnf_instance).unsat_core(smallest_core=True)
    assert is_minimal_core(core, cnf_instance)
    assert len(core) == smallest_core_size(cnf_instance)


@pytest.mark.parametrize("satchecker", SATCHECKERS)
@pytest.mark.parametrize("smallest_core", [False, True])
def test_every_solver_result_has_a_core(satchecker: Satchecker, smallest_core: bool) -> None:
    # The core holds Clauses of the original Cnf, though reducing it drops or changes them.
    unsat: Cnf = cnf(
        [[1, Bool.FALSE], [-1, 2], [-1, 2, 3], [-2], [4, -4], [5, Bool.TRUE], [6]]
    )
    result: SatResult = satchecker(unsat)
    assert not result
    core: Cnf = result.unsat_core(smallest_core=smallest_core)
    assert isinstance(core, Cnf)
    assert core == cnf([[1, Bool.FALSE], [-1, 2], [-2]])


def test_smallest_core_can_be_smaller() -> None:
    # Two cores: four Clauses about 1, 2 and 3, and two about 4.
    chain: list[list[int]] = [[1], [-1, 2], [-2, 3], [-3, -1], [4], [-4]]
    unsat: UnsatCnf = UnsatCnf(cnf(chain))
    assert unsat.unsat_core(smallest_core=True) == cnf([[4], [-4]])
    assert len(unsat.unsat_core()) in (2, 4)


def test_unsat_core_drops_clauses_that_the_solver_did_not_need() -> None:
    # MiniSat answers with all six Clauses, but five of them already conflict.
    unsat: Cnf = cnf([[-2, -3], [-1, -3], [1, 2, -3], [-1, -2, 3], [-1, 2], [1, 3]])
    assert len(UnsatCnf(unsat).unsat_core()) == 5


def test_smallest_core_is_keyword_only() -> None:
    with pytest.raises(TypeError):
        UnsatCnf(cnf([[1], [-1]])).unsat_core(True)  # ty: ignore[too-many-positional-arguments]


def test_a_core_of_one_clause() -> None:
    never: Cnf = cnf([[Bool.FALSE], [1], [Bool.TRUE]])
    for smallest_core in (False, True):
        assert UnsatCnf(never).unsat_core(smallest_core=smallest_core) == cnf([[Bool.FALSE]])


def test_model_to_assignment() -> None:
    assert model_to_assignment([1, -2, 3], frozenset({1, 2})) == {1: Bool.TRUE, 2: Bool.FALSE}
    assert model_to_assignment([], frozenset({1})) == {}


def test_cnf_variables() -> None:
    assert cnf_variables(cnf([[1, -2], [Bool.TRUE, 3]])) == {1, 2, 3}
    assert cnf_variables(cnf([[Bool.FALSE]])) == frozenset()


def test_cnf_to_dimacs() -> None:
    # A header line, then each clause on one line of space-separated literals ending in 0.
    assert cnf_to_dimacs(cnf([[1, -2]])).split("\n")[0] == "p cnf 2 1"
    assert sorted(cnf_to_dimacs(cnf([[1, -2]])).split("\n")[1].split()) == ["-2", "0", "1"]
    header: str
    lines: list[str]
    header, *lines = cnf_to_dimacs(cnf([[1, 2], [-3]])).split("\n")
    assert header == "p cnf 3 2"
    assert sorted(sorted(line.split()) for line in lines) == [["-3", "0"], ["0", "1", "2"]]
    # num_vars is the largest Variable, not the number of distinct Variables.
    assert cnf_to_dimacs(cnf([[7]])) == "p cnf 7 1\n7 0"
    # Bool literals are reduced away first.
    assert cnf_to_dimacs(cnf([[1, Bool.FALSE]])) == "p cnf 1 1\n1 0"
    # A Cnf that reduces to TRUE has no clauses; one that reduces to FALSE is the empty clause.
    assert cnf_to_dimacs(cnf([[Bool.TRUE]])) == "p cnf 0 0"
    assert cnf_to_dimacs(cnf([[1, -1]])) == "p cnf 0 0"
    assert cnf_to_dimacs(cnf([[Bool.FALSE]])) == "p cnf 0 1\n0"
    assert cnf_to_dimacs(cnf([[1], [Bool.FALSE]])) == "p cnf 0 1\n0"


@given(st.from_type(Cnf))
def test_cnf_dimacs_round_trip(cnf_instance: Cnf) -> None:
    assert cnf_from_dimacs(cnf_to_dimacs(cnf_instance)) == tauto_reduce(cnf_instance)


@given(st.from_type(Cnf))
def test_reduced_cnf_to_dimacs_matches_cnf_to_dimacs(cnf_instance: Cnf) -> None:
    # The solvers' helper skips the reduction but writes the same text.
    assert _reduced_cnf_to_dimacs(tauto_reduce(cnf_instance)) == cnf_to_dimacs(cnf_instance)


@given(st.from_type(Cnf))
def test_cnf_to_dimacs_header_matches_clauses(cnf_instance: Cnf) -> None:
    header: str
    lines: list[str]
    header, *lines = cnf_to_dimacs(cnf_instance).split("\n")
    num_vars: str
    num_clauses: str
    _, _, num_vars, num_clauses = header.split()
    assert int(num_clauses) == len(lines)
    values: list[int] = [int(token) for line in lines for token in line.split()]
    assert max(map(abs, values), default=0) == int(num_vars)


def test_cnf_from_dimacs() -> None:
    # SATLIB style: comments first, clauses spanning lines, and a trailing "%" section.
    satlib: str = """c This Formular is generated by mcnf
c
c    horn? no
p cnf 3  3
 1 -2 3 0
-1
 2 0 -3 0
c a comment between clauses
%
0
"""
    assert cnf_from_dimacs(satlib) == cnf([[1, -2, 3], [-1, 2], [-3]])
    # Several clauses on one line, and a clause that mixes a literal and its negation.
    assert cnf_from_dimacs("p cnf 2 2\n1 -1 0 2 0") == cnf([[1, -1], [2]])
    # Variables need not use every number up to num_vars.
    assert cnf_from_dimacs("p cnf 9 1\n4 0\n") == cnf([[4]])
    # No clauses is TRUE, the empty clause is FALSE.
    assert cnf_from_dimacs("p cnf 0 0") == TRUE_CNF
    assert cnf_from_dimacs("p cnf 5 0\n") == TRUE_CNF
    assert cnf_from_dimacs("p cnf 0 1\n0") == cnf([[Bool.FALSE]])
    assert cnf_from_dimacs("p cnf 1 2\n1 0\n0") == cnf([[1], [Bool.FALSE]])


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "header line"),
        ("c only a comment\n", "header line"),
        ("1 0\np cnf 1 1", "header line"),
        ("p cnf 1\n1 0", "header line"),
        ("p sat 1 1\n1 0", "header line"),
        ("p abc 1 1\n1 0", "header line"),
        ("p cnf 1 1 1\n1 0", "header line"),
        ("p cnf 1 1\n-1", "does not end with 0"),
        ("p cnf one 1\n1 0", "must be integers"),
        ("p cnf 1 -1\n", "nonnegative"),
        ("p cnf -1 0\n", "nonnegative"),
        ("p cnf 1 1\np cnf 1 1\n1 0", "more than one header"),
        ("p cnf 1 1\n1 x 0", "only integers"),
        ("p cnf 2 1\n1 2", "does not end with 0"),
        ("p cnf 1 1\n2 0", "Variable 2 exceeds num_vars = 1"),
        ("p cnf 1 1\n-2 0", "Variable 2 exceeds"),
        ("p cnf 1 2\n1 0", "says 2 Clauses but found 1"),
        ("p cnf 1 0\n1 0", "says 0 Clauses but found 1"),
    ],
)
def test_cnf_from_dimacs_malformed(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        cnf_from_dimacs(text)


def test_cnf_from_dimacs_file(tmp_path: Path) -> None:
    path: Path = tmp_path / "example.cnf"
    path.write_text("c example\np cnf 2 2\n1 2 0\n-1 0\n")
    assert cnf_from_dimacs_file(path) == cnf([[1, 2], [-1]])
    assert cnf_from_dimacs_file(str(path)) == cnf([[1, 2], [-1]])


def test_minisat_executable() -> None:
    assert Path(minisat_executable()).name == "minisat"


def test_minisat_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("normal_form.sat.shutil.which", lambda _: None)
    with pytest.raises(FileNotFoundError, match="apt-get install minisat"):
        minisat_executable()
    with pytest.raises(FileNotFoundError):
        cnf_minisat_satcheck(cnf([[1, 2]]))
    # minisat is not needed for a Cnf that reduces to TRUE or FALSE.
    assert cnf_minisat_satcheck(cnf([[1, -1]]))
    assert cnf_minisat_satcheck(cnf([[Bool.FALSE]])) == UnsatCnf(cnf([[Bool.FALSE]]))


def test_minisat_unexpected_exit_code(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_minisat: Path = tmp_path / "minisat"
    fake_minisat.write_text("#!/bin/sh\necho 'ERROR! something broke' >&2\nexit 1\n")
    fake_minisat.chmod(0o755)
    monkeypatch.setattr("normal_form.sat.shutil.which", lambda _: str(fake_minisat))
    with pytest.raises(RuntimeError, match="exited with code 1.*something broke"):
        cnf_minisat_satcheck(cnf([[1, 2]]))


@given(st.from_type(Cnf))
def test_z3_agrees_with_pysat(cnf_instance: Cnf) -> None:
    z3_result: SatResult = cnf_z3_satcheck(cnf_instance)
    pysat_result: SatResult = cnf_pysat_satcheck(cnf_instance)
    assert bool(z3_result) == bool(pysat_result)
    if z3_result:
        assert assign(cnf_instance, z3_result.sat_assignment) == TRUE_CNF
        assert set(z3_result.sat_assignment) <= (cnf_variables(cnf_instance) or {1})


def test_z3_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    # A None entry in sys.modules makes `import z3` raise ImportError.
    monkeypatch.setitem(sys.modules, "z3", None)
    with pytest.raises(ImportError, match=r'normal-form\[z3\]'):
        cnf_z3_satcheck(cnf([[1, 2]]))
    # z3 is not needed for a Cnf that reduces to TRUE or FALSE.
    assert cnf_z3_satcheck(cnf([[1, -1]]))
    assert cnf_z3_satcheck(cnf([[Bool.FALSE]])) == UnsatCnf(cnf([[Bool.FALSE]]))


def test_z3_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(z3.Solver, "check", lambda self, *assumptions: z3.unknown)
    monkeypatch.setattr(z3.Solver, "reason_unknown", lambda self: "timeout")
    with pytest.raises(RuntimeError, match="could not decide the Cnf: timeout"):
        cnf_z3_satcheck(cnf([[1, 2]]))


# 14 Variables give 2^14 assignments, more than one chunk of `_CHUNK`.
CHAIN: list[list[int]] = [[var, var + 1] for var in range(3, 14)]
WIDE_UNSAT: Cnf = cnf([[1, 2], [1, -2], [-1, 2], [-1, -2], *CHAIN])
WIDE_SAT: Cnf = cnf([[1, 2], *CHAIN])


@pytest.mark.parametrize("progress", [True, False])
def test_bruteforce_progress_bar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], progress: bool
) -> None:
    assert 1 << len(cnf_variables(WIDE_UNSAT)) > normal_form.sat._CHUNK
    show_bars_at_once(monkeypatch, normal_form.sat)
    assert not cnf_bruteforce_satcheck(WIDE_UNSAT, progress=progress)
    assert ("Brute force" in capsys.readouterr().err) is progress
    assert cnf_bruteforce_satcheck(WIDE_SAT, progress=progress)
    capsys.readouterr()
    # A search that fits in one chunk gets no bar.
    assert not cnf_bruteforce_satcheck(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]]))
    assert "Brute force" not in capsys.readouterr().err


@given(cnfs(lits_up_to(6), max_clause_size=3, max_clauses=6))
def test_bruteforce_progress_does_not_change_the_result(cnf_instance: Cnf) -> None:
    hidden: SatResult = cnf_bruteforce_satcheck(cnf_instance, progress=False)
    assert hidden == cnf_bruteforce_satcheck(cnf_instance)


def test_progress_is_keyword_only() -> None:
    with pytest.raises(TypeError, match="positional argument"):
        cnf_bruteforce_satcheck(cnf([[1]]), False)  # ty: ignore[too-many-positional-arguments]


# The units force one assignment. All-True is tried first, so most choices of ``values``
# are only reached after the first chunk of `_CHUNK` assignments.
@settings(max_examples=max(10, settings().max_examples // 10))
@given(st.lists(st.booleans(), min_size=13, max_size=13))
@example([False] * 13)
def test_bruteforce_finds_an_assignment_in_any_chunk(values: list[bool]) -> None:
    units: Cnf = cnf([[var if value else -var] for var, value in enumerate(values, start=1)])
    result: SatResult = cnf_bruteforce_satcheck(units, progress=False)
    assert isinstance(result, SatCnf)
    assert assign(units, result.sat_assignment) == TRUE_CNF


def test_bruteforce_shows_progress_by_default(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    show_bars_at_once(monkeypatch, normal_form.sat)
    assert not cnf_bruteforce_satcheck(WIDE_UNSAT)
    assert "Brute force" in capsys.readouterr().err


def test_solver_info_cannot_be_changed() -> None:
    with pytest.raises(FrozenInstanceError):
        setattr(SolverInfo("minisat22", None), "name", "z3")  # noqa: B010


# Codes below the SAT code, between it and the UNSAT code, and above both.
@pytest.mark.parametrize("code", [0, 15, 30])
def test_minisat_other_exit_codes_are_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int
) -> None:
    fake_minisat: Path = tmp_path / "minisat"
    fake_minisat.write_text(f"#!/bin/sh\nexit {code}\n")
    fake_minisat.chmod(0o755)
    monkeypatch.setattr("normal_form.sat.shutil.which", lambda _: str(fake_minisat))
    with pytest.raises(RuntimeError, match=f"exited with code {code},"):
        cnf_minisat_satcheck(cnf([[1, 2]]))


def test_cnf_from_dimacs_skips_blank_lines() -> None:
    assert cnf_from_dimacs("p cnf 2 2\n\n1 0\n   \n2 0\n") == cnf([[1], [2]])


def unsat_by_trial(cnf_instance: Cnf) -> bool:
    return not cnf_bruteforce_satcheck(cnf_instance, progress=False)


def minimal_by_definition(cnf_instance: Cnf) -> bool:
    """Delete each Clause in turn."""
    return unsat_by_trial(cnf_instance) and all(
        len(cnf_instance) == 1 or not unsat_by_trial(Cnf(cnf_instance - {deleted}))
        for deleted in cnf_instance
    )


def saturated_by_definition(cnf_instance: Cnf) -> bool:
    """Add to each Clause each literal of a Variable it lacks, a new Variable included."""
    variables: frozenset[int] = cnf_variables(cnf_instance)
    new: int = 1 + max(variables, default=0)
    return unsat_by_trial(cnf_instance) and not any(
        unsat_by_trial(Cnf((cnf_instance - {old}) | {Clause(old | {sign * added})}))
        for old in cnf_instance
        for added in (variables | {new}) - {abs(x) for x in old if isinstance(x, int)}
        for sign in (1, -1)
    )


# Each example compares with a definition that solves many Cnfs by trial and error.
@settings(deadline=None)
@given(x=cnfs(lits_up_to(3), max_clause_size=3, max_clauses=8))
@example(x=cnf([[1], [-1]]))
@example(x=cnf([[1], [-1, 2], [-1, -2]]))
@example(x=cnf([[1], [-1], [2]]))
@example(x=cnf([[Bool.FALSE]]))
@example(x=cnf([[Bool.TRUE], [Bool.FALSE]]))
def test_minimal_and_saturated_agree_with_their_definitions(x: Cnf) -> None:
    assert is_minimally_unsat(x) == minimal_by_definition(x)
    assert is_saturated(x) == saturated_by_definition(x)


@pytest.mark.parametrize(
    ("clauses", "minimal", "saturated"),
    [
        ([[1], [-1]], True, True),
        ([[1], [-1, 2], [-2]], True, False),
        ([[1], [-1, 2], [-1, -2]], True, True),
        ([[1], [-1], [2]], False, False),
        ([[1, 2], [-1]], False, False),
        ([[Bool.FALSE]], True, True),
    ],
)
def test_minimal_and_saturated_examples(
    clauses: list[list[int | Bool]], minimal: bool, saturated: bool
) -> None:
    assert is_minimally_unsat(cnf(clauses)) == minimal
    assert is_saturated(cnf(clauses)) == saturated
