"""Benchmarks of finding unsatisfiable cores."""

import pytest
from instances import random_ksat_ints
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import cnf
from normal_form.sat import UnsatCnf


@pytest.mark.benchmark(group="unsat_core")
@pytest.mark.parametrize("n", [20, 50, 100])
def test_unsat_core(benchmark: BenchmarkFixture, n: int) -> None:
    # With 6 clauses per variable, these are all unsatisfiable.
    benchmark(UnsatCnf(cnf(random_ksat_ints(n, 6 * n))).unsat_core)


@pytest.mark.benchmark(group="unsat_core: smallest")
@pytest.mark.parametrize("n", [6, 10])
def test_smallest_unsat_core(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(UnsatCnf(cnf(random_ksat_ints(n, 8 * n))).unsat_core, smallest_core=True)
