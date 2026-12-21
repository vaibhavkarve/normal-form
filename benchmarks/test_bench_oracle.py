"""Benchmarks of the brute-force checks in `normal_form.oracle`, which grow as 2^n."""

import pytest
from instances import random_3sat
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form import oracle
from normal_form.cnf import Cnf

SIZES: list[int] = [10, 15, 20]


@pytest.mark.benchmark(group="oracle_is_satisfiable")
@pytest.mark.parametrize("n", SIZES)
def test_is_satisfiable(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(oracle.is_satisfiable, random_3sat(n))


@pytest.mark.benchmark(group="oracle_equivalent")
@pytest.mark.parametrize("n", SIZES)
def test_equivalent(benchmark: BenchmarkFixture, n: int) -> None:
    cnf_instance: Cnf = random_3sat(n)
    benchmark(oracle.equivalent, cnf_instance, cnf_instance)
