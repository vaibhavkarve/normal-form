# Smallest CNFs

Many CNFs can say the same thing. This page shows how to find a smallest one, explains how that
works, and measures how close the faster [simplifiers](user-guide.md#simplify) get to it.

## Find a smallest CNF

[`minimal_cnf`](minimization.md#normal_form.minimization.minimal_cnf) finds a smallest CNF that is
[equivalent](theory.md#truth-assignments-and-satisfiability) to yours. Here,
[`reduce_cnf`](cnf_simplify.md#normal_form.cnf_simplify.reduce_cnf) can't simplify the CNF, but
there is a shorter one:

```pycon
>>> from normal_form.cnf import Cnf, cnf
>>> from normal_form.cnf_simplify import reduce_cnf
>>> from normal_form.minimization import minimal_cnf
>>> x: Cnf = cnf([[-1, -2, 3], [1, -2], [-1, 2], [1, 2, 3]])
>>> reduce_cnf(x) == x
True
>>> print(minimal_cnf(x))
Cnf({Clause({-2, 1}), Clause({-1, 2}), Clause({3})})

```

<figure class="fig">
<div class="plots">
<div>
<p>From <code>reduce_cnf</code></p>
--8<-- "docs/assets/figures/plot-smallest-reduced.svg"
</div>
<div>
<p>From <code>minimal_cnf</code></p>
--8<-- "docs/assets/figures/plot-smallest.svg"
</div>
</div>
<figcaption><strong>Figure 1. Two equivalent CNFs.</strong> The variables 1, 2 and 3 are shown as a, b and c. Both CNFs say that a and b have the same value and that c is true. The one on the right says it with one clause fewer.</figcaption>
</figure>

There can be several smallest CNFs. You get one of them, and the same one on every run. Another
version of normal-form or PySAT may choose a different one.

## What smallest means

You can choose what to make as small as possible, with `cost`:

- `cost="clauses"` finds the fewest clauses. If there is a tie, it finds the fewest literals in
  total. This is the default.
- `cost="literals"` finds the fewest literals in total. If there is a tie, it finds the fewest
  clauses.

The two costs give the same sizes for every [Boolean function](theory.md#boolean-functions) of up to four variables. With five
variables they can differ:

```pycon
>>> y: Cnf = cnf(
...     [[1, 3, 4, -5], [1, -2, 3, 5], [-1, 3, 4, 5], [-1, -2, 4, -5], [2, -3], [2, -4], [-3, -4]]
... )
>>> def size(f: Cnf) -> tuple[int, int]:
...     """Count the clauses, and the literals in total."""
...     return len(f), sum(map(len, f))
>>> size(minimal_cnf(y, cost="clauses"))
(7, 22)
>>> size(minimal_cnf(y, cost="literals"))
(8, 21)

```

If the CNF has the same value under every assignment, the answer is `TRUE_CNF` or `FALSE_CNF`.

## List a smallest CNF for every function

A CNF on $n$ variables describes a [Boolean function](theory.md#boolean-functions): it gives true or false
for each of the $2^n$ assignments. There are $2^{2^n}$ such functions.
[`minimal_cnfs`](minimization.md#normal_form.minimization.minimal_cnfs) lists a smallest CNF for each
one:

```pycon
>>> from normal_form.minimization import minimal_cnfs
>>> for f in minimal_cnfs(1):
...     print(f)
Cnf({Clause({Bool.TRUE})})
Cnf({Clause({1})})
Cnf({Clause({-1})})
Cnf({Clause({Bool.FALSE})})
>>> len(list(minimal_cnfs(3)))
256

```

Many of these functions are the same up to renaming variables and flipping their signs, so their
smallest CNFs have the same size. With `up_to_renaming=True` you get one function from each class.
This needs one [extra package](user-guide.md#install), the same one as `isomorphism`:

```pycon
>>> len(list(minimal_cnfs(3, up_to_renaming=True)))
22

```

| Variables | Functions | Classes |
| ---: | ---: | ---: |
| 1 | 4 | 3 |
| 2 | 16 | 6 |
| 3 | 256 | 22 |
| 4 | 65,536 | 402 |
| 5 | 4,294,967,296 | 1,228,158 |

You can list all the functions of up to 4 variables, which takes seconds. You can list the classes
for up to 5 variables. [Counting CNFs](counting.md) explains the number of classes.

## How it works

A clause is an *implicate* of a CNF if it is true whenever the CNF is true. It is a *prime
implicate* if no shorter clause inside it is an implicate too. For example, the prime implicates
of $(1) \wedge (\neg 1 \vee 2)$ are $(1)$ and $(2)$.

That is the definition. It is useful because of this fact:

**Every clause of a smallest CNF is a prime implicate.** To see why, suppose that some clause is
not prime. It is an implicate, because every clause of a CNF is. So there is a shorter implicate
inside it. Put that one in its place. The new CNF is still equivalent, it has no more clauses than
before, and it has fewer literals. So the CNF that we started with was not a smallest one.

This means that we can ignore all other clauses when we look for a smallest CNF. The only exceptions
are `TRUE_CNF` and `FALSE_CNF`, which `minimal_cnf` handles separately.

So there are two steps:

1. **Find all the prime implicates.** This uses the
   [truth table](https://mathworld.wolfram.com/TruthTable.html) of the CNF. A clause is an
   implicate if the CNF is false on every assignment that makes the clause false.
2. **Choose the cheapest ones that are enough.** Each assignment that makes the CNF false must make
   at least one chosen clause false. This is a
   [set-cover problem](https://en.wikipedia.org/wiki/Set_cover_problem).
   [PySAT](https://pysathq.github.io/)'s MaxSAT solver RC2 finds an exact answer.

The first step is what the
[Quine–McCluskey algorithm](https://en.wikipedia.org/wiki/Quine%E2%80%93McCluskey_algorithm) does,
but for CNFs instead of DNFs. For the second step, that algorithm is often taught with
[Petrick's method](https://en.wikipedia.org/wiki/Petrick%27s_method).

## How long it takes

`minimal_cnf` accepts up to 14 variables, and raises an error if there are more. Variables that
[`tauto_reduce`](cnf.md#normal_form.cnf.tauto_reduce) removes don't count.

These times are in milliseconds, on a 4-core Intel Xeon cloud machine. Yours will differ. A *random function* is false on a random half
of the assignments. A *random 3-CNF* has two clauses of three literals for each variable.

| Input | Number tried | Median | Longest |
| --- | ---: | ---: | ---: |
| Random function, 4 variables | 50 | 0.20 | 0.6 |
| Random function, 6 variables | 50 | 0.59 | 1.0 |
| Random function, 8 variables | 50 | 2.5 | 4.9 |
| Random function, 10 variables | 5 | 660 | 870 |
| Random 3-CNF, 8 variables | 30 | 1.2 | 1.9 |
| Random 3-CNF, 10 variables | 30 | 4.3 | 8.2 |
| Random 3-CNF, 12 variables | 30 | 31 | 48 |
| Random 3-CNF, 14 variables | 20 | 310 | 400 |

The second step can be much slower for some inputs. The hard ones are false on most assignments, in
no regular pattern. Of 30 random functions of 8 variables that are false on 90% of the assignments,
most took about 20 ms, but one took 19 seconds. With 9
variables, some were not finished after 50 seconds.

## How close the simplifiers get

`reduce_cnf` is fast, but it only merges pairs of clauses and drops redundant ones. To see how much
that misses, this table compares it with the true minimum on every function of up to four variables.
Each function starts as its longest CNF, with one clause for each assignment that makes it false.
The function that is always true is left out, since it has no such clause.

| Variables | 1 | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: |
| Functions | 3 | 15 | 255 | 65,535 |
| Average clauses at the start | 1.33 | 2.13 | 4.02 | 8.00 |
| Average clauses after `reduce_cnf` | 1.00 | 1.40 | 2.41 | 4.49 |
| Average clauses in a smallest CNF | 1.00 | 1.40 | 2.32 | 4.13 |
| Average literals after `reduce_cnf` | 1.00 | 2.20 | 5.82 | 14.92 |
| Average literals in a smallest CNF | 1.00 | 1.93 | 4.78 | 11.70 |
| `reduce_cnf` reached the fewest clauses | 100% | 100% | 91% | 69% |
| `reduce_cnf` reached the smallest size | 100% | 73% | 41% | 13% |
| Most extra clauses after `reduce_cnf` | 0 | 0 | 1 | 3 |

So `reduce_cnf` often finds the fewest clauses, but its clauses tend to be longer than they need to
be. One reason is that it uses each clause in only one merge. $(1 \vee 2) \wedge (1 \vee \neg 2) \wedge
(\neg 1 \vee 2)$ is equivalent to $(1) \wedge (2)$, but both merges need the clause $(1 \vee 2)$.

[`tautologically_reduce_cnf`](cnf.md#normal_form.cnf.tautologically_reduce_cnf) leaves all of these
CNFs as they are. It never merges clauses, and no clause here is inside another one.

This code gives the numbers for three variables:

```pycon
>>> from itertools import compress, product
>>> from normal_form.cnf import tautologically_reduce_cnf
>>> clauses: list[tuple[int, ...]] = [(a, b, c) for a in (1, -1) for b in (2, -2) for c in (3, -3)]
>>> functions: list[Cnf] = [
...     cnf(compress(clauses, chosen)) for chosen in product((0, 1), repeat=8) if any(chosen)
... ]
>>> all(tautologically_reduce_cnf(f) == f for f in functions)
True
>>> reduced: list[tuple[int, int]] = [size(reduce_cnf(f)) for f in functions]
>>> smallest: list[tuple[int, int]] = [size(minimal_cnf(f)) for f in functions]
>>> len(functions), sum(r == s for r, s in zip(reduced, smallest))
(255, 105)
>>> sum(r[0] == s[0] for r, s in zip(reduced, smallest))
231
>>> max(r[0] - s[0] for r, s in zip(reduced, smallest))
1
>>> [round(sum(column) / 255, 2) for column in zip(*reduced, strict=True)]
[2.41, 5.82]
>>> [round(sum(column) / 255, 2) for column in zip(*smallest, strict=True)]
[2.32, 4.78]

```
