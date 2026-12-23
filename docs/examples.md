# Solved examples

This page solves five small problems, each from start to finish. The test suite checks every
line of output on this page. If a word is unfamiliar, look in [Theory](theory.md#terminology).

The examples use these imports:

```pycon
>>> from normal_form import oracle
>>> from normal_form.cnf import Bool, Cnf, assign, cnf, tauto_reduce, variable
>>> from normal_form.cnf_simplify import reduce_cnf, reduce_distance_one_clauses
>>> from normal_form.prop import cnf_and_cnf, neg_cnf
>>> from normal_form.sat import SatResult, cnf_bruteforce_satcheck

```

## 1. Simplify, then solve

Take six clauses over six variables:

$$(1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (1 \vee \neg 2) \wedge
(4 \vee 5) \wedge (4 \vee 5 \vee \neg 6) \wedge (6 \vee \neg 6)$$

```pycon
>>> x: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2], [4, 5], [4, 5, -6], [6, -6]])

```

**Step 1: [tautological reduction](theory.md#tautological-reduction).** The clause $(6 \vee \neg 6)$ is always true, so it is
removed. The clause $(4 \vee 5)$ [subsumes](theory.md#subsumption) $(4 \vee 5 \vee \neg 6)$: every literal of the first
is also in the second. This makes the second clause redundant, so it is removed too.

```pycon
>>> step1: Cnf = tauto_reduce(x)
>>> print(step1)
Cnf({Clause({-3, 1, 2}), Clause({-2, 1}), Clause({1, 2, 3}), Clause({4, 5})})

```

**Step 2: [distance-one merging](theory.md#distance-one-merging).** Two clauses that differ only in the sign of one variable
merge into the part they share. So $(1 \vee 2 \vee 3)$ and $(1 \vee 2 \vee \neg 3)$ merge into
$(1 \vee 2)$. This new clause then merges with $(1 \vee \neg 2)$ into $(1)$.

```pycon
>>> step2: Cnf = reduce_distance_one_clauses(step1)
>>> print(step2)
Cnf({Clause({1}), Clause({4, 5})})

```

Here are both steps in one picture:

<figure class="fig">
--8<-- "docs/assets/figures/simplify-steps.svg"
<figcaption><strong>Figure 1. From six clauses to two.</strong> Clauses joined by a line merge into one. A dashed box marks a clause that is removed because it adds nothing.</figcaption>
</figure>

**Step 3: solve.** What is left is easy to read: make 1 true, and make at least one of 4 and 5
true.

```pycon
>>> answer: SatResult = cnf_bruteforce_satcheck(step2)
>>> answer
SatCnf(sat_assignment={1: <Bool.TRUE: 'T'>, 4: <Bool.TRUE: 'T'>, 5: <Bool.TRUE: 'T'>})

```

**Check.** Each step kept the formula
[equivalent](theory.md#truth-assignments-and-satisfiability), so this assignment also satisfies the
original CNF. Variables 2, 3 and 6 can take either value.

```pycon
>>> oracle.equivalent(x, step2)
True
>>> if answer:
...     oracle.is_model(x, answer.sat_assignment)
True

```

[`plot_matrix`](plots.md) shows this assignment on the original six clauses, with variables 1 to 6 as the letters
a to f:

<figure class="fig">
--8<-- "docs/assets/figures/plot-six-clauses-solved.svg"
<figcaption><strong>Figure 2. The answer, checked on the original CNF.</strong> Every clause has a tick, so every clause is true. The grey variables have no value, and none is needed.</figcaption>
</figure>

## 2. Prove a CNF unsatisfiable by merging

These are the four clauses that hold each of two variables once:

$$(1 \vee 2) \wedge (1 \vee \neg 2) \wedge (\neg 1 \vee 2) \wedge (\neg 1 \vee \neg 2)$$

The first two merge into $(1)$, and the last two merge into $(\neg 1)$. These two results
contradict each other, so the CNF is unsatisfiable.

<figure class="fig">
--8<-- "docs/assets/figures/refutation.svg"
<figcaption><strong>Figure 3. A proof by merging.</strong> The four clauses merge into <span class="arithmatex">\(1\)</span> and <span class="arithmatex">\(\neg 1\)</span>, which can’t both be true.</figcaption>
</figure>

The simplifier [`reduce_distance_one_clauses`](cnf_simplify.md#normal_form.cnf_simplify.reduce_distance_one_clauses) alone proves it:

```pycon
>>> y: Cnf = cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]])
>>> print(reduce_distance_one_clauses(y))
Cnf({Clause({Bool.FALSE})})
>>> bool(cnf_bruteforce_satcheck(y))
False

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-all-signs.svg"
<figcaption><strong>Figure 4. All four clauses conflict.</strong> The rows are the four ways to choose the signs of a and b, which stand for variables 1 and 2. Whatever values you choose, one of the rows is false.</figcaption>
</figure>

## 3. Prove a CNF unsatisfiable by cases

Can three pigeons sit in two holes if no two pigeons share a hole? The
[pigeonhole principle](https://mathworld.wolfram.com/DirichletsBoxPrinciple.html) says no, and this example proves it for this case. Let variable $2p + h$ mean
"pigeon $p$ is in hole $h$", for $p = 0, 1, 2$ and $h = 1, 2$. The first three clauses say that
each pigeon sits somewhere. The other six say that no two pigeons share a hole.

```pycon
>>> pigeons: Cnf = cnf(
...     [
...         [1, 2],
...         [3, 4],
...         [5, 6],
...         [-1, -3],
...         [-1, -5],
...         [-3, -5],
...         [-2, -4],
...         [-2, -6],
...         [-4, -6],
...     ]
... )

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-pigeons.svg"
<figcaption><strong>Figure 5. Three pigeons and two holes.</strong> Pigeon 0 has the columns a and b, pigeon 1 has c and d, and pigeon 2 has e and f. In each pair, the first column is hole 1 and the second is hole 2. The rows with plus signs give each pigeon a hole, and the rows with minus signs keep two pigeons apart. All nine rows are highlighted, because together they conflict and none of them can be left out.</figcaption>
</figure>

Simplification finds nothing to do here:

```pycon
>>> reduce_cnf(pigeons) == pigeons
True

```

So split the problem into two cases: variable 1 is true, or it is false. In each case, [`assign`](cnf.md#normal_form.cnf.assign)
[puts the value in](theory.md#assigning-variables) and gives back what remains. **Suppose 1 is true**:
pigeon 0 is in hole 1.

```pycon
>>> case1: Cnf = assign(pigeons, {variable(1): Bool.TRUE})
>>> print(case1)
Cnf({Clause({-6, -4}), Clause({-6, -2}), Clause({-5}), Clause({-4, -2}), Clause({-3}), Clause({3, 4}), Clause({5, 6})})

```

Now $(\neg 3)$ and $(\neg 5)$ keep the other two pigeons out of hole 1:

```pycon
>>> case1 = assign(case1, {variable(3): Bool.FALSE, variable(5): Bool.FALSE})
>>> print(case1)
Cnf({Clause({-6, -4}), Clause({-6, -2}), Clause({-4, -2}), Clause({4}), Clause({6})})

```

Now 4 and 6 must be true, so both pigeons are in hole 2. But $(\neg 4 \vee \neg 6)$ says that
they can't share it. If you make 4 true, the clauses that are left require both 6 and $\neg 6$:

```pycon
>>> case1 = assign(case1, {variable(4): Bool.TRUE})
>>> print(case1)
Cnf({Clause({-6}), Clause({-2}), Clause({6})})
>>> print(reduce_cnf(case1))
Cnf({Clause({Bool.FALSE})})

```

**Suppose 1 is false**: pigeon 0 is in hole 2, so 2 is true. The same argument works with the
holes swapped. Now 4 and 6 must be false, so 3 must be true. The clauses that are left require
both 5 and $\neg 5$:

```pycon
>>> case2: Cnf = assign(pigeons, {variable(1): Bool.FALSE, variable(2): Bool.TRUE})
>>> case2 = assign(case2, {variable(4): Bool.FALSE, variable(6): Bool.FALSE})
>>> print(assign(case2, {variable(3): Bool.TRUE}))
Cnf({Clause({-5}), Clause({5})})

```

<figure class="fig">
--8<-- "docs/assets/figures/pigeons.svg"
<figcaption><strong>Figure 6. The two cases.</strong> Wherever pigeon 0 sits, pigeons 1 and 2 must share the other hole (outlined in red).</figcaption>
</figure>

Both cases fail, so there is no way to put the pigeons in the holes. [Testing SAT code](testing-sat-code.md#known-answers)
uses larger formulas of this kind to test solvers:

```pycon
>>> result: SatResult = cnf_bruteforce_satcheck(pigeons)
>>> bool(result)
False

```

Is there a clause that the proof doesn't need? The
[unsatisfiable core](user-guide.md#find-out-why-a-cnf-is-unsatisfiable) holds all nine clauses, so
the answer is no. If you drop any one of them, the pigeons fit:

```pycon
>>> if not result:
...     result.unsat_core() == pigeons
True

```

## 4. Colour a graph

This is a small case of [graph colouring](https://mathworld.wolfram.com/VertexColoring.html). Can you colour the corners of a triangle so that no two neighbours have the same colour? Number
the variables so that `colour(v, c)` means "corner $v$ has colour $c$". Each corner needs a
colour, and the two ends of an edge can't both have colour $c$.

```python
from normal_form.cnf import Cnf, cnf
from normal_form.sat import cnf_bruteforce_satcheck

TRIANGLE: list[tuple[int, int]] = [(1, 2), (2, 3), (1, 3)]


def colouring(edges: list[tuple[int, int]], corners: int, colours: int) -> Cnf:
    def colour(corner: int, c: int) -> int:
        return (corner - 1) * colours + c

    palette: range = range(1, colours + 1)
    some_colour: list[list[int]] = [
        [colour(v, c) for c in palette] for v in range(1, corners + 1)
    ]
    no_clash: list[list[int]] = [
        [-colour(u, c), -colour(v, c)] for u, v in edges for c in palette
    ]
    return cnf(some_colour + no_clash)
```

Two colours aren't enough. In fact, the CNF is the same as the pigeonhole formula of
[example 3](#3-prove-a-cnf-unsatisfiable-by-cases),
with corners instead of pigeons and colours instead of holes:

```pycon
>>> bool(cnf_bruteforce_satcheck(colouring(TRIANGLE, corners=3, colours=2)))
False
>>> colouring(TRIANGLE, corners=3, colours=2) == pigeons
True

```

Three colours are enough:

```pycon
>>> answer = cnf_bruteforce_satcheck(colouring(TRIANGLE, corners=3, colours=3))
>>> if answer:
...     [v for v, value in answer.sat_assignment.items() if value is Bool.TRUE]
[1, 5, 9]

```

Variables 1, 5 and 9 are `colour(1, 1)`, `colour(2, 2)` and `colour(3, 3)`: each corner gets its
own colour.

<figure class="fig">
--8<-- "docs/assets/figures/triangle.svg"
<figcaption><strong>Figure 7. Colouring a triangle.</strong> The number in each corner is its colour. With only two colours, some edge always joins two corners of the same colour.</figcaption>
</figure>

The same answer, on the CNF itself:

<figure class="fig">
--8<-- "docs/assets/figures/plot-colouring.svg"
<figcaption><strong>Figure 8. The colouring as an assignment.</strong> Each corner has three columns, one for each colour: a to c, d to f, and g to i. The three rows with plus signs give each corner a colour. The other nine rows say that neighbours have different colours. All twelve are true.</figcaption>
</figure>

## 5. Check that an argument is valid

Take this argument: "If it rains, the grass is wet. If the grass is wet, my shoes get muddy. So
if it rains, my shoes get muddy." Let variable 1 stand for rain, 2 for wet grass and 3 for
muddy shoes. Then "[if $a$ then $b$](https://en.wikipedia.org/wiki/Material_conditional)" is the clause $\neg a \vee b$.

An argument is [valid](https://en.wikipedia.org/wiki/Validity_(logic)) when the premises can't all be true while the conclusion is false. So add
the *negation* of the conclusion ([`neg_cnf`](prop.md#normal_form.prop.neg_cnf)) to the premises, and check that the result is unsatisfiable:

```pycon
>>> premises: Cnf = cnf([[-1, 2], [-2, 3]])
>>> conclusion: Cnf = cnf([[-1, 3]])
>>> print(neg_cnf(conclusion))
Cnf({Clause({-3}), Clause({1})})
>>> bool(cnf_bruteforce_satcheck(cnf_and_cnf(premises, neg_cnf(conclusion))))
False

```

The CNF is unsatisfiable, so the argument is valid. The [converse](https://en.wikipedia.org/wiki/Converse_(logic)), "if my shoes get muddy, it
rains", does not follow from the premises. The satisfying assignment below is a counterexample:
muddy shoes without rain. Variable 2 is missing from it, so it makes no difference whether the
grass is wet.

```pycon
>>> converse: Cnf = cnf([[-3, 1]])
>>> cnf_bruteforce_satcheck(cnf_and_cnf(premises, neg_cnf(converse)))
SatCnf(sat_assignment={1: <Bool.FALSE: 'F'>, 3: <Bool.TRUE: 'T'>})

```

<figure class="fig">
<div class="plots">
<div>
<p>The argument</p>
--8<-- "docs/assets/figures/plot-argument.svg"
</div>
<div>
<p>The converse</p>
--8<-- "docs/assets/figures/plot-converse.svg"
</div>
</div>
<figcaption><strong>Figure 9. A valid argument and one that is not.</strong> The letters a, b and c stand for rain, wet grass and muddy shoes. For the argument, the premises conflict with the negation of the conclusion. For the converse, a is false and c is true, and every clause is true.</figcaption>
</figure>
