# User guide

This guide shows how to install normal-form, and how to build, read, simplify and solve CNFs. A
CNF is a Boolean formula in conjunctive normal form: an "and" of clauses, where each clause is
an "or" of variables and negated variables. For the ideas behind it, see [Theory](theory.md).
For complete worked problems, see [Solved examples](examples.md).

This is the usual path through the package:

<figure class="fig">
--8<-- "docs/assets/figures/workflow.svg"
<figcaption><strong>Figure 1. From input to a checked answer.</strong> Each step has a section below.</figcaption>
</figure>

## Install

normal-form needs Python 3.11 or newer.

```shell
python3 -m pip install normal-form
```

That is enough for everything except the six optional parts below.

| To use | You also need |
| --- | --- |
| [`sat.cnf_z3_satcheck`](sat.md#normal_form.sat.cnf_z3_satcheck) | `python3 -m pip install "normal-form[z3]"` |
| [`normal_form.strategies`](strategies.md) | `python3 -m pip install "normal-form[hypothesis]"` |
| [`normal_form.isomorphism`](isomorphism.md) | `python3 -m pip install "normal-form[isomorphism]"` |
| [`normal_form.plotting`](plotting.md) | `python3 -m pip install "normal-form[plot]"` |
| [`normal_form.interop.sympy`](interop_sympy.md) | `python3 -m pip install "normal-form[sympy]"` |
| [`sat.cnf_minisat_satcheck`](sat.md#normal_form.sat.cnf_minisat_satcheck) | The `minisat` program on your `PATH`: `sudo apt-get install minisat` or `brew install minisat` |

## Quickstart

Write each clause as a list of nonzero integers, where `3` is a variable and `-3` is its
negation. These integers are called [*literals*](theory.md#variables-literals-clauses-and-cnfs). For example, this code builds
$(1 \vee 2) \wedge (\neg 1 \vee 2) \wedge (1 \vee \neg 2)$ and looks for values that make it
true:

```pycon
>>> from normal_form.cnf import Cnf, cnf
>>> from normal_form.sat import cnf_bruteforce_satcheck
>>> x: Cnf = cnf([[1, 2], [-1, 2], [1, -2]])
>>> cnf_bruteforce_satcheck(x)
SatCnf(sat_assignment={1: <Bool.TRUE: 'T'>, 2: <Bool.TRUE: 'T'>})

```

The answer holds a [satisfying assignment](theory.md#truth-assignments-and-satisfiability): the CNF is true when both variables are true. If you add
the clause $\neg 1 \vee \neg 2$, there is no such assignment, and the answer says so:

```pycon
>>> cnf_bruteforce_satcheck(cnf([[1, 2], [-1, 2], [1, -2], [-1, -2]]))
UnsatCnf(cnf=Cnf({Clause({-2, -1}), Clause({-2, 1}), Clause({-1, 2}), Clause({1, 2})}))

```

[`plot_matrix`](plots.md) draws both answers. Each row is one clause, and variables 1 and 2 are shown as the
letters a and b:

<figure class="fig">
<div class="plots">
<div>
<p>Three clauses</p>
--8<-- "docs/assets/figures/plot-quickstart-sat.svg"
</div>
<div>
<p>Four clauses</p>
--8<-- "docs/assets/figures/plot-all-signs.svg"
</div>
</div>
<figcaption><strong>Figure 2. The two answers.</strong> For the three clauses, a and b are true, and every clause has a true literal (green). For the four clauses, no assignment works, because the highlighted clauses conflict.</figcaption>
</figure>

## Build CNFs

[`cnf`](cnf.md#normal_form.cnf.cnf) takes any iterable of clauses, and each clause is any iterable of literals. The result is
an immutable set, so order and repeats don't matter. You can compare CNFs, put them in sets and
use them as dictionary keys. Use `print` to see a CNF in a fixed order.

```pycon
>>> print(x)
Cnf({Clause({-2, 1}), Clause({-1, 2}), Clause({1, 2})})
>>> x == cnf({(2, 1), (1, -2), (2, -1)})
True
>>> len({x, cnf([[2, 1], [2, -1], [-2, 1]])})
1

```

Zero is not a literal, and clauses and CNFs can't be empty
([why](theory.md#the-constants-true-and-false)):

```pycon
>>> cnf([[1, 0]])
Traceback (most recent call last):
    ...
ValueError: Lit must be a nonzero integer or Bool member.
>>> cnf([])
Traceback (most recent call last):
    ...
ValueError: Encountered empty input [].

```

To write a formula with "implies" or other connectives, or with names for its variables, use SymPy,
and [convert the formula to a CNF](using-sympy.md).

To combine CNFs, use the functions in [`prop`](prop.md):

```pycon
>>> from normal_form.prop import cnf_and_cnf, cnf_or_cnf, neg_cnf
>>> print(cnf_and_cnf(cnf([[1, 2]]), cnf([[3]])))
Cnf({Clause({1, 2}), Clause({3})})
>>> print(cnf_or_cnf(cnf([[1], [2]]), cnf([[3], [4]])))
Cnf({Clause({1, 3}), Clause({1, 4}), Clause({2, 3}), Clause({2, 4})})
>>> print(neg_cnf(cnf([[1, -2]])))
Cnf({Clause({-1}), Clause({2})})

```

"Or" and "not" can make very large CNFs.
[Theory](theory.md#combining-cnfs-and-why-it-can-blow-up) explains why. There are two ways to get a
smaller result:

- For up to 14 variables, `neg_cnf(x, smallest=True)` gives an equivalent negation with
  [as few clauses as possible](smallest-cnfs.md#negate-a-cnf).
- If you only need to know whether the result is satisfiable, use
  [`cnf_or_cnf_equisat`](prop.md#normal_form.prop.cnf_or_cnf_equisat) and
  [`neg_cnf_equisat`](prop.md#normal_form.prop.neg_cnf_equisat). They add new variables to
  [keep the CNF small](theory.md#staying-small-with-helper-variables).

To give some variables a value, use [`assign`](cnf.md#normal_form.cnf.assign)
([what it means](theory.md#assigning-variables)):

```pycon
>>> from normal_form.cnf import Bool, assign, variable
>>> print(assign(cnf([[1, 2, -3], [-1, 4]]), {variable(1): Bool.TRUE}))
Cnf({Clause({4})})

```

The plot shows why only one clause is left:

<figure class="fig">
--8<-- "docs/assets/figures/plot-assign.svg"
<figcaption><strong>Figure 3. Variable 1 is true.</strong> The first clause is now true, so it disappears. In the second clause, the negation of a is false, so only d is left.</figcaption>
</figure>

## Read and write DIMACS

[DIMACS](dimacs.md) is the text format that SAT solvers and benchmark collections use.
[`cnf_from_dimacs`](sat.md#normal_form.sat.cnf_from_dimacs) reads a string, and [`cnf_from_dimacs_file`](sat.md#normal_form.sat.cnf_from_dimacs_file) reads a file.

```pycon
>>> from normal_form.sat import cnf_from_dimacs, cnf_from_dimacs_file, cnf_to_dimacs
>>> text: str = """c A small example
... p cnf 3 2
... 1 -3 0
... 2 3 -1 0
... """
>>> y: Cnf = cnf_from_dimacs(text)
>>> print(y)
Cnf({Clause({-3, 1}), Clause({-1, 2, 3})})
>>> print(cnf_to_dimacs(y))
p cnf 3 2
-3 1 0
-1 2 3 0

```

[`cnf_to_dimacs`](sat.md#normal_form.sat.cnf_to_dimacs) reduces the CNF first, because DIMACS can't express the constants `TRUE` and
`FALSE`. It returns a string, so you write the file yourself:

```pycon
>>> import tempfile
>>> from pathlib import Path
>>> with tempfile.TemporaryDirectory() as folder:
...     path: Path = Path(folder) / "example.cnf"
...     _ = path.write_text(cnf_to_dimacs(y))
...     cnf_from_dimacs_file(path) == y
True

```

## Simplify

There are two simplifiers. Both return a CNF that is
[equivalent](theory.md#truth-assignments-and-satisfiability) to the original, which means
that every assignment gives the two CNFs the same truth value:

- [`cnf.tauto_reduce`](cnf.md#normal_form.cnf.tauto_reduce) removes the constants, clauses that are always true, and clauses that
  another clause makes redundant ([rules](theory.md#tautological-reduction)).
- [`cnf_simplify.reduce_cnf`](cnf_simplify.md#normal_form.cnf_simplify.reduce_cnf) also [merges pairs of clauses](theory.md#distance-one-merging) that differ in one sign, such as
  $(1 \vee 2 \vee 3)$ and $(1 \vee 2 \vee \neg 3)$. It doesn't accept `TRUE` or `FALSE` inside
  the CNF, so apply `tauto_reduce` first if the CNF might contain them.

```pycon
>>> from normal_form.cnf import tauto_reduce
>>> from normal_form.cnf_simplify import reduce_cnf
>>> z: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, 2, 4], [Bool.FALSE, 5]])
>>> print(tauto_reduce(z))
Cnf({Clause({-3, 1, 2}), Clause({1, 2, 3}), Clause({1, 2, 4}), Clause({5})})
>>> print(reduce_cnf(tauto_reduce(z)))
Cnf({Clause({1, 2}), Clause({5})})

```

<figure class="fig">
<div class="plots">
<div>
<p>Before</p>
--8<-- "docs/assets/figures/plot-simplify-before.svg"
</div>
<div>
<p>After</p>
--8<-- "docs/assets/figures/plot-simplify-after.svg"
</div>
</div>
<figcaption><strong>Figure 4. Simplifying a CNF.</strong> The column F is the constant <code>FALSE</code>. The three clauses with a and b become one, and the constant disappears.</figcaption>
</figure>

Neither one promises the smallest result.
[`minimization.minimal_cnf`](minimization.md#normal_form.minimization.minimal_cnf) finds a
smallest equivalent CNF, but it takes longer and is limited to 14 variables.
[Smallest CNFs](smallest-cnfs.md) explains how it works:

```pycon
>>> from normal_form.minimization import minimal_cnf
>>> w: Cnf = cnf([[1], [-1, 2]])
>>> print(reduce_cnf(w))
Cnf({Clause({-1, 2}), Clause({1})})
>>> print(minimal_cnf(w))
Cnf({Clause({1}), Clause({2})})

```

The SAT checks below call `tauto_reduce` themselves, so you don't have to simplify before
solving. To follow each step on a real formula, see
[Simplify, then solve](examples.md#1-simplify-then-solve). To see the steps for a formula of
your own, [add `steps=True`](explanations.md).

## Check satisfiability

Four functions in [`sat`](sat.md) answer the same question in the same form:

| Function | Good for |
| --- | --- |
| [`cnf_bruteforce_satcheck`](sat.md#normal_form.sat.cnf_bruteforce_satcheck) | Up to about 20 variables, when you want the simplest code to trust |
| [`cnf_pysat_satcheck`](sat.md#normal_form.sat.cnf_pysat_satcheck) | Everyday use. It is the fastest of the four in [our benchmarks](benchmarks.md#solving), and it can run any PySAT solver, such as `solver="cadical195"` |
| [`cnf_minisat_satcheck`](sat.md#normal_form.sat.cnf_minisat_satcheck) | Using your own `minisat` program |
| [`cnf_z3_satcheck`](sat.md#normal_form.sat.cnf_z3_satcheck) | A second opinion from an independent solver |

Each function returns one of two things:

- a [`SatCnf`](sat.md#normal_form.sat.SatCnf) if the CNF is satisfiable. It counts as true, and its `sat_assignment` is a
  dictionary with a satisfying assignment.
- an [`UnsatCnf`](sat.md#normal_form.sat.UnsatCnf) if it is unsatisfiable. It counts as false, and its
  [`unsat_core`](#find-out-why-a-cnf-is-unsatisfiable) method finds clauses that conflict.

So you can use the result directly in an `if`:

```pycon
>>> from normal_form.sat import SatResult, cnf_pysat_satcheck
>>> result: SatResult = cnf_pysat_satcheck(x)
>>> if result:
...     print(result.sat_assignment)
{1: <Bool.TRUE: 'T'>, 2: <Bool.TRUE: 'T'>}

```

A type checker follows this too: after `if result:`, it knows that there is a `sat_assignment`.
Don't compare the result with `True`, `False` or a dictionary, because it is never equal to them.

Its values are the constants `Bool.TRUE` and `Bool.FALSE`. `Bool.TRUE` counts as true and
`Bool.FALSE` counts as false, so you can use a value directly in an `if` too:

```pycon
>>> answer: SatResult = cnf_pysat_satcheck(cnf([[1], [-2]]))
>>> [v for v, value in answer.sat_assignment.items() if value]
[1]

```

The dictionary is never empty. If every assignment works, then you get one of them:

```pycon
>>> cnf_pysat_satcheck(cnf([[1, -1]]))
SatCnf(sat_assignment={1: <Bool.TRUE: 'T'>})

```

Both kinds of result also keep the CNF that you passed in, as `cnf`, and the
[`solver`](sat.md#normal_form.sat.SolverInfo) that gave the answer:

```pycon
>>> if result.solver:
...     print(result.solver.name)
minisat22
>>> result.cnf == x
True

```

`solver.version` is the package that the solver comes from and its version, such as
`python-sat 1.8.dev13`. The `minisat` program can't report its version, so it is always shown as
`minisat 2.2`. If
simplifying the CNF was enough to decide it, then no solver ran, and `solver` is `None`.

An assignment can leave out some variables: those that disappeared when the CNF was reduced,
and those that z3 found it didn't need. A variable that is left out can take either value. When
a CNF has several satisfying assignments, different functions can return different ones.

To see what an assignment does to each clause, or which clauses make a CNF unsatisfiable,
[plot the result](plots.md).

## Find out why a CNF is unsatisfiable

Often only some of the clauses are to blame. An *unsatisfiable core* is a set of clauses of the CNF
that can't all be true. [`unsat_core`](sat.md#normal_form.sat.UnsatCnf.unsat_core) finds one:

```pycon
>>> w: Cnf = cnf([[1], [-1, 2], [-2, 3], [-1, -3], [4, 5], [4, -5], [-4]])
>>> unsat: SatResult = cnf_pysat_satcheck(w)
>>> if not unsat:
...     print(unsat.unsat_core())
Cnf({Clause({-3, -1}), Clause({-2, 3}), Clause({-1, 2}), Clause({1})})

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-core.svg"
<figcaption><strong>Figure 5. An unsatisfiable core.</strong> The four highlighted clauses are the core. The first makes a true. Then b must be true, and then c, but the last one says that a and c can’t both be true.</figcaption>
</figure>

The core is *minimal*: without any one of its clauses, the others can all be true. A CNF can have
several minimal cores, and `unsat_core` returns the first one that it finds. The CNF above has a
smaller one. To get a core with as few clauses as possible, ask for it:

```pycon
>>> if not unsat:
...     print(unsat.unsat_core(smallest_core=True))
Cnf({Clause({-5, 4}), Clause({-4}), Clause({4, 5})})

```

This can take very much longer. For a random CNF with 20 variables, it can already take minutes.

The core is a `Cnf`, and its clauses are clauses of the CNF that you passed in, before any
simplification. Both searches use PySAT, whichever function found that the CNF is unsatisfiable.
Checking satisfiability does not look for a core, so you pay for it only when you call
`unsat_core`. Each call searches again.

## Check whether an unsatisfiable CNF is minimal or saturated

A CNF is *minimally unsatisfiable* if it is unsatisfiable, and deleting any one of its clauses
makes it satisfiable. It is *saturated* if it is minimally unsatisfiable, and adding a literal to
any one of its clauses makes it satisfiable. The literal is of a variable that the CNF has and the
clause doesn't.

```pycon
>>> from normal_form.sat import is_minimally_unsat, is_saturated
>>> chain: Cnf = cnf([[1], [-1, 2], [-2]])
>>> is_minimally_unsat(chain), is_saturated(chain)
(True, False)
>>> is_saturated(cnf([[1], [-1, 2], [-1, -2]]))
True

```

The chain is not saturated, because adding $\neg a$ to its last clause leaves it
unsatisfiable. Here $a$ is variable 1.

## Check the results

[`normal_form.oracle`](oracle.md) checks answers without using a solver. [`is_model`](oracle.md#normal_form.oracle.is_model) tells you
whether an assignment really satisfies a CNF, and it works at any size. [`is_satisfiable`](oracle.md#normal_form.oracle.is_satisfiable),
[`equivalent`](oracle.md#normal_form.oracle.equivalent) and [`equisatisfiable`](oracle.md#normal_form.oracle.equisatisfiable) try every assignment, so they accept at most 20 variables.

```pycon
>>> from normal_form import oracle
>>> oracle.is_model(x, {1: True, 2: True})
True
>>> oracle.is_model(x, [1, -2])
False
>>> oracle.equivalent(z, reduce_cnf(tauto_reduce(z)))
True

```

If you write SAT code of your own, [Testing SAT code](testing-sat-code.md) shows how to test it
with this module and with random formulas whose answers are known.

## Truth tables

[`truth_table`](truth_table.md#normal_form.truth_table.truth_table) shows the value of a CNF under
every truth assignment. This one says that exactly one of 1 and 2 is true:

```pycon
>>> from normal_form.truth_table import truth_table
>>> exactly_one: Cnf = cnf([[1, 2], [-1, -2]])
>>> print(truth_table(exactly_one))
1      2      value
true   true   false
true   false  true
false  true   true
false  false  false

```

You can also go the other way. Start from a rule written in Python, and
[`cnf_from_truth_table`](truth_table.md#normal_form.truth_table.cnf_from_truth_table) builds a CNF
for it. The rule gets a dictionary from each variable to `True` or `False`. Here, it says that
exactly two of three variables are true:

```pycon
>>> from normal_form.truth_table import TruthTable, cnf_from_truth_table, truth_table_from_rule
>>> table: TruthTable = truth_table_from_rule(lambda values: sum(values.values()) == 2, [1, 2, 3])
>>> print(table)
1      2      3      value
true   true   true   false
true   true   false  true
true   false  true   true
true   false  false  false
false  true   true   true
false  true   false  false
false  false  true   false
false  false  false  false
>>> exactly_two: Cnf = cnf_from_truth_table(table)
>>> len(exactly_two)
5
>>> print(cnf_from_truth_table(table, smallest=True))
Cnf({Clause({-3, -2, -1}), Clause({1, 2}), Clause({1, 3}), Clause({2, 3})})

```

The first CNF has [one clause for each row that is false](theory.md#boolean-functions). With
`smallest=True` you get [as few clauses as possible](smallest-cnfs.md), for tables of up to 14
variables:

<figure class="fig">
<div class="plots">
<div>
<p>One clause for each false row</p>
--8<-- "docs/assets/figures/plot-exactly-two-rows.svg"
</div>
<div>
<p>Smallest</p>
--8<-- "docs/assets/figures/plot-exactly-two-smallest.svg"
</div>
</div>
<figcaption><strong>Figure 6. Two CNFs for "exactly two are true".</strong> The variables 1, 2 and 3 are shown as a, b and c. In the smallest CNF, one clause says that not all three are true. The others say that in each pair, at least one is true.</figcaption>
</figure>

If you already have the values as a list, use
[`truth_table_from_values`](truth_table.md#normal_form.truth_table.truth_table_from_values). List
them in the order of the rows above:

```pycon
>>> from normal_form.truth_table import truth_table_from_values
>>> truth_table_from_values([False, True, True, False], [1, 2]) == truth_table(exactly_one)
True

```

A table needs a value for every assignment, so a list that is too short or too long is an error.

Tables also show where two CNFs differ. Pass the same variables for both, so that the rows match:

```pycon
>>> at_least_one: Cnf = cnf([[1, 2]])
>>> first: TruthTable = truth_table(exactly_one, [1, 2])
>>> second: TruthTable = truth_table(at_least_one, [1, 2])
>>> for (assignment, value), other in zip(first.rows(), second.values):
...     if value != other:
...         print(assignment, value, other)
{1: <Bool.TRUE: 'T'>, 2: <Bool.TRUE: 'T'>} Bool.FALSE Bool.TRUE

```

A table of $n$ variables has $2^n$ rows, so the limit is 20 variables. Printing shows only the first
64 rows, and [`rows`](truth_table.md#normal_form.truth_table.TruthTable.rows) goes through all of
them.

## Compare CNFs up to renaming

Two CNFs are [*isomorphic*](theory.md#terms-that-are-not-standard-everywhere) if you can turn one
into the other by renaming variables and flipping their signs.
[`isomorphic`](isomorphism.md#normal_form.isomorphism.isomorphic) checks this. Here, swap variables 2 and 3, and
then negate 1 and 3:

```pycon
>>> from normal_form import isomorphism
>>> a: Cnf = cnf([[1, 2], [-1, 3]])
>>> b: Cnf = cnf([[-1, -3], [1, 2]])
>>> a == b
False
>>> isomorphism.isomorphic(a, b)
True

```

<figure class="fig">
<div class="plots">
<div>
<p>First CNF</p>
--8<-- "docs/assets/figures/plot-isomorphic-a.svg"
</div>
<div>
<p>Second CNF</p>
--8<-- "docs/assets/figures/plot-isomorphic-b.svg"
</div>
</div>
<figcaption><strong>Figure 7. Two isomorphic CNFs.</strong> Swap the columns b and c of the first CNF, and then flip every sign in the columns a and c. The result is the second CNF.</figcaption>
</figure>

[`canonical_form`](isomorphism.md#normal_form.isomorphism.canonical_form) picks one CNF from each class of isomorphic
CNFs, and [`canonical_key`](isomorphism.md#normal_form.isomorphism.canonical_key) gives it as bytes. Use them to
remove duplicates:

```pycon
>>> print(isomorphism.canonical_form(cnf([[-5], [-7], [5, 7]])))
Cnf({Clause({-2}), Clause({-1}), Clause({1, 2})})
>>> len({isomorphism.canonical_key(f) for f in (a, b, cnf([[1, 2], [1, 3]]))})
2

```

[`first_form`](isomorphism.md#normal_form.isomorphism.first_form) also picks one CNF from
each class, by a rule that other programs can reproduce. Rename and flip the variables in
every possible way, and write each result with `int_repr`. The first form is the result that
comes first in sorted order. `first_form` returns that CNF and the number of symmetries:

```pycon
>>> first: Cnf
>>> count: int
>>> first, count = isomorphism.first_form(cnf([[-5], [-7], [5, 7]]))
>>> print(first)
Cnf({Clause({-2}), Clause({-1}), Clause({1, 2})})
>>> count
2

```

Use [`first_forms`](isomorphism.md#normal_form.isomorphism.first_forms) for many CNFs. To list
the first form of every class, use
[`enumerate_first_forms`](isomorphism.md#normal_form.isomorphism.enumerate_first_forms), which is
much faster than rewriting what `enumerate_cnfs` lists. All three functions accept at most 8
variables.

[`automorphisms`](isomorphism.md#normal_form.isomorphism.automorphisms) lists the symmetries of a CNF: the ways to
rename and flip its variables that leave it unchanged. This one has two, because its variables
can be swapped:

```pycon
>>> symmetries: list[dict[int, int]] = list(isomorphism.automorphisms(cnf([[1], [2], [-1, -2]])))
>>> sorted(sorted(symmetry.items()) for symmetry in symmetries)
[[(1, 1), (2, 2)], [(1, 2), (2, 1)]]

```

[`enumerate_cnfs`](isomorphism.md#normal_form.isomorphism.enumerate_cnfs) lists every CNF on a number of variables,
one from each class. You can fix the size of its clauses (`k`), or limit it
(`max_clause_size`). You can also limit their number (`max_clauses`), or ask only for the
minimally unsatisfiable CNFs. Those are unsatisfiable, but removing any clause makes them
satisfiable. There are three of them on two variables:

```pycon
>>> for f in isomorphism.enumerate_cnfs(2, minimally_unsat=True):
...     print(f)
Cnf({Clause({-2}), Clause({-1}), Clause({1, 2})})
Cnf({Clause({-2}), Clause({-1, 2}), Clause({1, 2})})
Cnf({Clause({-2, -1}), Clause({-2, 1}), Clause({-1, 2}), Clause({1, 2})})

```

[Counting CNFs](counting.md#minimally-unsatisfiable-cnfs) has plots of these three.

The lists grow quickly. There are 39 minimally unsatisfiable CNFs on three variables, and 42,220
on four, which take a few seconds to list. On larger inputs, `processes` searches with several
processes, in a script whose calls are under `if __name__ == "__main__":`. [Counting CNFs](counting.md)
has more counts, with proofs.

### What a canonical form guarantees

You can rely on these properties of `canonical_form(x)`:

- It is isomorphic to `x`.
- Two CNFs have the same canonical form exactly when they are isomorphic.
- The canonical form of a canonical form is itself.
- Its variables are numbered from 1 up, with no gaps.
- Each variable is in at least as many clauses as its negation is.
- It is the same on every run, as long as the versions of normal-form and
  [canonaut](https://pypi.org/project/canonaut/) stay the same.

Don't rely on these:

- **The same choice in every version.** Another version of canonaut or normal-form can choose a
  different CNF from the same class. If you store canonical forms or keys, store both versions
  too, and compare only those made with the same versions.
- **A simple rule behind the choice.** For example, the canonical form need not be the first CNF
  of its class in alphabetical order.
- **Simplification.** Nothing is simplified, so two CNFs that are
  [equivalent](theory.md#truth-assignments-and-satisfiability) can have different canonical
  forms:

```pycon
>>> c: Cnf = cnf([[1]])
>>> d: Cnf = cnf([[1, 2], [1, -2]])
>>> oracle.equivalent(c, d)
True
>>> isomorphism.isomorphic(c, d)
False

```

If you want to ignore such differences, [simplify](#simplify) both CNFs first. That removes some
of them, but not all, because equivalent CNFs can still be different after they are simplified.
