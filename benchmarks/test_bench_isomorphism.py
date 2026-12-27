"""Benchmarks of canonical forms and enumeration in `normal_form.isomorphism`."""

import pytest
from instances import random_3sat
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form import isomorphism


@pytest.mark.benchmark(group="canonical_form")
@pytest.mark.parametrize("n", [5, 10, 20])
def test_canonical_form(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(isomorphism.canonical_form, random_3sat(n))


@pytest.mark.benchmark(group="enumerate_cnfs")
def test_enumerate_minimally_unsat(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: list(isomorphism.enumerate_cnfs(4, k=3, minimally_unsat=True)))


@pytest.mark.benchmark(group="enumerate_cnfs")
def test_enumerate_minimally_unsat_of_any_size(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: list(isomorphism.enumerate_cnfs(4, max_clauses=7, minimally_unsat=True)))
