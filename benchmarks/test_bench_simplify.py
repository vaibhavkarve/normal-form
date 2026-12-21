"""Benchmarks of `normal_form.cnf_simplify` and `tautologically_reduce_cnf` (#116, #117)."""

import pytest
from instances import random_3sat
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import tautologically_reduce_cnf
from normal_form.cnf_simplify import reduce_cnf, reduce_distance_one_clauses

SIZES: list[int] = [10, 25, 50]


@pytest.mark.benchmark(group="tautologically_reduce_cnf")
@pytest.mark.parametrize("n", SIZES)
def test_tautologically_reduce_cnf(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(tautologically_reduce_cnf, random_3sat(n))


@pytest.mark.benchmark(group="reduce_distance_one_clauses")
@pytest.mark.parametrize("n", SIZES)
def test_reduce_distance_one_clauses(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(reduce_distance_one_clauses, random_3sat(n))


@pytest.mark.benchmark(group="reduce_cnf")
@pytest.mark.parametrize("n", SIZES)
def test_reduce_cnf(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(reduce_cnf, random_3sat(n))
