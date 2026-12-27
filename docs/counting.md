# Counting CNFs

This page counts the CNFs on a small number of variables: all of them, those that are
satisfiable, those that are unsatisfiable, and those that are different up to renaming. Each
count comes with a short proof, and with code that you can run.

Throughout this page:

- $n$ is the number of variables. A CNF *on* $n$ variables uses all of them, unless the text says
  "at most".
- $k$ is the number of literals in each clause, exactly. "Any" means that clauses of different
  sizes can appear together.
- Clauses don't hold the constants `TRUE` and `FALSE`, or a variable together with its negation.
- A CNF is a set of clauses, so order and repeats don't matter.

[The table of results](#all-the-counts) comes after the steps that lead to it.

## Step 1: count the clauses

**With any number of literals, there are $3^n - 1$ clauses.** Each variable is absent from the
clause, positive in it or negated in it. That gives $3^n$ choices, and one of them is the empty
clause, which is not allowed.

**With exactly $k$ literals, there are $2^k \binom{n}{k}$ clauses.** Choose the $k$ variables,
then choose a sign for each.

Write $M_n$ for the number of clauses, in either case. For example, with $k = 2$ and $n = 3$
there are $M_3 = 4 \cdot 3 = 12$ clauses.

## Step 2: count the sets of clauses

Each clause is in the set or not, so there are $2^{M_n}$ sets of clauses on *at most* $n$
variables. This includes the empty set.

To count those that use *all* $n$ variables, remove the sets that miss some variable. If a set
misses a given group of $n - j$ variables, it is a set of clauses on the other $j$ variables.
There are $\binom{n}{j}$ such groups, so by
[inclusion–exclusion](https://en.wikipedia.org/wiki/Inclusion%E2%80%93exclusion_principle)
the number of CNFs on $n$ variables is

$$T_n = \sum_{j=0}^{n} (-1)^{n-j} \binom{n}{j} \, 2^{M_j}.$$

For example, take $k = 2$ and $n = 3$. Then $M_0 = M_1 = 0$, $M_2 = 4$ and $M_3 = 12$, so
$T_3 = 2^{12} - 3 \cdot 2^4 + 3 \cdot 2^0 - 2^0 = 4096 - 48 + 3 - 1 = 4050$.

```pycon
>>> from collections.abc import Callable
>>> from math import comb
>>> def clause_count(n: int, k: int | None) -> int:
...     return 3**n - 1 if k is None else 2**k * comb(n, k)
>>> def using_all(at_most: Callable[[int], int], n: int) -> int:
...     """Turn a count for at most n variables into one for exactly n."""
...     return sum((-1) ** (n - j) * comb(n, j) * at_most(j) for j in range(n + 1))
>>> def total(n: int, k: int | None = None) -> int:
...     return using_all(lambda j: 2 ** clause_count(j, k), n)
>>> total(3, k=2)
4050
>>> [total(n) for n in (1, 2, 3)]
[3, 249, 67108107]

```

## Step 3: count the unsatisfiable ones

There are $2^n$ assignments. A set of clauses is unsatisfiable when no assignment satisfies all
of its clauses. Inclusion–exclusion works here too, this time over assignments:

1. Take a set $S$ of assignments. Let $c(S)$ be the number of clauses that are true under *every*
   assignment in $S$.
2. Every assignment in $S$ satisfies a set of clauses exactly when the set is made of those
   $c(S)$ clauses only. So there are $2^{c(S)}$ such sets of clauses.
3. Add these numbers up with alternating signs. What is left is the number of sets of clauses
   that *no* assignment satisfies:

$$U_n = \sum_{S} (-1)^{|S|} \, 2^{c(S)}, \qquad S \text{ ranging over all sets of assignments.}$$

This counts sets of clauses on at most $n$ variables. For exactly $n$ variables, use the same
sum over $j$ as in Step 2, with $U_j$ in place of $2^{M_j}$. The satisfiable CNFs are the rest.

For example, take $n = 1$. The clauses are $(1)$ and $(\neg 1)$, and variable 1 is true or false:

| $S$ | Clauses true under all of $S$ | $c(S)$ | Term |
| --- | --- | --- | --- |
| no assignments | $(1)$ and $(\neg 1)$ | 2 | $+2^2 = 4$ |
| 1 is true | $(1)$ | 1 | $-2^1 = -2$ |
| 1 is false | $(\neg 1)$ | 1 | $-2^1 = -2$ |
| both | none | 0 | $+2^0 = 1$ |

The sum is $4 - 2 - 2 + 1 = 1$. The one unsatisfiable CNF on one variable is
$(1) \wedge (\neg 1)$.

In code, a set of assignments is an integer with one bit for each assignment. A clause is true
under all of $S$ when $S$ has no assignment that makes the clause false:

```pycon
>>> from itertools import product
>>> def false_sets(n: int, k: int | None) -> list[int]:
...     """For each clause, the set of assignments that make it false."""
...     return [
...         sum(
...             1 << bit
...             for bit, values in enumerate(product((1, -1), repeat=n))
...             if all(sign in (0, -value) for sign, value in zip(signs, values))
...         )
...         for signs in product((0, 1, -1), repeat=n)  # 0 means "absent".
...         if any(signs) and k in (None, n - signs.count(0))
...     ]
>>> def unsat_at_most(n: int, k: int | None) -> int:
...     clauses: list[int] = false_sets(n, k)
...     return sum(
...         (-1) ** s.bit_count() * 2 ** sum(not s & false_set for false_set in clauses)
...         for s in range(2**2**n)
...     )
>>> def unsat(n: int, k: int | None = None) -> int:
...     return using_all(lambda j: unsat_at_most(j, k), n)
>>> [unsat(n) for n in (1, 2, 3)]
[1, 159, 63366545]
>>> unsat(4, k=2), total(4, k=2) - unsat(4, k=2)
(13720713, 3040212)

```

### Reaching five variables

The sum has $2^{2^n}$ terms: 65,536 for $n = 4$, but about 4 billion for $n = 5$. For $n = 5$,
split $S$ into the part $A$ where the last variable is true and the part $B$ where it is false.
Both are sets of assignments of the other four variables. A clause that has the last variable
depends only on $A$ or only on $B$, and any other clause depends only on $A \cup B$. So

$$c(S) = h(A) + h(B) + g(A \cup B),$$

where $h(A)$ counts the clauses on four variables, including the empty clause if it has the right
size, that stay true under all of $A$ after the last variable is removed from them, and $g$ counts
the clauses without the last variable. Group the terms by $C = A \cup B$:

$$U_5 = \sum_C 2^{g(C)} \sum_{A \cup B = C} w(A) \, w(B), \qquad w(A) = (-1)^{|A|} \, 2^{h(A)}.$$

Let $W(C)$ be the sum of $w(A)$ over all $A \subseteq C$. Then $W(C)^2$ is the sum of
$w(A) \, w(B)$ over all $A$ and $B$ with $A \cup B \subseteq C$, and
[Möbius inversion](https://en.wikipedia.org/wiki/M%C3%B6bius_inversion_formula) turns that into
the inner sum. All of this takes only a few passes over the 65,536 sets $C$.

## All the counts

"Share" is the percentage of the CNFs that are unsatisfiable. Numbers with more than 13 digits
are rounded.

| $k$ | $n$ | CNFs | Satisfiable | Unsatisfiable | Share |
| --- | --- | --- | --- | --- | --- |
| any | 1 | 3 | 2 | 1 | 33.33% |
| any | 2 | 249 | 90 | 159 | 63.86% |
| any | 3 | 67,108,107 | 3,741,562 | 63,366,545 | 94.42% |
| any | 4 | $1.21 \times 10^{24}$ | $5.85 \times 10^{20}$ | $1.21 \times 10^{24}$ | 99.95% |
| any | 5 | $7.07 \times 10^{72}$ | $1.05 \times 10^{65}$ | $7.07 \times 10^{72}$ | > 99.99% |
| 1 | 1 | 3 | 2 | 1 | 33.33% |
| 1 | 2 | 9 | 4 | 5 | 55.56% |
| 1 | 3 | 27 | 8 | 19 | 70.37% |
| 1 | 4 | 81 | 16 | 65 | 80.25% |
| 1 | 5 | 243 | 32 | 211 | 86.83% |
| 2 | 2 | 15 | 14 | 1 | 6.67% |
| 2 | 3 | 4,050 | 2,354 | 1,696 | 41.88% |
| 2 | 4 | 16,760,925 | 3,040,212 | 13,720,713 | 81.86% |
| 2 | 5 | 1,099,427,782,500 | 28,679,086,706 | 1,070,748,695,794 | 97.39% |
| 2 | 6 | $1.15 \times 10^{18}$ | $2.03 \times 10^{15}$ | $1.15 \times 10^{18}$ | 99.82% |
| 3 | 3 | 255 | 254 | 1 | 0.39% |
| 3 | 4 | 4,294,966,275 | 2,573,598,528 | 1,721,367,747 | 40.08% |
| 3 | 5 | $1.21 \times 10^{24}$ | $3.58 \times 10^{22}$ | $1.17 \times 10^{24}$ | 97.04% |
| 4 | 4 | 65,535 | 65,534 | 1 | < 0.01% |
| 4 | 5 | $1.21 \times 10^{24}$ | $7.38 \times 10^{23}$ | $4.71 \times 10^{23}$ | 38.98% |
| 5 | 5 | 4,294,967,295 | 4,294,967,294 | 1 | < 0.01% |

<figure class="fig">
--8<-- "docs/assets/figures/unsat-share.svg"
<figcaption><strong>Figure 1. The unsatisfiable share grows with the number of variables.</strong> Each bar shows all the CNFs with exactly <em>k</em> literals in each clause, on <em>n</em> variables. The number beside it is the unsatisfiable share, from the table above.</figcaption>
</figure>

## Cases with a simple formula

**One literal per clause ($k = 1$).** There are $3^n$ CNFs, and $2^n$ of them are satisfiable.
Each variable must appear, so its clauses are $(x)$ alone, $(\neg x)$ alone, or both. The CNF is
satisfiable when no variable has both.

**As many literals as variables ($k = n$).** There are $2^{2^n} - 1$ CNFs, and only one is
unsatisfiable. Each clause has every variable, so exactly one assignment makes it false, and a
different one for each clause. To rule out all $2^n$ assignments you need all $2^n$ clauses.

**Fewer than $2^k$ clauses.** A CNF with $k$ literals in each clause and fewer than $2^k$ clauses
is always satisfiable. Each clause is false under $2^{n-k}$ of the assignments, so fewer than
$2^k$ clauses can't rule out all $2^n$.

**Many variables.** For each fixed $k$, almost all CNFs are unsatisfiable when $n$ is large. For
$k = 1$, the satisfiable share is $(2/3)^n$. For $k \geq 2$, fix one assignment. It makes
$\binom{n}{k}$ clauses false, one for each choice of $k$ variables. It satisfies a set of clauses
only when all of these are missing, which is a fraction $2^{-\binom{n}{k}}$ of the sets. There
are $2^n$ assignments, so at most a fraction $2^{n - \binom{n}{k}}$ of the sets of clauses are
satisfiable, and this goes to 0 as $n$ grows. (Almost all sets of clauses use every variable, so
it doesn't matter which of the two counts you take.)

This is because the count includes CNFs of every length, and most of them are long. Work on
random $k$-SAT usually fixes the number of clauses for each variable instead, which gives a
different picture.

## Counting up to renaming

Two CNFs are [isomorphic](theory.md#terms-that-are-not-standard-everywhere) if renaming variables
and flipping their signs turns one into the other. There are $2^n \, n!$ ways to rename and flip
$n$ variables. To count the classes of isomorphic CNFs, use
[Burnside's lemma](https://en.wikipedia.org/wiki/Burnside%27s_lemma): the number of classes is the
average, over all these ways, of the number of CNFs that the renaming leaves unchanged.

1. A renaming $g$ moves the clauses around in cycles. It leaves a set of clauses unchanged when
   the set has all or none of each cycle. So if there are $z(g)$ cycles, it leaves $2^{z(g)}$
   sets unchanged.
2. Hence the number of classes on at most $n$ variables is
   $B_n = \frac{1}{2^n \, n!} \sum_g 2^{z(g)}$.
3. The number of classes on exactly $n$ variables is $B_n - B_{n-1}$, because a CNF that misses a
   variable can be renamed to use only the first $n - 1$.

For example, take $n = 1$. Changing nothing gives 2 cycles, one for each clause. Flipping the
variable swaps the two clauses, which gives 1 cycle. So $B_1 = (2^2 + 2^1) / 2 = 3$. Since
$B_0 = 1$ (the empty set), there are $3 - 1 = 2$ classes: that of $(1)$, and that of
$(1) \wedge (\neg 1)$.

```pycon
>>> from itertools import permutations
>>> from math import factorial
>>> def cycle_count(order: tuple[int, ...], flips: tuple[int, ...], k: int | None) -> int:
...     """Count the cycles of clauses under one way to rename and flip."""
...     n: int = len(order)
...     left: set[tuple[int, ...]] = {
...         signs
...         for signs in product((0, 1, -1), repeat=n)
...         if any(signs) and k in (None, n - signs.count(0))
...     }
...     cycles: int = 0
...     while left:
...         cycles += 1
...         signs: tuple[int, ...] = next(iter(left))
...         while signs in left:
...             left.remove(signs)
...             signs = tuple(signs[i] * flip for i, flip in zip(order, flips))
...     return cycles
>>> def classes_at_most(n: int, k: int | None) -> int:
...     return sum(
...         2 ** cycle_count(order, flips, k)
...         for order in permutations(range(n))
...         for flips in product((1, -1), repeat=n)
...     ) // (2**n * factorial(n))
>>> def classes(n: int, k: int | None = None) -> int:
...     return classes_at_most(n, k) - classes_at_most(n - 1, k)
>>> [classes(n) for n in (1, 2, 3)]
[2, 48, 1426093]
>>> [classes(n, k=2) for n in (2, 3, 4)]
[5, 138, 48983]

```

To count only the unsatisfiable classes, combine this with Step 3. For each renaming, replace the
$2^{z(g)}$ sets by the unsatisfiable ones among them. The formula for $U_n$ gives that number, if
$c(S)$ counts the cycles whose clauses are all true under every assignment in $S$.

### Minimally unsatisfiable CNFs

A CNF is [minimally unsatisfiable](theory.md#terms-that-are-not-standard-everywhere) if it is
unsatisfiable, but removing any clause makes it satisfiable. The steps above don't give a formula
for these. Instead,
[`enumerate_cnfs`](isomorphism.md#normal_form.isomorphism.enumerate_cnfs) lists one from each
class:

```pycon
>>> from normal_form.isomorphism import enumerate_cnfs
>>> [len(list(enumerate_cnfs(n, minimally_unsat=True))) for n in (1, 2, 3)]
[1, 3, 39]
>>> [len(list(enumerate_cnfs(n, k=2, minimally_unsat=True))) for n in (2, 3, 4, 5, 6)]
[1, 4, 11, 27, 66]

```

Use `max_clause_size` to allow clauses of at most that many literals:

```pycon
>>> [len(list(enumerate_cnfs(n, max_clause_size=2, minimally_unsat=True))) for n in (1, 2, 3)]
[1, 3, 7]

```

[`plot_matrix`](plots.md) draws them as grids. Each row is one clause, and variables 1, 2 and 3 are shown as the
letters a, b and c. These are all the classes on one and two variables:

<figure class="fig">
<div class="plots even">
<div>
<p><span class="arithmatex">\(n = 1\)</span></p>
--8<-- "docs/assets/figures/plot-minimal-1-any-1.svg"
</div>
<div>
<p><span class="arithmatex">\(n = 2\)</span>, first</p>
--8<-- "docs/assets/figures/plot-minimal-2-any-1.svg"
</div>
<div>
<p><span class="arithmatex">\(n = 2\)</span>, second</p>
--8<-- "docs/assets/figures/plot-minimal-2-any-2.svg"
</div>
<div>
<p><span class="arithmatex">\(n = 2\)</span>, third</p>
--8<-- "docs/assets/figures/plot-minimal-2-any-3.svg"
</div>
</div>
<figcaption><strong>Figure 2. Every minimally unsatisfiable CNF on one or two variables.</strong> Every clause is highlighted, because removing any of them makes the CNF satisfiable. There is one CNF from each class. The others in the class come from renaming the variables and flipping their signs.</figcaption>
</figure>

With three variables and exactly two literals in each clause, there are four classes:

<figure class="fig">
<div class="plots even">
<div>
<p>Four clauses</p>
--8<-- "docs/assets/figures/plot-minimal-3-2-1.svg"
</div>
<div>
<p>Five clauses</p>
--8<-- "docs/assets/figures/plot-minimal-3-2-2.svg"
</div>
<div>
<p>Five clauses</p>
--8<-- "docs/assets/figures/plot-minimal-3-2-3.svg"
</div>
<div>
<p>Six clauses</p>
--8<-- "docs/assets/figures/plot-minimal-3-2-4.svg"
</div>
</div>
<figcaption><strong>Figure 3. Every minimally unsatisfiable CNF with <span class="arithmatex">\(k = 2\)</span> and <span class="arithmatex">\(n = 3\)</span>.</strong> In the first one, c must be true because of the clauses with a, and false because of the clauses with b.</figcaption>
</figure>

Two cases have a short proof. For $k = 1$, the only one is $(1) \wedge (\neg 1)$, because an
unsatisfiable CNF must have both clauses of some variable, and those two are enough. For $k = n$,
the only one is the CNF with all $2^n$ clauses, since that is the only unsatisfiable one.

<figure class="fig">
--8<-- "docs/assets/figures/plot-minimal-3-3-1.svg"
<figcaption><strong>Figure 4. All eight clauses on three variables.</strong> This is the only unsatisfiable CNF with <span class="arithmatex">\(k = n = 3\)</span>. Each assignment makes exactly one of the rows false, so all eight are highlighted.</figcaption>
</figure>

### All the classes

A dash means that we haven't computed the number.

| $k$ | $n$ | Classes | Satisfiable | Unsatisfiable | Minimally unsatisfiable |
| --- | --- | --- | --- | --- | --- |
| any | 1 | 2 | 1 | 1 | 1 |
| any | 2 | 48 | 16 | 32 | 3 |
| any | 3 | 1,426,093 | 80,307 | 1,345,786 | 39 |
| any | 4 | $3.15 \times 10^{21}$ | $1.52 \times 10^{18}$ | $3.15 \times 10^{21}$ | 42,220 |
| any | 5 | $1.84 \times 10^{69}$ | – | – | – |
| 1 | 1 | 2 | 1 | 1 | 1 |
| 1 | 2 | 3 | 1 | 2 | 0 |
| 1 | 3 | 4 | 1 | 3 | 0 |
| 1 | 4 | 5 | 1 | 4 | 0 |
| 1 | 5 | 6 | 1 | 5 | 0 |
| 2 | 2 | 5 | 4 | 1 | 1 |
| 2 | 3 | 138 | 72 | 66 | 4 |
| 2 | 4 | 48,983 | 8,767 | 40,216 | 11 |
| 2 | 5 | 293,073,105 | – | – | 27 |
| 2 | 6 | $2.52 \times 10^{13}$ | – | – | 66 |
| 3 | 3 | 21 | 20 | 1 | 1 |
| 3 | 4 | 11,251,300 | 6,737,568 | 4,513,732 | 187 |
| 3 | 5 | $3.15 \times 10^{20}$ | – | – | – |
| 4 | 4 | 401 | 400 | 1 | 1 |
| 4 | 5 | $3.15 \times 10^{20}$ | – | – | – |
| 5 | 5 | 1,228,157 | 1,228,156 | 1 | 1 |

For $k = 1$ there are $n + 1$ classes, because only the number of variables that have both
clauses matters. Just one of them is satisfiable: the one where that number is 0.

## How the numbers were checked

- **Two methods.** For $n \leq 4$, the unsatisfiable counts were also computed without
  inclusion–exclusion. That method adds the clauses one at a time, and keeps track of how many
  sets of clauses rule out each set of assignments.
- **Listing.** For $n \leq 2$, and for $n = 3$ with $k = 2$ or $3$, the tests of normal-form list
  every CNF and compare the classes with those of `enumerate_cnfs`. A separate search also gave
  the 39 minimally unsatisfiable classes on 3 variables. The 42,220 on 4 variables, and the
  numbers for $k = 2$ and $n \geq 4$ and for $k = 3$ and $n = 4$, come from `enumerate_cnfs`
  only.
- **Published values.** Dovgal, de Panafieu and Ravelomanana [1] find a formula for the number of
  satisfiable 2-CNFs. They count CNFs on *at most* $n$ variables, together with the empty one, and
  give 15, 2,397, 3,049,713 and 28,694,311,447 for $n = 2, 3, 4, 5$. Those agree with the table.
  For example, $2354 + 3 \cdot 14 + 1 = 2397$. The row for $k = 2$ and $n = 6$ uses their value,
  2,034,602,766,692,687.
- **Boolean functions.** When $k = n$, a CNF is the same thing as a [Boolean function](theory.md#boolean-functions) that is not
  always true: the clauses match the assignments that make it false. So the numbers of classes,
  5, 21, 401 and 1,228,157, are one less than the numbers of Boolean functions up to renaming and
  flipping inputs, which are 6, 22, 402 and 1,228,158 [2].

## Related results

- **Smallest CNFs.** [Smallest CNFs](smallest-cnfs.md) finds one for each Boolean function, instead
  of counting all the CNFs for it.
- **Functions instead of formulas.** Different CNFs can be equivalent, so there are fewer Boolean
  functions with a $k$-CNF than there are $k$-CNFs. Balogh, Dong, Lidický, Mani and Zhao [3] prove
  that, for each fixed $k$, almost all of these functions are *unate*: they become monotone after
  flipping some variables.
- **Minimally unsatisfiable 2-CNFs.** Abbasizanjani and Kullmann [4] classify them. The
  *deficiency* $d$ is the number of clauses minus the number of variables. For each fixed $d$, they
  prove that the number of classes grows like $n^{3d - 1}$. Their 2-CNFs can also have clauses of
  one literal.

## References

1. S. Dovgal, É. de Panafieu and V. Ravelomanana,
   [*Exact enumeration of satisfiable 2-SAT formulae*](https://arxiv.org/abs/2108.08067), 2021.
2. The On-Line Encyclopedia of Integer Sequences, [A000616](https://oeis.org/A000616).
3. J. Balogh, D. Dong, B. Lidický, N. Mani and Y. Zhao,
   [*Nearly all k-SAT functions are unate*](https://arxiv.org/abs/2209.04894), 2022.
4. H. Abbasizanjani and O. Kullmann,
   [*Classification of minimally unsatisfiable 2-CNFs*](https://arxiv.org/abs/2003.03639), 2020.
