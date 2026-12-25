"""Benchmarks of the Cnf connectives in `normal_form.prop`, which can blow up in size."""

from functools import partial

import pytest
from instances import random_ksat_ints
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import Cnf, cnf
from normal_form.prop import cnf_and_cnf, cnf_or_cnf, neg_cnf


def _instance(num_clauses: int, seed: int) -> Cnf:
    return cnf(random_ksat_ints(8, num_clauses, seed=seed))


@pytest.mark.benchmark(group="cnf_and_cnf")
@pytest.mark.parametrize("m", [10, 100])
def test_cnf_and_cnf(benchmark: BenchmarkFixture, m: int) -> None:
    benchmark(cnf_and_cnf, _instance(m, 1), _instance(m, 2))


@pytest.mark.benchmark(group="cnf_or_cnf")
@pytest.mark.parametrize("m", [4, 8, 16])
def test_cnf_or_cnf(benchmark: BenchmarkFixture, m: int) -> None:
    benchmark(cnf_or_cnf, _instance(m, 1), _instance(m, 2))


@pytest.mark.benchmark(group="neg_cnf")
@pytest.mark.parametrize("m", [4, 6, 8])
def test_neg_cnf(benchmark: BenchmarkFixture, m: int) -> None:
    benchmark(neg_cnf, _instance(m, 1))


@pytest.mark.benchmark(group="neg_cnf: smallest")
@pytest.mark.parametrize("n", [8, 12])
def test_smallest_neg_cnf(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(partial(neg_cnf, smallest=True), cnf(random_ksat_ints(n, 8)))
