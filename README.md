<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/brand/banner-dark.svg">
    <img src="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/brand/banner-light.svg" width="720" alt="normal-form: Conjunctive normal form and SAT in Python">
  </picture>
</h1>

<!-- --8<-- [start:docs] -->
<p>
  <a href="https://pypi.org/project/normal-form/"><img src="https://img.shields.io/pypi/v/normal-form?color=2a9d8f" alt="PyPI version"></a>
  <a href="https://pypi.org/project/normal-form/"><img src="https://img.shields.io/pypi/pyversions/normal-form" alt="Supported Python versions"></a>
  <a href="https://github.com/vaibhavkarve/normal-form/actions/workflows/ci.yml"><img src="https://github.com/vaibhavkarve/normal-form/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
  <a href="https://github.com/vaibhavkarve/normal-form/actions/workflows/ci.yml"><img src="https://img.shields.io/badge/coverage-100%25-2a9d8f" alt="Test coverage: 100%"></a>
  <a href="https://vaibhavkarve.github.io/normal-form/"><img src="https://img.shields.io/badge/docs-mkdocs-3a7bd5" alt="Documentation"></a>
  <a href="https://github.com/vaibhavkarve/normal-form/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-6c5ce7" alt="License: GPL-3.0-or-later"></a>
  <br>
  <a href="https://peps.python.org/pep-0561/"><img src="https://img.shields.io/badge/types-typed-2a9d8f" alt="Typed (PEP 561)"></a>
  <a href="https://github.com/astral-sh/ty"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json" alt="Checked with ty"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Linted with Ruff"></a>
  <a href="https://github.com/astral-sh/uv"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="Managed with uv"></a>
  <a href="https://0rwx.com/"><img src="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/ai-w.png" width="20" height="20" alt="AI:W, AI collaboration"></a>
</p>

<div align="center">
<table>
  <tr>
    <td align="center" width="96">
      <a href="https://0rwx.com/"><img src="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/ai-w.png" width="80" height="80" alt="AI:W, AI collaboration"></a>
    </td>
    <td>
      <b>Written by a human, now maintained with AI.</b><br>
      The original library was written by hand. Every new feature and idea is still chosen and shaped by a person.<br>
      AI now writes most new code, and a person reviews every line before it is merged.
    </td>
  </tr>
</table>
</div>

This Python package is brought to you by [Vaibhav Karve](https://vaibhavkarve.github.io) and
[Anil N. Hirani](https://faculty.math.illinois.edu/~hirani/), Department of Mathematics,
University of Illinois at Urbana-Champaign.

`normal-form` recognizes variables, literals, clauses, and CNFs. The package implements an
interface to easily construct CNFs and SAT-check them via third-party libraries
[MiniSat](http://minisat.se/), [PySAT](https://pysathq.github.io/) and, optionally,
[z3](https://github.com/Z3Prover/z3).

**Test your SAT code with it.** If you write a SAT solver, a CNF encoding or a feature built
on a SAT solver, `normal-form` generates random test formulas whose answer is known in
advance, as [Hypothesis](https://hypothesis.readthedocs.io) strategies, and checks your
results exactly. See [Test your SAT code](#test-your-sat-code) below and the
[Testing SAT code guide](https://vaibhavkarve.github.io/normal-form/testing-sat-code/).

This package supports Python 3.11 and newer, and is publicly available under the
[GNU General Public License, version 3 or (at your option) any later version](https://github.com/vaibhavkarve/normal-form/blob/main/LICENSE)
(GPL-3.0-or-later). It is
released on the [Python Packaging Index](https://pypi.org/project/normal-form/) as an
open-source scientific package. We wrote it in a functional style with docstrings and
property-based tests, with the goal of reproducible computational research.

## Installation and usage

To get started on using this package,

1. Install Python 3.11 or higher.
2. `python3 -m pip install normal-form`
3. Use it in a Python script (or interactive REPL) as follows.

   ```python
   from normal_form import cnf
   from normal_form import sat

   # This is the CNF (a ∨ b ∨ ¬c) ∧ (¬b ∨ c ∨ ¬d) ∧ (¬a ∨ d).
   x1: cnf.Cnf = cnf.cnf([[1, 2, -3], [-2, 3, -4], [-1, 4]])

   result: sat.SatResult = sat.cnf_pysat_satcheck(x1)
   if result:
       print(result.sat_assignment)  # prints an assignment, such as {1: <Bool.FALSE: 'F'>, ...}

   # The result for an unsatisfiable CNF counts as false. It can say which clauses conflict.
   unsat: sat.SatResult = sat.cnf_pysat_satcheck(cnf.cnf([[1], [-1], [2, 3]]))
   if not unsat:
       print(unsat.unsat_core())  # prints: Cnf({Clause({-1}), Clause({1})})
   ```

To see a result, draw it with `plotting.plot_matrix`. This continues the example above:

```python
from normal_form.plotting import plot_matrix

plot_matrix(x1, result).savefig("satisfiable.svg")
plot_matrix(unsat.cnf, unsat).savefig("unsatisfiable.svg")
```

<!-- --8<-- [end:docs] -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/figures/readme-satisfiable-dark.svg">
    <img src="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/figures/readme-satisfiable.svg" width="270" alt="A grid with a row for each of the three clauses. The variables a, b, c and d are false, and every clause is true.">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/figures/readme-unsatisfiable-dark.svg">
    <img src="https://github.com/vaibhavkarve/normal-form/raw/main/docs/assets/figures/readme-unsatisfiable.svg" width="383" alt="A grid with a row for each of the three clauses. The clauses a and not a are highlighted, because they conflict.">
  </picture>
</p>

<!-- --8<-- [start:docs-after-plots] -->
Each row is one clause, and each column is one variable. A plus marks a variable, and a minus
marks its negation. In the first plot, true literals are green and false ones are red. In the
second, the highlighted clauses can't all be true. [Plotting CNFs](https://vaibhavkarve.github.io/normal-form/plots/)
shows more.

`sat.cnf_minisat_satcheck` also needs the `minisat` executable on your `PATH` (for example,
`sudo apt-get install minisat` or `brew install minisat`).
`sat.cnf_z3_satcheck` needs the optional z3 solver:
`python3 -m pip install "normal-form[z3]"`.
`normal_form.isomorphism` needs the optional canonaut package:
`python3 -m pip install "normal-form[isomorphism]"`.
`normal_form.plotting` needs the optional matplotlib package:
`python3 -m pip install "normal-form[plot]"`.
`normal_form.interop.sympy` needs the optional SymPy package:
`python3 -m pip install "normal-form[sympy]"`.

## Documentation

- [User guide](https://vaibhavkarve.github.io/normal-form/user-guide/): install, build, simplify
  and solve CNFs.
- [Solved examples](https://vaibhavkarve.github.io/normal-form/examples/): five small problems
  worked from start to finish.
- [Step-by-step explanations](https://vaibhavkarve.github.io/normal-form/explanations/): print the
  steps to a result with `steps=True`, for teaching or debugging.
- [Plotting CNFs](https://vaibhavkarve.github.io/normal-form/plots/): draw a CNF, what an assignment does to it, or why
  it is unsatisfiable.
- [Testing SAT code](https://vaibhavkarve.github.io/normal-form/testing-sat-code/): random
  formulas with known answers, and exact checks.
- [Using SymPy](https://vaibhavkarve.github.io/normal-form/using-sympy/): turn SymPy formulas into
  CNFs, and back.
- [Theory](https://vaibhavkarve.github.io/normal-form/theory/): what the simplifications do, why
  they are safe, and the terminology.
- [Counting CNFs](https://vaibhavkarve.github.io/normal-form/counting/): how many CNFs there are on
  a few variables, and how many are satisfiable, with proofs.
- [Smallest CNFs](https://vaibhavkarve.github.io/normal-form/smallest-cnfs/): how to find a
  smallest CNF equivalent to yours, and how close the simplifiers get.
- [The DIMACS format](https://vaibhavkarve.github.io/normal-form/dimacs/): the usual text format for CNFs, line by line.
- [Benchmarks](https://vaibhavkarve.github.io/normal-form/benchmarks/): how long each function takes.
- [Why normal-form?](https://vaibhavkarve.github.io/normal-form/why/): when to use it, and when to
  use something else.
- [Background](https://vaibhavkarve.github.io/normal-form/background/): how the package grew out of research on graph satisfiability.

## Test your SAT code

Code that solves, encodes or calls SAT needs test inputs with a known answer. Hand-written
examples run out fast, and random formulas come with no answer. `normal-form` gives you both:

- `normal_form.strategies`: Hypothesis strategies for formulas that are **satisfiable by
  construction** (with the planted model), **unsatisfiable by construction** (pigeonhole and
  other known families, randomly renamed and padded), or plain random.
- `normal_form.oracle`: exact checks with no solver inside, such as `is_model`, brute-force
  `equivalent` and `equisatisfiable` (up to 20 variables, in milliseconds), and metamorphic
  helpers (`rename_variables`, `flip_polarities`, `shuffle_clauses`, `add_clause`) whose
  effect on the answer is known.

When a test fails, Hypothesis shrinks the formula to a few clauses that still fail.

The toolkit was inspired by David MacIver's post on [testing SAT solvers](https://drmaciver.com/2026/06/do-you-wanna-test-a-sat-solver-it-doesnt-have-to-be-a-sat-solver/#fnref-9), which
describes planting a solution to generate satisfiable formulas.

```shell
python3 -m pip install "normal-form[hypothesis]"
```

```python
from hypothesis import given
from normal_form import oracle, strategies as nfst


@given(nfst.satisfiable_cnfs(max_vars=12, max_clauses=40))
def test_my_solver_finds_a_model(f: nfst.Formula) -> None:
    model = my_solver.solve(f.clauses)  # f.clauses: tuples of DIMACS-style ints
    assert oracle.is_model(f.cnf, model)


@given(nfst.unsatisfiable_cnfs(max_vars=8))
def test_my_solver_says_unsat(f: nfst.Formula) -> None:
    assert my_solver.solve(f.clauses) is None
```

The [Testing SAT code guide](https://vaibhavkarve.github.io/normal-form/testing-sat-code/)
walks through testing a real solver (PySAT's MiniSat): known answers, differential testing
against the brute-force oracle, metamorphic tests, and checking that a simplifier or encoding
keeps a formula's meaning. Tests like these found a bug in `normal-form`'s own `reduce_cnf`
([#156](https://github.com/vaibhavkarve/normal-form/issues/156)).

## Overview of modules

The package consists of the following modules.

| Module | Contents |
| --- | --- |
| **Modules that act on Cnfs** | |
| [`cnf.py`](https://vaibhavkarve.github.io/normal-form/cnf/) | Constructors and functions for sentences in conjunctive normal form |
| [`cnf_simplify.py`](https://vaibhavkarve.github.io/normal-form/cnf_simplify/) | Functions for simplifying Cnfs, for example (a ∨ b ∨ c) ∧ (a ∨ b ∨ ¬c) ⇝ (a ∨ b) |
| [`minimization.py`](https://vaibhavkarve.github.io/normal-form/minimization/) | A smallest Cnf equivalent to a given one, and a smallest Cnf for each Boolean function of a few Variables |
| [`truth_table.py`](https://vaibhavkarve.github.io/normal-form/truth_table/) | Truth tables from Cnfs or from Python functions, and Cnfs from truth tables |
| [`prop.py`](https://vaibhavkarve.github.io/normal-form/prop/) | Functions for propositional calculus: conjunction, disjunction and negation |
| [`isomorphism.py`](https://vaibhavkarve.github.io/normal-form/isomorphism/) | Canonical forms and symmetries of Cnfs up to renaming and flipping Variables, and lists of small Cnfs |
| [`trace.py`](https://vaibhavkarve.github.io/normal-form/trace/) | The `steps` argument of the functions above, which prints each step as text or LaTeX |
| [`plotting.py`](https://vaibhavkarve.github.io/normal-form/plotting/) | Plots of Cnfs, and of what an assignment or a solver's answer does to them |
| [`interop/sympy.py`](https://vaibhavkarve.github.io/normal-form/interop_sympy/) | Conversions between Cnfs and SymPy's Boolean expressions, and between their assignments |
| **Modules concerning SAT** | |
| [`sat.py`](https://vaibhavkarve.github.io/normal-form/sat/) | Functions for sat-checking Cnfs |
| **Modules for testing SAT code** | |
| [`strategies.py`](https://vaibhavkarve.github.io/normal-form/strategies/) | Hypothesis strategies for Cnfs with a known answer: satisfiable by a planted model, unsatisfiable, or random |
| [`oracle.py`](https://vaibhavkarve.github.io/normal-form/oracle/) | Exact checks for small Cnfs: model checking, brute-force equivalence and equisatisfiability, and metamorphic helpers |
| **Test suite** | |
| `normal_form/tests/` | Unit- and property-based tests for each module |
| `benchmarks/` | Benchmarks for comparing a change against `main` (see [Performance](https://vaibhavkarve.github.io/normal-form/performance/)) |

## Algorithms

Currently, `normal-form` implements the following algorithms.

- For formulae in conjunctive normal forms (CNFs), it implements variables, literals, clauses,
  Boolean formulae, and truth-assignments. It includes constructors for defining new
  instances, functions for assigning truth values, and reading and writing the DIMACS format.
- For satisfiability of CNFs, it contains a bruteforce algorithm, an implementation that uses
  the open-source sat-solver [PySAT](https://pysathq.github.io/), and an implementation using
  the [MiniSat](http://minisat.se/) solver, and an optional implementation using the
  [z3](https://github.com/Z3Prover/z3) SMT solver.
- For minimization of CNFs, it finds the prime implicates from truth tables, as the
  Quine–McCluskey algorithm does, and then a cheapest set of them that is enough with PySAT's
  MaxSAT solver RC2.
- For isomorphism of CNFs, it finds canonical forms and symmetries with
  [canonaut](https://pypi.org/project/canonaut/), a port of
  [nauty](https://pallini.di.uniroma1.it/), and lists small CNFs one Clause at a time, keeping
  one from each class.
- For testing SAT code, it generates satisfiable formulas by planting a solution,
  unsatisfiable ones from known families (complementary units, pigeonhole, full trees), and
  checks results by brute force over truth tables stored as big integers.

## Principles

`normal-form` has been written in the functional-programming style with the following
principles in mind.

- Avoid classes as much as possible. Prefer defining functions instead.
- Write small functions and then compose/map/filter them to create more complex functions.
- Use lazy evaluation strategy whenever possible (using the
  [itertools](https://docs.python.org/3/library/itertools.html) library).
- Add type hints wherever possible (checked using the [ty](https://docs.astral.sh/ty/) static
  type-checker).
- Lint and format code with [ruff](https://docs.astral.sh/ruff/).
- Add unit-tests for each function (checked using the
  [pytest](https://docs.pytest.org/en/latest/) framework). Further, add property-based testing
  wherever possible (using the [hypothesis](https://hypothesis.readthedocs.io) framework).

## Contributing

Bug reports and feature requests are welcome as
[issues](https://github.com/vaibhavkarve/normal-form/issues/new/choose). See
[CONTRIBUTING.md](https://github.com/vaibhavkarve/normal-form/blob/main/CONTRIBUTING.md) for details.
<!-- --8<-- [end:docs-after-plots] -->
