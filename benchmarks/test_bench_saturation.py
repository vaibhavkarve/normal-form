"""Benchmarks of checking whether a Cnf is minimally unsatisfiable, or saturated."""

from collections.abc import Callable

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from normal_form.cnf import Cnf, cnf
from normal_form.sat import is_minimally_unsat, is_saturated


def staircase(n: int) -> Cnf:
    """A saturated Cnf of ``n + 1`` Clauses, which makes the checks do all their work.

    It is `(1) ∧ (¬1 ∨ 2) ∧ (¬1 ∨ ¬2 ∨ 3) ∧ …`, ending with all ``n`` Variables negated.
    Each Clause is needed, so no check can stop early.
    """
    negated: list[int] = [-v for v in range(1, n + 1)]
    return cnf([[*negated[: v - 1], v] for v in range(1, n + 1)] + [negated])


@pytest.mark.benchmark(group="saturation")
@pytest.mark.parametrize("check", [is_minimally_unsat, is_saturated])
@pytest.mark.parametrize("n", [10, 50, 100])
def test_check(benchmark: BenchmarkFixture, check: Callable[[Cnf], bool], n: int) -> None:
    assert benchmark(check, staircase(n))
