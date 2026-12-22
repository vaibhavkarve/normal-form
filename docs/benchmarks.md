# Benchmarks

This page shows how long normal-form takes, how that time grows with the size of the formula,
and what normal-form costs compared with calling a solver directly. To time a change you are
making to normal-form, see [Performance](performance.md) instead.

**In short:** brute force is practical up to about 20 variables. Simplifying takes well under a
millisecond for a few hundred clauses. [`cnf_pysat_satcheck`](sat.md#normal_form.sat.cnf_pysat_satcheck) is the fastest way to solve from
normal-form.

## How these were measured

- normal-form 0.5.1, python-sat 1.9.dev27 and z3-solver 5.5.0.0, on Python 3.11 and a 4-core
  Intel Xeon cloud machine, on 21 December 2026.
- The formulas are random 3-SAT, so each clause has 3 literals. They have about 4.26 clauses
  per variable, the ratio at which random instances are hardest on average.
- Each size is **one** fixed formula, so treat the times as a guide to scale and not as a
  ranking of solvers.
- Each time is the fastest of many runs, in milliseconds. Your times will differ.

You can run the same benchmarks with:

```shell
git clone https://github.com/vaibhavkarve/normal-form
cd normal-form
just bench
```

## Solving

These functions take a [`Cnf`](cnf.md#normal_form.cnf.Cnf) and return a satisfying assignment, or `False` if there is none.
The [User guide](user-guide.md#check-satisfiability) says what each one is good for.
The last row calls PySAT's MiniSat 2.2 on lists of integers, without normal-form.

| Time in ms | 20 variables | 50 variables | 100 variables |
| --- | ---: | ---: | ---: |
| `cnf_pysat_satcheck` | 0.11 | 0.38 | 1.9 |
| `cnf_z3_satcheck` | 1.3 | 2.2 | 4.2 |
| `cnf_minisat_satcheck` | 2.2 | 2.6 | 3.8 |
| *PySAT directly* | 0.02 | 0.09 | 1.3 |

<figure class="fig">
--8<-- "docs/assets/figures/solver-times.svg"
<figcaption><strong>Figure 1. Time to solve one formula.</strong> Further left is faster. Each line on the time axis is ten times more than the one before. The numbers are those in the table above, in milliseconds.</figcaption>
</figure>

`cnf_pysat_satcheck` and the last row run the same solver. The difference is the work that
normal-form adds: [reducing the CNF](theory.md#tautological-reduction), putting it in a fixed order, and turning the answer into an
assignment. This work takes most of the time on small formulas, and matters less as the solving
gets harder. If you solve many formulas that are already lists of integers, call PySAT
directly.

`cnf_minisat_satcheck` starts a new process for every call, and that takes most of its time at
these sizes.

## Brute force

[Brute force](https://en.wikipedia.org/wiki/Brute-force_search) tries every assignment, so the worst case doubles with each extra variable.
normal-form has two versions.

[`sat.cnf_bruteforce_satcheck`](sat.md#normal_form.sat.cnf_bruteforce_satcheck) tries assignments one at a time and stops at the first one that
works:

| Variables | 6 | 8 | 10 | 14 |
| --- | ---: | ---: | ---: | ---: |
| Time in ms | 0.17 | 0.42 | 0.93 | 10 |

The checks in [`oracle`](oracle.md) work on all assignments at once, by storing a [truth table](https://mathworld.wolfram.com/TruthTable.html)
as one big integer. They only say yes or no, but they take only milliseconds even at their
limit of 20 variables:

| Time in ms | 10 variables | 15 variables | 20 variables |
| --- | ---: | ---: | ---: |
| `oracle.is_satisfiable` | 0.04 | 0.15 | 4.1 |
| `oracle.equivalent` | 0.07 | 0.29 | 8.7 |

<figure class="fig">
--8<-- "docs/assets/figures/brute-force-times.svg"
<figcaption><strong>Figure 2. Time for brute force.</strong> Lower is faster. Each step on the time axis is ten times more. The numbers are those in the two tables above.</figcaption>
</figure>

That is fast enough to run hundreds of times inside a property-based test. See [Testing SAT
code](testing-sat-code.md).

## Building and simplifying

| Time in ms | 10 variables, 43 clauses | 50 variables, 213 clauses | 200 variables, 852 clauses |
| --- | ---: | ---: | ---: |
| `cnf` (from lists) | 0.01 | 0.07 | 0.42 |
| `tauto_reduce` | 0.03 | 0.13 | 0.62 |
| `reduce_cnf` | 0.09 | 0.44 | not measured |
| `cnf_to_dimacs` | not measured | 0.27 | 1.2 |
| `cnf_from_dimacs` | not measured | 0.22 | 1.1 |

These times grow roughly in line with the number of clauses. The
[User guide](user-guide.md#simplify) shows how to use these functions, and
[Theory](theory.md#simplification) explains what they do.

## Negation

Each clause that you add to a CNF can multiply the number of clauses in its negation ([`neg_cnf`](prop.md#normal_form.prop.neg_cnf))
([why](theory.md#combining-cnfs-and-why-it-can-blow-up)), so the time grows quickly too. The
CNFs in this table have random clauses of 3 literals over 8 variables:

| Clauses | 4 | 6 | 8 |
| --- | ---: | ---: | ---: |
| `neg_cnf`, time in ms | 0.06 | 0.83 | 6.9 |
