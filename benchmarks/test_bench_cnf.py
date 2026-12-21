"""Benchmarks of the constructors and reductions in `normal_form.cnf`."""

import pytest
from instances import random_3sat, random_ksat_ints

from normal_form.cnf import Bool, assign, clause, cnf, lit, tauto_reduce, variable
from normal_form.sat import cnf_variables

SIZES = [10, 50, 200]


@pytest.mark.benchmark(group="lit")
def test_lit(benchmark):
    benchmark(lambda: [lit(i) for i in range(-500, 501) if i])


@pytest.mark.benchmark(group="clause")
def test_clause(benchmark):
    benchmark(lambda: [clause(range(1, 11)) for _ in range(100)])


@pytest.mark.benchmark(group="cnf")
@pytest.mark.parametrize("n", SIZES)
def test_cnf(benchmark, n):
    raw = random_ksat_ints(n, round(4.26 * n))
    benchmark(cnf, raw)


@pytest.mark.benchmark(group="tauto_reduce")
@pytest.mark.parametrize("n", SIZES)
def test_tauto_reduce(benchmark, n):
    benchmark(tauto_reduce, random_3sat(n))


@pytest.mark.benchmark(group="assign")
@pytest.mark.parametrize("n", SIZES)
def test_assign_half(benchmark, n):
    """Assign the first half of the Variables, as one step of a search would."""
    instance = random_3sat(n)
    assignment = {
        variable(v): Bool.TRUE if v % 2 else Bool.FALSE for v in range(1, n // 2 + 1)
    }
    benchmark(assign, instance, assignment)


@pytest.mark.benchmark(group="cnf_variables")
@pytest.mark.parametrize("n", SIZES)
def test_cnf_variables(benchmark, n):
    benchmark(cnf_variables, random_3sat(n))
