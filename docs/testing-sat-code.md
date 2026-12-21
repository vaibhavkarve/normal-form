# Testing SAT code

If you write a SAT solver, a CNF encoding, a preprocessor or any feature that calls a SAT
solver, you need test inputs **whose answer you already know**. Hand-written examples run out
fast, and random formulas don't come with an answer. normal-form gives you both halves:

- [`normal_form.strategies`](strategies.md): [Hypothesis](https://hypothesis.readthedocs.io)
  strategies that generate CNFs that are satisfiable by construction (with the planted model),
  unsatisfiable by construction, or plain random.
- [`normal_form.oracle`](oracle.md): exact checks with no solver inside them, such as
  `is_model`, brute-force `equivalent` and `equisatisfiable`, and metamorphic helpers that
  change a formula in a way whose effect on the answer is known.

When a test fails, Hypothesis shrinks the formula to a small one that still fails, so you get
a counterexample of a few clauses instead of a few hundred.

No other package on PyPI ships these. Generators like CNFgen make benchmark families, and
solvers like PySAT solve, but neither gives you random inputs with a known answer plus a
trusted way to check results.

The idea for this toolkit comes from David MacIver's June 2026 post on
[testing SAT solvers](https://drmaciver.com/2026/06/do-you-wanna-test-a-sat-solver-it-doesnt-have-to-be-a-sat-solver/#fnref-9), which describes the planted-solution technique for generating
satisfiable formulas and notes that, until now, it took hand-written generators.

## Install

```shell
pip install "normal-form[hypothesis]"
```

`oracle` works without Hypothesis; only `strategies` needs it.

## A solver to test

The examples on this page test a small wrapper around [PySAT](https://pysathq.github.io/)'s
MiniSat. It takes clauses as lists of DIMACS-style integers and returns a model as a list of
integers, or `None` if the formula is unsatisfiable. Replace it with your own solver.

```python
from collections.abc import Iterable, Sequence

from pysat.solvers import Minisat22


def solve(clauses: Iterable[Sequence[int]]) -> list[int] | None:
    with Minisat22(bootstrap_with=[list(row) for row in clauses]) as solver:
        return solver.get_model() if solver.solve() else None
```

## Known answers

Each strategy draws a `Formula`. Pass `f.clauses` (tuples of integers) to your solver, and
check its answer against `f.cnf` (the normal-form `Cnf`) with the oracle.

```python
from hypothesis import given

from normal_form import oracle
from normal_form import strategies as nfst


@given(nfst.satisfiable_cnfs(max_vars=12, max_clauses=40))
def test_solver_finds_a_model(f: nfst.Formula) -> None:
    model: list[int] | None = solve(f.clauses)
    assert model is not None
    assert oracle.is_model(f.cnf, model)


@given(nfst.unsatisfiable_cnfs(max_vars=12))
def test_solver_says_unsat(f: nfst.Formula) -> None:
    assert solve(f.clauses) is None
```

`satisfiable_cnfs` draws a random assignment first and then builds every clause so that the
assignment satisfies it. The assignment is in `f.model`. `unsatisfiable_cnfs` draws from
small families that are known to be unsatisfiable (complementary unit clauses, the pigeonhole
principle, and all 2<sup>k</sup> clauses over k variables), renames and negates their
variables at random, and adds extra clauses. Both stay correct as Hypothesis shrinks them.

## Differential testing

For formulas without a known answer, compare your solver with the brute-force oracle. It is
exact for up to 20 variables and takes a few milliseconds even at 20.

```python
@given(nfst.cnfs(max_vars=10, max_clauses=45))
def test_solver_agrees_with_brute_force(f: nfst.Formula) -> None:
    assert (solve(f.clauses) is not None) == oracle.is_satisfiable(f.cnf)
```

## Metamorphic testing

Some changes to a formula have a known effect on the answer. Shuffling the clauses changes
nothing; renaming variables or flipping their signs keeps the formula satisfiable or not.
These tests need no oracle at all, so they also work on formulas too large to brute-force.

```python
import random

from hypothesis import strategies as st

from normal_form.cnf import Cnf


@given(nfst.cnfs(max_vars=30, max_clauses=120), st.randoms())
def test_clause_order_does_not_matter(f: nfst.Formula, rng: random.Random) -> None:
    shuffled: list[list[int]] = oracle.shuffle_clauses(f.clauses, rng)
    assert (solve(shuffled) is None) == (solve(f.clauses) is None)


@given(nfst.cnfs(max_vars=30, max_clauses=120), st.permutations(range(1, 31)))
def test_renaming_does_not_matter(f: nfst.Formula, names: list[int]) -> None:
    renamed: Cnf = oracle.rename_variables(f.cnf, dict(enumerate(names, start=1)))
    assert (solve(nfst.dimacs_clauses(renamed)) is None) == (solve(f.clauses) is None)
```

## Testing a simplifier or an encoding

A function that rewrites a formula must keep its meaning. `oracle.equivalent` checks that two
formulas agree on every assignment, and `oracle.equisatisfiable` checks only that they are
both satisfiable or both not, which is the right check for an encoding that adds auxiliary
variables.

```python
from normal_form.cnf import tauto_reduce


@given(nfst.cnfs(max_vars=8, max_clauses=12))
def test_simplifier_keeps_the_meaning(f: nfst.Formula) -> None:
    assert oracle.equivalent(f.cnf, tauto_reduce(f.cnf))
```

This kind of test found a bug in normal-form's own `reduce_cnf`. The next section replays it.

## Reading a shrunk counterexample

`reduce_cnf` merges pairs of clauses that differ in the sign of one variable, such as
$(1 \vee 2)$ and $(1 \vee \neg 2)$, into the part they share, $(1)$. Before
[#156](https://github.com/vaibhavkarve/normal-form/issues/156) was fixed, its test for such a pair
came down to this: the clauses have the same variables, and exactly two literals are in one but
not the other.

```python
from normal_form.cnf import Clause, cnf


def variables(row: Clause) -> set[int]:
    return {abs(literal) for literal in row}


def merge_a_pair(x: Cnf) -> Cnf:
    for first in x:
        for second in x:
            same_variables: bool = variables(first) == variables(second)
            if same_variables and len(first ^ second) == 2 and first & second:
                return cnf([*(x - {first, second}), first & second])
    return x
```

That looks right, and it passes when the formulas come from `strategies.cnfs`, which never puts a
variable in a clause twice. So also test the inputs that your generator leaves out. Here is a
strategy whose clauses may hold both a literal and its negation. `find` returns the simplest input
that breaks a property, which is what a failing `@given` test would show you:

```pycon
>>> from hypothesis import find
>>> literals: st.SearchStrategy[int] = st.integers(1, 3).flatmap(
...     lambda v: st.sampled_from([v, -v])
... )
>>> clauses: st.SearchStrategy[frozenset[int]] = st.frozensets(literals, min_size=1, max_size=3)
>>> any_cnfs: st.SearchStrategy[Cnf] = st.lists(clauses, min_size=1, max_size=4).map(cnf)
>>> bad: Cnf = find(any_cnfs, lambda x: not oracle.equivalent(x, merge_a_pair(x)))
>>> print(bad)
Cnf({Clause({-2, 1, 2}), Clause({-1, 1, 2})})
>>> print(merge_a_pair(bad))
Cnf({Clause({1, 2})})

```

Read a counterexample by asking what is left once everything unneeded is gone. There are two
clauses and two variables, and each clause holds a variable *and* its negation. So each clause is
always true, and so is the CNF. But the merged clause $(1 \vee 2)$ is false when both variables
are. The two literals that differ, $\neg 2$ and $\neg 1$, belong to different variables, so the
clauses never were such a pair.

The fix was to drop clauses that are always true before merging:

```pycon
>>> from normal_form.cnf_simplify import reduce_cnf
>>> oracle.equivalent(bad, reduce_cnf(bad))
True

```

Once you have a counterexample, keep it. Add it to the test with Hypothesis's `@example`, so that
it is tried on every run.

## Testing a solver that reads DIMACS files

Many solvers are programs that read a file in the [DIMACS format](dimacs.md). Write the formula
with `cnf_to_dimacs`, run the program, and read the answer from its exit code, which by
convention is 10 for satisfiable and 20 for unsatisfiable. This tests the `minisat` program:

```python
import subprocess
import tempfile
from pathlib import Path

from hypothesis import settings

from normal_form.sat import cnf_to_dimacs


def solver_says_sat(x: Cnf) -> bool:
    with tempfile.TemporaryDirectory() as folder:
        path: Path = Path(folder) / "input.cnf"
        path.write_text(cnf_to_dimacs(x))
        code: int = subprocess.run(["minisat", str(path)], capture_output=True).returncode
    assert code in (10, 20), f"the solver stopped with exit code {code}"
    return code == 10


@settings(max_examples=50, deadline=None)
@given(nfst.satisfiable_cnfs())
def test_program_says_sat(f: nfst.Formula) -> None:
    assert solver_says_sat(f.cnf)


@settings(max_examples=50, deadline=None)
@given(nfst.unsatisfiable_cnfs())
def test_program_says_unsat(f: nfst.Formula) -> None:
    assert not solver_says_sat(f.cnf)
```

Starting a program takes much longer than calling a function, so this runs fewer examples and
turns off Hypothesis's time limit per example. `cnf_to_dimacs` drops redundant clauses, so your
program won't see them. To test it on the formula exactly as drawn, write the file from
`f.clauses` yourself.

## Using it with pytest

Hypothesis tests are ordinary pytest tests, so fixtures work as usual. Two things are worth
setting up.

**Share the solver, not its state.** A fixture runs once per test function, while `@given` calls
that function many times. Give the fixture the whole session, and have it return something that is
safe to reuse, such as a function. Hypothesis reports an error if you mix `@given` with a fixture
that is meant to be fresh for each test.

**Run more examples when you have time.** A Hypothesis profile is a named group of settings.

```python title="conftest.py"
from collections.abc import Callable, Iterable, Sequence

import pytest
from hypothesis import settings

from my_package import solve

settings.register_profile("thorough", max_examples=5000, deadline=None)


@pytest.fixture(scope="session")
def solver() -> Callable[[Iterable[Sequence[int]]], list[int] | None]:
    return solve
```

```python title="test_solver.py"
from collections.abc import Callable, Iterable, Sequence

from hypothesis import given

from normal_form import strategies as nfst


@given(f=nfst.unsatisfiable_cnfs())
def test_unsat(
    solver: Callable[[Iterable[Sequence[int]]], list[int] | None], f: nfst.Formula
) -> None:
    assert solver(f.clauses) is None
```

Then run the quick version while you work, and the thorough one overnight or before a release:

```shell
pytest
pytest --hypothesis-profile=thorough
```

## What's available

| Name | What it does |
| --- | --- |
| `strategies.satisfiable_cnfs` | Random CNFs satisfied by a planted model (`f.model`) |
| `strategies.unsatisfiable_cnfs` | CNFs from unsatisfiable families, renamed, negated and padded |
| `strategies.cnfs` | Plain random k-CNFs, no known answer |
| `strategies.pigeonhole`, `full_tree`, `complementary_units` | The unsatisfiable families as integer clauses |
| `strategies.dimacs_clauses` | A `Cnf` as tuples of integers, for passing to a solver |
| `oracle.is_model` | Does a model (dict or list of signed integers, possibly partial) satisfy the formula? |
| `oracle.is_satisfiable` | Brute-force satisfiability, up to 20 variables |
| `oracle.equivalent`, `oracle.equisatisfiable` | Brute-force comparison of two formulas, up to 20 variables in all |
| `oracle.rename_variables`, `flip_polarities`, `shuffle_clauses`, `add_clause` | Changes with a known effect on the answer |

The size limits of every strategy (`min_vars`, `max_vars`, `max_clauses`, `max_clause_size`
and so on) are on the [strategies](strategies.md) API page. The examples on this page, except
the two files under [Using it with pytest](#using-it-with-pytest), are run as tests, so they stay
correct.
