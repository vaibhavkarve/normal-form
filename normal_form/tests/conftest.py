"""Shared Hypothesis settings and strategies for the test suite."""

from collections.abc import Callable
from types import ModuleType

import pytest
from hypothesis import settings
from hypothesis import strategies as st

from normal_form.cnf import Bool, Clause, Cnf, Lit, Variable, clause, cnf, variable

# Hypothesis profiles. The default runs 100 examples per property. Pass
# `--hypothesis-profile=thorough` to try 50 times as many examples per property.
settings.register_profile("default", deadline=None)
settings.register_profile("thorough", deadline=None, max_examples=5_000)
settings.load_profile("default")

# `st.from_type` strategies for the package's types, shared by every test module.
st.register_type_strategy(Variable, st.integers(min_value=1, max_value=100).map(variable))


def lits_up_to(max_variable: int, *, bools: bool = True) -> st.SearchStrategy[Lit]:
    """Lits over Variables 1 to ``max_variable``, and TRUE and FALSE if ``bools``."""
    ints: st.SearchStrategy[int] = st.integers(-max_variable, max_variable).filter(bool)
    return st.one_of(ints, st.sampled_from(Bool)) if bools else ints


def cnfs(
    literals: st.SearchStrategy[Lit], max_clause_size: int, max_clauses: int
) -> st.SearchStrategy[Cnf]:
    """Cnfs of up to ``max_clauses`` Clauses, each of up to ``max_clause_size`` Lits."""
    return st.frozensets(
        st.frozensets(literals, min_size=1, max_size=max_clause_size).map(clause),
        min_size=1,
        max_size=max_clauses,
    ).map(cnf)


# `Lit` is the union `int | Bool`, not a class, so it gets a named strategy instead.
lit_strategy: st.SearchStrategy[Lit] = lits_up_to(100)
st.register_type_strategy(
    Clause, st.frozensets(lit_strategy, min_size=1, max_size=10).map(clause)
)
st.register_type_strategy(Cnf, cnfs(lit_strategy, max_clause_size=10, max_clauses=6))


def show_bars_at_once(monkeypatch: pytest.MonkeyPatch, module: ModuleType) -> None:
    """Make a module's tqdm progress bars appear at once, instead of after their delay."""
    real_tqdm: Callable[..., object] = module.tqdm

    def tqdm_without_delay(*args: object, **kwargs: object) -> object:
        return real_tqdm(*args, **{**kwargs, "delay": 0})

    monkeypatch.setattr(module, "tqdm", tqdm_without_delay)
