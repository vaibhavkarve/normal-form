"""Benchmarks of the SAT solvers side by side, and of DIMACS conversion."""

from collections.abc import Callable
from typing import TypeAlias

import pytest
from instances import random_3sat
from pysat.solvers import Minisat22
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import Assignment, Cnf
from normal_form.sat import (
    cnf_bruteforce_satcheck,
    cnf_from_dimacs,
    cnf_minisat_satcheck,
    cnf_pysat_satcheck,
    cnf_to_dimacs,
    cnf_z3_satcheck,
)
from normal_form.strategies import DimacsClauses, dimacs_clauses

Satchecker: TypeAlias = Callable[[Cnf], Assignment | bool]

# Brute force is exponential in the number of Variables, so it gets its own small
# sizes. The other solvers are compared on the same, larger instances.
BRUTEFORCE_SIZES: list[int] = [6, 8, 10, 14]
SOLVER_SIZES: list[int] = [20, 50, 100]
SOLVERS: dict[str, Satchecker] = {
    "pysat": cnf_pysat_satcheck,
    "minisat": cnf_minisat_satcheck,
    "z3": cnf_z3_satcheck,
}


@pytest.mark.benchmark(group="solver: bruteforce")
@pytest.mark.parametrize("n", BRUTEFORCE_SIZES)
def test_bruteforce(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(cnf_bruteforce_satcheck, random_3sat(n))


@pytest.mark.parametrize("n", SOLVER_SIZES)
@pytest.mark.parametrize("solver", SOLVERS)
def test_solver(benchmark: BenchmarkFixture, solver: str, n: int) -> None:
    benchmark.group = f"solver: {n} variables"
    benchmark(SOLVERS[solver], random_3sat(n))


@pytest.mark.parametrize("n", SOLVER_SIZES)
def test_pysat_directly(benchmark: BenchmarkFixture, n: int) -> None:
    # PySAT without normal-form, to show what `cnf_pysat_satcheck` adds on top.
    clauses: DimacsClauses = dimacs_clauses(random_3sat(n))

    def solve() -> list[int] | None:
        with Minisat22(bootstrap_with=clauses) as solver:
            return solver.get_model() if solver.solve() else None

    benchmark.group = f"solver: {n} variables"
    benchmark(solve)


@pytest.mark.benchmark(group="dimacs")
@pytest.mark.parametrize("n", [50, 200])
def test_cnf_to_dimacs(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(cnf_to_dimacs, random_3sat(n))


@pytest.mark.benchmark(group="dimacs")
@pytest.mark.parametrize("n", [50, 200])
def test_cnf_from_dimacs(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(cnf_from_dimacs, cnf_to_dimacs(random_3sat(n)))
