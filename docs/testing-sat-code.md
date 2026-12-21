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

This kind of test found a bug in normal-form's own `reduce_cnf`: on clauses that hold both a
literal and its negation, it returned a formula that wasn't equivalent to its input
([#156](https://github.com/vaibhavkarve/normal-form/issues/156)).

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
and so on) are on the [strategies](strategies.md) API page. The examples on this page are run
as tests, so they stay correct.
