# Why normal-form?

normal-form is a set of **exact tools for small Boolean formulas, built to sit beside
[PySAT](https://pysathq.github.io/)**. It is not another SAT solver. PySAT gives you fast
solvers. normal-form gives you formulas you can compare, simplify and check, and random test
formulas whose answer is already known.

## Testing SAT code

If you write a solver, an encoding or a feature
that calls a solver, you need two things: test formulas with known answers, and a trusted way
to check results. [`strategies`](strategies.md) and [`oracle`](oracle.md) provide both.

[Testing SAT code](testing-sat-code.md) shows how to use them on a real solver.

## Formulas as values

A [`Cnf`](cnf.md#normal_form.cnf.Cnf) is a formula in
[conjunctive normal form](theory.md#variables-literals-clauses-and-cnfs), stored as an immutable set of clauses. Two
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
| Test a solver, an encoding or a simplifier | **normal-form** ([guide](testing-sat-code.md)) |
| Compare, simplify or combine small CNFs exactly | **normal-form** ([guide](user-guide.md)) |
| Turn a small CNF into a truth table, or a truth table into a CNF | **normal-form** ([guide](user-guide.md#truth-tables)) |
| Find a smallest equivalent CNF | **normal-form** ([guide](smallest-cnfs.md)) |
| Compare or list small CNFs up to renaming | **normal-form** ([guide](user-guide.md#compare-cnfs-up-to-renaming)) |
| Turn SymPy formulas into CNFs, and CNFs into SymPy formulas | **normal-form** ([guide](using-sympy.md)) |
| Draw small CNFs, and what an assignment does to them | **normal-form** ([guide](plots.md)) |
| Find which clauses make a CNF unsatisfiable | **normal-form** ([guide](user-guide.md#find-out-why-a-cnf-is-unsatisfiable)) |
| Solve large formulas, or solve step by step | [PySAT](https://pysathq.github.io/) |
| Encode cardinality constraints, or convert big formulas to CNF | [PySAT](https://pysathq.github.io/) |
| Reason about integers, arrays or other theories | [z3](https://github.com/Z3Prover/z3) |
| Simplify Boolean expressions next to other algebra | [SymPy](https://docs.sympy.org/latest/modules/logic.html) |
| Work with truth tables of general expressions, BDDs or two-level minimisation | [pyeda](https://pypi.org/project/pyeda/) |
| Generate known hard families of formulas | [CNFgen](https://cnfgen.readthedocs.io/) |
| Read how a modern solver works, in Python | [cdclkit](https://pypi.org/project/cdclkit/) |

These tools work well together. normal-form already
[calls PySAT and z3](user-guide.md#check-satisfiability) to solve formulas, and
any program that writes [DIMACS](dimacs.md) can pass formulas to normal-form. It also
[converts formulas to and from SymPy](using-sympy.md).

## When not to use it

- **Large formulas.** The exact checks stop at 20 variables, and "or" and "not" can
  [grow exponentially](theory.md#combining-cnfs-and-why-it-can-blow-up), unless an
  [equisatisfiable CNF](theory.md#staying-small-with-helper-variables) is enough. The
  [benchmarks](benchmarks.md) show what to expect.
- **General Boolean expressions.** There is no type for expressions such as
  $a \rightarrow (b \wedge c)$, only for literals, clauses and CNFs. You can write them with SymPy and
  [convert them](using-sympy.md).
- **Projects that can't use the GPL.** normal-form is licensed under GPL-3.0-or-later. PySAT, for
  example, is under the MIT license.

## Where it is going

Done:

- [Strategies and an oracle](testing-sat-code.md) for testing SAT code
- [z3 as a solver](user-guide.md#check-satisfiability)
- [Step-by-step explanations](explanations.md), for teaching
- [Plots](plots.md) of CNFs, assignments and conflicts
- [Unsatisfiable cores](user-guide.md#find-out-why-a-cnf-is-unsatisfiable), to see why a CNF has no
  satisfying assignment
- [Canonical forms](user-guide.md#compare-cnfs-up-to-renaming), to tell whether two CNFs are the
  same up to renaming variables and flipping signs
- [Smallest CNFs](smallest-cnfs.md) equivalent to a given one, or to
  [its negation](smallest-cnfs.md#negate-a-cnf)
- [Truth tables](user-guide.md#truth-tables) from CNFs, and CNFs from truth tables
- ["Or" and "not" that stay small](theory.md#staying-small-with-helper-variables), by adding new
  variables
- [Formulas and assignments to and from SymPy](using-sympy.md)
- A [catalogue](catalogue.md) of the minimally unsatisfiable CNFs with up to 3 variables

Open, with no dates promised:

- Moving formulas to and from SageMath
  ([#129](https://github.com/vaibhavkarve/normal-form/issues/129))
- Finding out what pyeda's users would like from a pure-Python package
  ([#140](https://github.com/vaibhavkarve/normal-form/issues/140))

If one of these matters to you, please say so on its issue.
