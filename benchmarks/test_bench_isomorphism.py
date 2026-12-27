"""Benchmarks of canonical forms and enumeration in `normal_form.isomorphism`."""

import pytest
from instances import random_3sat
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form import isomorphism
from normal_form.cnf import Cnf


@pytest.mark.benchmark(group="canonical_form")
@pytest.mark.parametrize("n", [5, 10, 20])
def test_canonical_form(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(isomorphism.canonical_form, random_3sat(n))


@pytest.mark.benchmark(group="first_forms")
@pytest.mark.parametrize("n", [4, 5])
def test_first_forms(benchmark: BenchmarkFixture, n: int) -> None:
    instances: list[Cnf] = [random_3sat(n, seed=seed) for seed in range(100)]
    benchmark(lambda: list(isomorphism.first_forms(instances)))


@pytest.mark.benchmark(group="enumerate_cnfs")
def test_enumerate_first_forms(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: list(isomorphism.enumerate_first_forms(4, minimally_unsat=True)))


@pytest.mark.benchmark(group="enumerate_cnfs")
def test_enumerate_minimally_unsat(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: list(isomorphism.enumerate_cnfs(4, k=3, minimally_unsat=True)))


@pytest.mark.benchmark(group="enumerate_cnfs")
def test_enumerate_minimally_unsat_of_any_size(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: list(isomorphism.enumerate_cnfs(4, max_clauses=7, minimally_unsat=True)))
