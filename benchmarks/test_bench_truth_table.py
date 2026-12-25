"""Benchmarks of `normal_form.truth_table`, which grow as 2^n."""

import pytest
from instances import random_3sat
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.truth_table import TruthTable, cnf_from_truth_table, truth_table

SIZES: list[int] = [8, 12]


@pytest.mark.benchmark(group="truth_table")
@pytest.mark.parametrize("n", [*SIZES, 20])
def test_truth_table(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(truth_table, random_3sat(n))


@pytest.mark.benchmark(group="cnf_from_truth_table")
@pytest.mark.parametrize("n", SIZES)
def test_cnf_from_truth_table(benchmark: BenchmarkFixture, n: int) -> None:
    table: TruthTable = truth_table(random_3sat(n))
    benchmark(cnf_from_truth_table, table)
