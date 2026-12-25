"""Benchmarks of the Cnf connectives in `normal_form.prop` that stay linear in size."""

import pytest
from instances import random_ksat_ints
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import Cnf, cnf
from normal_form.prop import cnf_or_cnf_equisat, neg_cnf_equisat


def _instance(num_clauses: int, seed: int) -> Cnf:
    return cnf(random_ksat_ints(100, num_clauses, seed=seed))


@pytest.mark.benchmark(group="cnf_or_cnf_equisat")
@pytest.mark.parametrize("m", [16, 1000])
def test_cnf_or_cnf_equisat(benchmark: BenchmarkFixture, m: int) -> None:
    benchmark(cnf_or_cnf_equisat, _instance(m, 1), _instance(m, 2))


@pytest.mark.benchmark(group="neg_cnf_equisat")
@pytest.mark.parametrize("m", [8, 1000])
def test_neg_cnf_equisat(benchmark: BenchmarkFixture, m: int) -> None:
    benchmark(neg_cnf_equisat, _instance(m, 1))
