"""Benchmarks of `normal_form.minimization`."""

import itertools as it
import random

import pytest
from instances import random_ksat_ints
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import Cnf, cnf
from normal_form.minimization import minimal_cnf, minimal_cnfs


def random_function(n: int) -> Cnf:
    """A Cnf that is false on a random half of the assignments."""
    rng: random.Random = random.Random(0)
    signs: list[tuple[int, ...]] = list(it.product((1, -1), repeat=n))
    return cnf(
        [sign * var for var, sign in enumerate(row, start=1)]
        for row in rng.sample(signs, len(signs) // 2)
    )


@pytest.mark.benchmark(group="minimal_cnf: random function")
@pytest.mark.parametrize("n", [4, 6, 8])
def test_minimal_cnf_of_random_function(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(minimal_cnf, random_function(n))


@pytest.mark.benchmark(group="minimal_cnf: random 3-CNF")
@pytest.mark.parametrize("n", [8, 12])
def test_minimal_cnf_of_random_3cnf(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(minimal_cnf, cnf(random_ksat_ints(n, 2 * n)))


@pytest.mark.benchmark(group="minimal_cnfs")
def test_minimal_cnfs(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: list(minimal_cnfs(3, progress=False)))
