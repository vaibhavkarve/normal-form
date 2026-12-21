"""Benchmarks of the constructors and reductions in `normal_form.cnf`."""

from collections.abc import Mapping

import pytest
from instances import random_3sat, random_ksat_ints
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import (
    Assignment,
    Bool,
    Cnf,
    assign,
    clause,
    cnf,
    lit,
    tauto_reduce,
    variable,
)
from normal_form.sat import cnf_pysat_satcheck, cnf_variables

SIZES: list[int] = [10, 50, 200]


@pytest.mark.benchmark(group="lit")
def test_lit(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: [lit(i) for i in range(-500, 501) if i])


@pytest.mark.benchmark(group="clause")
def test_clause(benchmark: BenchmarkFixture) -> None:
    benchmark(lambda: [clause(range(1, 11)) for _ in range(100)])


@pytest.mark.benchmark(group="cnf")
@pytest.mark.parametrize("n", SIZES)
def test_cnf(benchmark: BenchmarkFixture, n: int) -> None:
    raw: list[list[int]] = random_ksat_ints(n, round(4.26 * n))
    benchmark(cnf, raw)


@pytest.mark.benchmark(group="tauto_reduce")
@pytest.mark.parametrize("n", SIZES)
def test_tauto_reduce(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(tauto_reduce, random_3sat(n))


@pytest.mark.benchmark(group="tauto_reduce")
@pytest.mark.parametrize("n", SIZES)
def test_tauto_reduce_reduced(benchmark: BenchmarkFixture, n: int) -> None:
    """Reduce a Cnf that is already reduced, as the solvers and `cnf_to_dimacs` do."""
    benchmark(tauto_reduce, tauto_reduce(random_3sat(n)))


@pytest.mark.benchmark(group="assign")
@pytest.mark.parametrize("n", SIZES)
def test_assign_half(benchmark: BenchmarkFixture, n: int) -> None:
    """Assign the first half of the Variables, as one step of a search would."""
    instance: Cnf = random_3sat(n)
    assignment: Assignment = {
        variable(v): Bool.TRUE if v % 2 else Bool.FALSE for v in range(1, n // 2 + 1)
    }
    benchmark(assign, instance, assignment)


@pytest.mark.benchmark(group="assign")
@pytest.mark.parametrize("n", SIZES)
def test_assign_half_of_model(benchmark: BenchmarkFixture, n: int) -> None:
    """Assign half of a satisfying assignment, so that no Clause becomes FALSE.

    `test_assign_half` usually makes some Clause FALSE, and `assign` can stop there.
    Here every Clause is visited and the result is reduced.
    """
    instance: Cnf = random_3sat(n)
    model: Assignment | bool = cnf_pysat_satcheck(instance)
    assert isinstance(model, Mapping)
    assignment: Assignment = {
        variable_instance: model[variable_instance]
        for variable_instance in sorted(model)[: n // 2]
    }
    benchmark(assign, instance, assignment)


@pytest.mark.benchmark(group="cnf_variables")
@pytest.mark.parametrize("n", SIZES)
def test_cnf_variables(benchmark: BenchmarkFixture, n: int) -> None:
    benchmark(cnf_variables, random_3sat(n))
