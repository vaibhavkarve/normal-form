"""Benchmarks of `normal_form.interop.sympy`."""

import pytest
import sympy
from instances import random_ksat_ints
from pytest_benchmark.fixture import BenchmarkFixture
from sympy.logic.boolalg import Boolean

from normal_form.cnf import cnf
from normal_form.interop.sympy import from_sympy, to_sympy


@pytest.mark.benchmark(group="to_sympy: random 3-CNF")
@pytest.mark.parametrize("n", [50, 200])
def test_to_sympy(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(to_sympy, cnf(random_ksat_ints(n, 4 * n)))


@pytest.mark.benchmark(group="from_sympy: random 3-CNF")
@pytest.mark.parametrize("n", [50, 200])
def test_from_sympy_of_cnf(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(from_sympy, to_sympy(cnf(random_ksat_ints(n, 4 * n))))


@pytest.mark.benchmark(group="from_sympy: or of pairs")
@pytest.mark.parametrize("pairs", [4, 6])
def test_from_sympy_of_or_of_pairs(benchmark: BenchmarkFixture, pairs: int) -> None:
    names: tuple[sympy.Symbol, ...] = sympy.symbols(f"p:{2 * pairs}")
    expr: Boolean = sympy.Or(*map(sympy.And, names[::2], names[1::2]))
    benchmark(from_sympy, expr)
