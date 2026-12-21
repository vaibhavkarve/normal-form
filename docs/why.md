# Why normal-form?

normal-form is a set of **exact tools for small Boolean formulas, built to sit beside
[PySAT](https://pysathq.github.io/)**. It is not another SAT solver. PySAT gives you fast
solvers. normal-form gives you formulas you can compare, simplify and check, and random test
formulas whose answer is already known.

## Testing SAT code

This is the main reason to install normal-form. If you write a solver, an encoding or a feature
that calls a solver, you need two things: test formulas with known answers, and a trusted way
to check results. [`strategies`](strategies.md) and [`oracle`](oracle.md) provide both. When we
looked in December 2026, we found no other package on PyPI that does.

[Testing SAT code](testing-sat-code.md) shows how to use them on a real solver.

## Formulas as values

A `Cnf` is a formula in conjunctive normal form, stored as an immutable set of clauses. Two
CNFs with the same clauses are equal, whatever order you wrote them in. So you can compare
them, put them in a set or use them as dictionary keys.

```pycon
>>> from normal_form.cnf import cnf
>>> cnf([[1, 2], [3]]) == cnf([[3], [2, 1]])
True

```

PySAT's `CNF` is a mutable list of clauses. That is a good fit for passing clauses to a solver,
but two `CNF` objects with the same clauses are not equal:

```pycon
>>> from pysat.formula import CNF
>>> CNF(from_clauses=[[1, 2], [3]]) == CNF(from_clauses=[[1, 2], [3]])
False

```

## Which tool to use

| You want to | Use |
| --- | --- |
| Test a solver, an encoding or a simplifier | **normal-form** |
| Compare, simplify or combine small CNFs exactly | **normal-form** |
| Solve large formulas, or solve step by step | [PySAT](https://pysathq.github.io/) |
| Encode cardinality constraints, or convert big formulas to CNF | [PySAT](https://pysathq.github.io/) |
| Reason about integers, arrays or other theories | [z3](https://github.com/Z3Prover/z3) |
| Simplify Boolean expressions next to other algebra | [SymPy](https://docs.sympy.org/latest/modules/logic.html) |
| Work with truth tables, BDDs or two-level minimisation | [pyeda](https://pypi.org/project/pyeda/) (last released in November 2023) |
| Generate known hard families of formulas | [CNFgen](https://cnfgen.readthedocs.io/) |
| Read how a modern solver works, in Python | [cdclkit](https://pypi.org/project/cdclkit/) |

These tools work well together. normal-form already calls PySAT and z3 to solve formulas, and
any program that writes [DIMACS](dimacs.md) can pass formulas to normal-form.

## When not to use it

- **Large formulas.** The exact checks stop at 20 variables, and "or" and "not" can grow
  exponentially.
- **General Boolean expressions.** There is no type for expressions such as
  $a \rightarrow (b \wedge c)$, only for literals, clauses and CNFs.
- **Projects that can't use the GPL.** normal-form is licensed under GPL-3.0-or-later. PySAT, for
  example, is under the MIT license.

## Where it is going

Done:

- Strategies and an oracle for testing SAT code
  ([#138](https://github.com/vaibhavkarve/normal-form/issues/138))
- z3 as a solver ([#126](https://github.com/vaibhavkarve/normal-form/issues/126))

Open, with no dates promised:

- Canonical forms, to tell whether two CNFs are the same up to renaming variables and flipping
  signs ([#139](https://github.com/vaibhavkarve/normal-form/issues/139))
- Step-by-step traces of simplification, for teaching
  ([#141](https://github.com/vaibhavkarve/normal-form/issues/141))
- Moving formulas to and from SymPy
  ([#128](https://github.com/vaibhavkarve/normal-form/issues/128)) and SageMath
  ([#129](https://github.com/vaibhavkarve/normal-form/issues/129))
- Finding out whether pyeda's users need a pure-Python successor
  ([#140](https://github.com/vaibhavkarve/normal-form/issues/140))

If one of these matters to you, please say so on its issue.
