"""Shared Hypothesis settings and strategies for the test suite."""

from hypothesis import settings
from hypothesis import strategies as st

from normal_form.cnf import Bool, Clause, Cnf, Lit, Variable, clause, cnf, lit, variable

# Hypothesis profiles. The default runs 100 examples per property. Pass
# `--hypothesis-profile=thorough` to try 50 times as many examples per property.
settings.register_profile("default", deadline=None)
settings.register_profile("thorough", deadline=None, max_examples=5_000)
settings.load_profile("default")

# `st.from_type` strategies for the package's types, shared by every test module.
st.register_type_strategy(Variable, st.integers(min_value=1, max_value=100).map(variable))
# `Lit` is the union `int | Bool`, not a class, so it gets a named strategy instead.
lit_strategy: st.SearchStrategy[Lit] = st.one_of(
    st.integers(min_value=-100, max_value=100).filter(lambda x: x), st.sampled_from(Bool)
).map(lit)
st.register_type_strategy(
    Clause, st.frozensets(lit_strategy, min_size=1, max_size=10).map(clause)
)
st.register_type_strategy(
    Cnf, st.frozensets(st.from_type(Clause), min_size=1, max_size=6).map(cnf)
)
