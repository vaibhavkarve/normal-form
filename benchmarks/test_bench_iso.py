"""Benchmarks of canonical forms and enumeration in `normal_form.iso`."""

import pytest
from instances import random_3sat
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form import iso


@pytest.mark.benchmark(group="canonical_form")
@pytest.mark.parametrize("n", [5, 10, 20])
def test_canonical_form(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(iso.canonical_form, random_3sat(n))


@pytest.mark.benchmark(group="enumerate_cnfs")
def test_enumerate_minimally_unsat(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: list(iso.enumerate_cnfs(4, k=3, minimally_unsat=True)))
