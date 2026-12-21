"""Benchmarks of the SAT solvers side by side, and of DIMACS conversion."""

from collections.abc import Callable

import pytest
from instances import random_3sat

from normal_form.cnf import Assignment, Cnf
from normal_form.sat import (
    cnf_bruteforce_satcheck,
    cnf_from_dimacs,
    cnf_minisat_satcheck,
    cnf_pysat_satcheck,
    cnf_to_dimacs,
)

Satchecker = Callable[[Cnf], Assignment | bool]

# Brute force is exponential in the number of Variables (#115), so it gets its own
# small sizes. The other solvers are compared on the same, larger instances.
BRUTEFORCE_SIZES = [6, 8, 10]
SOLVER_SIZES = [20, 50, 100]
SOLVERS: dict[str, Satchecker] = {
    "pysat": cnf_pysat_satcheck,
    "minisat": cnf_minisat_satcheck,
}


@pytest.mark.benchmark(group="solver: bruteforce")
@pytest.mark.parametrize("n", BRUTEFORCE_SIZES)
def test_bruteforce(benchmark, n):
    benchmark(cnf_bruteforce_satcheck, random_3sat(n))


@pytest.mark.parametrize("n", SOLVER_SIZES)
@pytest.mark.parametrize("solver", SOLVERS)
def test_solver(benchmark, solver, n):
    benchmark.group = f"solver: {n} variables"
    benchmark(SOLVERS[solver], random_3sat(n))


@pytest.mark.benchmark(group="dimacs")
@pytest.mark.parametrize("n", [50, 200])
def test_cnf_to_dimacs(benchmark, n):
    benchmark(cnf_to_dimacs, random_3sat(n))


@pytest.mark.benchmark(group="dimacs")
@pytest.mark.parametrize("n", [50, 200])
def test_cnf_from_dimacs(benchmark, n):
    benchmark(cnf_from_dimacs, cnf_to_dimacs(random_3sat(n)))
