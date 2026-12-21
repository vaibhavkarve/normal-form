# Solved examples

Five small problems, each worked from start to finish. Every line of output on this page is
checked by the test suite. If a word is unfamiliar, look in [Theory](theory.md#terminology).

```pycon
>>> from normal_form import oracle
>>> from normal_form.cnf import Bool, Cnf, assign, cnf, tauto_reduce, variable
>>> from normal_form.cnf_simplify import reduce_cnf, reduce_distance_one_clauses
>>> from normal_form.prop import cnf_and_cnf, neg_cnf
>>> from normal_form.sat import cnf_bruteforce_satcheck

```

## 1. Simplify, then solve

Take six clauses over six variables:

$$(1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (1 \vee \neg 2) \wedge
(4 \vee 5) \wedge (4 \vee 5 \vee \neg 6) \wedge (6 \vee \neg 6)$$

```pycon
>>> x: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2], [4, 5], [4, 5, -6], [6, -6]])

```

**Step 1: tautological reduction.** $(6 \vee \neg 6)$ is always true, so it goes. $(4 \vee 5)$
subsumes $(4 \vee 5 \vee \neg 6)$, so that goes too.

```pycon
>>> step1: Cnf = tauto_reduce(x)
>>> print(step1)
Cnf({Clause({-3, 1, 2}), Clause({-2, 1}), Clause({1, 2, 3}), Clause({4, 5})})

```

**Step 2: distance-one merging.** $(1 \vee 2 \vee 3)$ and $(1 \vee 2 \vee \neg 3)$ merge into
$(1 \vee 2)$, which then merges with $(1 \vee \neg 2)$ into $(1)$.

```pycon
>>> step2: Cnf = reduce_distance_one_clauses(step1)
>>> print(step2)
Cnf({Clause({1}), Clause({4, 5})})

```

**Step 3: solve.** What is left is easy to read: make 1 true, and at least one of 4 and 5.

```pycon
>>> cnf_bruteforce_satcheck(step2)
{1: <Bool.TRUE: 'T'>, 4: <Bool.TRUE: 'T'>, 5: <Bool.TRUE: 'T'>}

```

**Check.** Each step kept the formula equivalent, so this also satisfies the original. Variables
2, 3 and 6 can be anything.

```pycon
>>> oracle.equivalent(x, step2)
True
>>> oracle.is_model(x, cnf_bruteforce_satcheck(step2))
True

```

## 2. Prove a CNF unsatisfiable by merging

These are all four clauses over two variables:

$$(1 \vee 2) \wedge (1 \vee \neg 2) \wedge (\neg 1 \vee 2) \wedge (\neg 1 \vee \neg 2)$$

The first two merge into $(1)$ and the last two into $(\neg 1)$. Those two contradict each other,
so the CNF is unsatisfiable, and the simplifier alone proves it:

```pycon
>>> y: Cnf = cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]])
>>> print(reduce_distance_one_clauses(y))
Cnf({Clause({Bool.FALSE})})
>>> cnf_bruteforce_satcheck(y)
False

```

## 3. Prove a CNF unsatisfiable by cases

Can three pigeons sit in two holes with no sharing? Let variable $2p + h$ mean "pigeon $p$ is in
hole $h$", for $p = 0, 1, 2$ and $h = 1, 2$. The first three clauses say that each pigeon sits
somewhere, and the other six that no two pigeons share a hole.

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

Simplification finds nothing to do here:

```pycon
>>> reduce_cnf(pigeons) == pigeons
True

```

So split into two cases on variable 1. **Suppose 1 is true**: pigeon 0 is in hole 1.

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

That forces both of them into hole 2, since 4 and 6 must be true. But $(\neg 4 \vee \neg 6)$ says
they can't share it. Make 4 true, and what is left demands both 6 and $\neg 6$:

```pycon
>>> case1 = assign(case1, {variable(4): Bool.TRUE})
>>> print(case1)
Cnf({Clause({-6}), Clause({-2}), Clause({6})})
>>> print(reduce_cnf(case1))
Cnf({Clause({Bool.FALSE})})

```

**Suppose 1 is false**: pigeon 0 is in hole 2, so 2 is true. The same argument with the holes
swapped rules out 4 and 6, and then demands both 5 and $\neg 5$:

```pycon
>>> case2: Cnf = assign(pigeons, {variable(1): Bool.FALSE, variable(2): Bool.TRUE})
>>> case2 = assign(case2, {variable(4): Bool.FALSE, variable(6): Bool.FALSE})
>>> print(assign(case2, {variable(3): Bool.TRUE}))
Cnf({Clause({-5}), Clause({5})})

```

Both cases fail, so there is no way to seat the pigeons:

```pycon
>>> cnf_bruteforce_satcheck(pigeons)
False

```

## 4. Colour a graph

Can you colour the corners of a triangle so that no two neighbours match? Number the variables so
that `colour(v, c)` means "corner $v$ has colour $c$". Each corner needs a colour, and the two
ends of an edge can't both have colour $c$.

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

Two colours aren't enough. In fact the CNF is the pigeonhole formula of example 3, with corners
for pigeons and colours for holes:

```pycon
>>> cnf_bruteforce_satcheck(colouring(TRIANGLE, corners=3, colours=2))
False
>>> colouring(TRIANGLE, corners=3, colours=2) == pigeons
True

```

Three colours are:

```pycon
>>> answer: dict[int, Bool] = cnf_bruteforce_satcheck(colouring(TRIANGLE, corners=3, colours=3))
>>> [v for v, value in answer.items() if value is Bool.TRUE]
[1, 5, 9]

```

Variables 1, 5 and 9 are `colour(1, 1)`, `colour(2, 2)` and `colour(3, 3)`: each corner gets its
own colour.

## 5. Check that an argument is valid

"If it rains, the grass is wet. If the grass is wet, my shoes get muddy. So if it rains, my shoes
get muddy." With 1 for rain, 2 for wet grass and 3 for muddy shoes, "if $a$ then $b$" is the
clause $\neg a \vee b$.

An argument is valid when the premises can't all be true while the conclusion is false. So add
the *negation* of the conclusion to the premises, and check that the result is unsatisfiable:

```pycon
>>> premises: Cnf = cnf([[-1, 2], [-2, 3]])
>>> conclusion: Cnf = cnf([[-1, 3]])
>>> print(neg_cnf(conclusion))
Cnf({Clause({-3}), Clause({1})})
>>> cnf_bruteforce_satcheck(cnf_and_cnf(premises, neg_cnf(conclusion)))
False

```

The argument is valid. The converse, "if my shoes get muddy, it rains", isn't, and the
satisfying assignment is a counterexample: muddy shoes without rain. Variable 2 is missing, so it
makes no difference whether the grass is wet.

```pycon
>>> converse: Cnf = cnf([[-3, 1]])
>>> cnf_bruteforce_satcheck(cnf_and_cnf(premises, neg_cnf(converse)))
{1: <Bool.FALSE: 'F'>, 3: <Bool.TRUE: 'T'>}

```
