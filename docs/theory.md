# Theory

This page explains the ideas behind normal-form: what a CNF is, what it means for one to be
satisfiable, what each simplification does and why it is safe. It ends with a
[terminology](#terminology) section that says which words are standard in logic and which are
used in a special way here. [Counting CNFs](counting.md) is a separate page.

## Variables, literals, clauses and CNFs

A **[variable](https://en.wikipedia.org/wiki/Propositional_variable)** stands for something that is either true or false. normal-form names variables
with positive integers, as the [DIMACS format](dimacs.md) does: $1, 2, 3, \ldots$

A **[literal](https://mathworld.wolfram.com/Literal.html)** is a variable or its negation. The literal $\neg 3$ is written `-3`.

A **[clause](https://mathworld.wolfram.com/Clause.html)** is a [disjunction](https://mathworld.wolfram.com/Disjunction.html) ("or") of literals, such as $1 \vee 2 \vee \neg 3$. It is true when
at least one of its literals is true.

A formula in **[conjunctive normal form](https://mathworld.wolfram.com/ConjunctiveNormalForm.html)**, or a **CNF**, is a [conjunction](https://mathworld.wolfram.com/Conjunction.html) ("and") of clauses:

$$(1 \vee 2 \vee \neg 3) \wedge (\neg 2 \vee 3 \vee \neg 4) \wedge (\neg 1 \vee 4)$$

It is true when all of its clauses are true. Every formula of [propositional logic](https://mathworld.wolfram.com/PropositionalCalculus.html) is equivalent
to some CNF, and CNFs are what [SAT solvers](https://en.wikipedia.org/wiki/SAT_solver) take as input.

<figure class="fig">
--8<-- "docs/assets/figures/anatomy.svg"
<figcaption><strong>Figure 1. The parts of a CNF.</strong> A CNF is true when every clause is true. A clause is true when at least one of its literals is true.</figcaption>
</figure>

[`plot_matrix`](plots.md) draws the same CNF as a grid, with variables 1 to 4 as the letters a to d:

<figure class="fig">
--8<-- "docs/assets/figures/plot-three-clauses.svg"
<figcaption><strong>Figure 2. The same CNF as a grid.</strong> Each row is a clause and each column is a variable. A plus marks a variable, a minus marks its negation, and a dot means that the variable is not in the clause.</figcaption>
</figure>

The order of clauses, the order of literals in a clause, and repeats of either don't change
what a CNF means. So normal-form stores a clause as a frozen set of literals ([`Clause`](cnf.md#normal_form.cnf.Clause)), and a CNF as a
frozen set of clauses ([`Cnf`](cnf.md#normal_form.cnf.Cnf)). Two CNFs that differ only in order are therefore equal:

```pycon
>>> from normal_form.cnf import Bool, Cnf, cnf, tauto_reduce, variable
>>> print(cnf([[1, 2, -3], [-2, 3, -4], [-1, 4]]))
Cnf({Clause({-4, -2, 3}), Clause({-3, 1, 2}), Clause({-1, 4})})
>>> cnf([[1, 2], [3]]) == cnf([[3], [2, 1, 2]])
True

```

Equality compares the clauses, not the meaning. $(1 \vee 2) \wedge (1 \vee \neg 2)$ and $(1)$
always have the same truth value, but they are different `Cnf` objects:

```pycon
>>> from normal_form import oracle
>>> cnf([[1, 2], [1, -2]]) == cnf([[1]])
False
>>> oracle.equivalent(cnf([[1, 2], [1, -2]]), cnf([[1]]))
True

```

## Truth assignments and satisfiability

A **[truth assignment](https://en.wikipedia.org/wiki/Valuation_(logic))** gives each variable a value, true or false. A CNF with $n$ variables has
$2^n$ truth assignments. An assignment that makes the CNF true is a **[model](https://en.wikipedia.org/wiki/Interpretation_(logic))** of it.

- A CNF is **[satisfiable](https://mathworld.wolfram.com/Satisfiable.html)** if it has at least one model.
- It is **unsatisfiable**, or a **[contradiction](https://mathworld.wolfram.com/Contradiction.html)**, if it has none. The smallest example is
  $(1) \wedge (\neg 1)$.
- It is a **[tautology](https://mathworld.wolfram.com/Tautology.html)** if every assignment is a model. A CNF is a tautology only when each of
  its clauses is a tautology. A clause without [constants](#the-constants-true-and-false) is a
  tautology only when it holds both a literal and its negation, as $1 \vee \neg 1 \vee 2$ does.

So it is easy to see whether a CNF is a tautology. But deciding whether it is satisfiable is
the **[SAT](https://mathworld.wolfram.com/SatisfiabilityProblem.html)** problem, which is [NP-complete](https://mathworld.wolfram.com/NP-CompleteProblem.html). The
[User guide](user-guide.md#check-satisfiability) lists the functions that decide it.

Two formulas can agree in two different senses:

- $F$ and $G$ are **[equivalent](https://en.wikipedia.org/wiki/Logical_equivalence)**, written $F \equiv G$, if every assignment gives them the same
  truth value. They have the same models.
- $F$ and $G$ are **[equisatisfiable](https://en.wikipedia.org/wiki/Equisatisfiability)** if both are satisfiable or both are unsatisfiable. Their
  models can be completely different.

Equivalent formulas are always equisatisfiable, but equisatisfiable formulas don't have to be
equivalent. $(1)$ and $(\neg 1)$ are both satisfiable, yet no assignment makes both true. You can
check this with [`equisatisfiable`](oracle.md#normal_form.oracle.equisatisfiable) and [`equivalent`](oracle.md#normal_form.oracle.equivalent):

```pycon
>>> oracle.equisatisfiable(cnf([[1]]), cnf([[-1]]))
True
>>> oracle.equivalent(cnf([[1]]), cnf([[-1]]))
False

```

<figure class="fig">
--8<-- "docs/assets/figures/agreement.svg"
<figcaption><strong>Figure 3. Equivalent and equisatisfiable CNFs.</strong> Each column is one truth assignment. T means that the CNF is true there, and F that it is false.</figcaption>
</figure>

### Boolean functions

A **[Boolean function](https://en.wikipedia.org/wiki/Boolean_function)** of $n$ variables gives an
answer, true or false, for each of the $2^n$ truth assignments. Its
[truth table](https://mathworld.wolfram.com/TruthTable.html) lists those answers. There are two
choices for each assignment, so there are $2^{2^n}$ Boolean functions of $n$ variables: 4 for one
variable, 16 for two and 256 for three.

These are functions in the mathematical sense, not Python functions such as `reduce_cnf`.

Every CNF describes one Boolean function: the one that is true exactly on the models of the CNF.
Equivalent CNFs describe the same function. For example, $(1)$ and
$(1 \vee 2) \wedge (1 \vee \neg 2)$ are different CNFs, but as functions of the variables 1 and 2
they are the same.

Every Boolean function has a CNF too. For each assignment that should give false, add the clause
that only that assignment makes false. If there is no such assignment, use `TRUE_CNF`.

For example, take the function "exactly one of 1 and 2 is true". It is false for two of the four
assignments, so its CNF has two clauses:

| 1 | 2 | Exactly one is true | Clause to add |
| --- | --- | --- | --- |
| true | true | false | $\neg 1 \vee \neg 2$ |
| true | false | true | |
| false | true | true | |
| false | false | false | $1 \vee 2$ |

The CNF is $(1 \vee 2) \wedge (\neg 1 \vee \neg 2)$. The first clause says that at least one of the
variables is true, and the second says that they are not both true. It gives the same answers as the
table, in the same order:

```pycon
>>> exactly_one: Cnf = cnf([[1, 2], [-1, -2]])
>>> [oracle.is_model(exactly_one, model) for model in ([1, 2], [1, -2], [-1, 2], [-1, -2])]
[False, True, True, False]

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-exactly-one.svg"
<figcaption><strong>Figure 4. The CNF of "exactly one is true".</strong> The variables 1 and 2 are shown as a and b.</figcaption>
</figure>

[`cnf_from_truth_table`](truth_table.md#normal_form.truth_table.cnf_from_truth_table) does this for
you. The user guide shows how to [make a table and turn it into a CNF](user-guide.md#truth-tables).

This method can give a longer CNF than needed. [Smallest CNFs](smallest-cnfs.md) shows how to find
a smallest one.

## The constants TRUE and FALSE

normal-form lets the [constants](https://en.wikipedia.org/wiki/Logical_constant) true ($\top$, [`Bool.TRUE`](cnf.md#normal_form.cnf.Bool)) and false ($\bot$, [`Bool.FALSE`](cnf.md#normal_form.cnf.Bool))
appear as literals. They come up when you give a variable a value: assigning true to $1$ turns
$\neg 1 \vee 4$ into $\bot \vee 4$, which is just $4$.

Many texts don't use constants. They write "true" as the CNF with no clauses, and "false" as
the clause with no literals. normal-form allows neither of these: `clause([])` and `cnf([])`
raise a `ValueError`. Use `TRUE_CNF` and `FALSE_CNF` instead.

## Simplification

normal-form has two simplifiers. Both return a CNF that is **equivalent** to their input, so
the models don't change, and neither does the satisfiability. Some variables may disappear. If
a variable disappears, the truth value never depended on it, so it can take either value. For a
worked example, see [Simplify, then solve](examples.md#1-simplify-then-solve).

### Tautological reduction

[`cnf.tauto_reduce`](cnf.md#normal_form.cnf.tauto_reduce) applies these rules, where $C$ is a clause and $F$ is a CNF:

| Rule | Why it holds |
| --- | --- |
| $C \vee \top \equiv \top$ | One true literal makes a clause true |
| $C \vee \bot \equiv C$ | A false literal never makes a clause true |
| $C \vee x \vee \neg x \equiv \top$ | One of $x$ and $\neg x$ is true |
| $F \wedge \top \equiv F$ | A true clause never makes a CNF false |
| $F \wedge \bot \equiv \bot$ | One false clause makes a CNF false |
| $C \wedge (C \vee D) \equiv C$ | Subsumption, explained next |

```pycon
>>> print(tauto_reduce(cnf([[1, -1, 2], [Bool.FALSE, 3], [Bool.TRUE, 4], [3, 5]])))
Cnf({Clause({3})})

```

<figure class="fig">
<div class="plots">
<div>
<p>Before</p>
--8<-- "docs/assets/figures/plot-tauto-before.svg"
</div>
<div>
<p>After</p>
--8<-- "docs/assets/figures/plot-tauto-after.svg"
</div>
</div>
<figcaption><strong>Figure 5. Tautological reduction.</strong> The columns T and F are the constants. The clauses with T, or with both a and its negation (±), are always true, so they disappear. The constant F disappears from its clause, which leaves c, and c subsumes the last clause.</figcaption>
</figure>

### Subsumption

A clause $C$ **subsumes** a clause $D$ if every literal of $C$ is also in $D$. Whenever $C$ is
true, so is $D$. This means that $D$ adds nothing to a CNF that already holds $C$:

$$C \wedge D \equiv C \quad \text{whenever } C \subseteq D$$

In the example above, $(3)$ subsumes $(3 \vee 5)$. A smaller clause is a stronger statement,
because there are fewer ways to make it true.

### Distance-one merging

Two clauses are at **distance one** if they are the same except for the sign of one variable.
They merge into the part they share:

$$(C \vee x) \wedge (C \vee \neg x) \equiv C$$

To see why, take any assignment. If $C$ is true, both sides are true. If $C$ is false, the left
side needs both $x$ and $\neg x$ to be true, which is impossible, so both sides are false.

You can also see it by looking at the assignments that each clause rules out:

<figure class="fig">
--8<-- "docs/assets/figures/merging.svg"
<figcaption><strong>Figure 6. Why merging is safe.</strong> Each cell is one assignment of variables 1 and 2. T means that the clause is true there, and F that it is false. The two clauses on the left are false in the same two cells as the merged clause 1.</figcaption>
</figure>

This is one step of **[resolution](https://en.wikipedia.org/wiki/Resolution_(logic))**: from $C \vee x$ and $C \vee \neg x$, conclude $C$. After
that step, $C$ subsumes the two clauses it came from.

[`cnf_simplify.reduce_distance_one_clauses`](cnf_simplify.md#normal_form.cnf_simplify.reduce_distance_one_clauses) repeats the merge until no pair is left.
[`cnf_simplify.reduce_cnf`](cnf_simplify.md#normal_form.cnf_simplify.reduce_cnf) does the same, and then removes subsumed clauses:

```pycon
>>> from normal_form.cnf_simplify import reduce_cnf, reduce_distance_one_clauses
>>> x: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2], [1, 4]])
>>> print(reduce_distance_one_clauses(x))
Cnf({Clause({1}), Clause({1, 4})})
>>> print(reduce_cnf(x))
Cnf({Clause({1})})

```

<figure class="fig">
<div class="plots">
<div>
<p>Before merging</p>
--8<-- "docs/assets/figures/plot-merge-before.svg"
</div>
<div>
<p>After merging</p>
--8<-- "docs/assets/figures/plot-merge-after.svg"
</div>
</div>
<figcaption><strong>Figure 7. Repeated merging.</strong> The two clauses with three literals differ only in the sign of c, so they merge into a or b. That merges with the clause a or not b, which leaves a. The clause a then subsumes the last clause.</figcaption>
</figure>

When $C$ is empty, the pair is $(x) \wedge (\neg x)$, and the whole CNF is `FALSE_CNF`. Merging
can prove that a CNF is unsatisfiable in this way. See the
[second solved example](examples.md#2-prove-a-cnf-unsatisfiable-by-merging).

### What simplification does not do

Neither function always finds the smallest equivalent CNF, and neither decides satisfiability.
$(1) \wedge (\neg 1 \vee 2)$ is equivalent to the shorter $(1) \wedge (2)$, but its clauses are
over different variables, so no rule above applies:

```pycon
>>> print(reduce_cnf(cnf([[1], [-1, 2]])))
Cnf({Clause({-1, 2}), Clause({1})})

```

[Smallest CNFs](smallest-cnfs.md) shows how to find the smallest one, and
[how close `reduce_cnf` gets](smallest-cnfs.md#how-close-the-simplifiers-get).

If the result is `TRUE_CNF` or `FALSE_CNF`, you have your answer. Otherwise the CNF may still be
unsatisfiable, and you need a [SAT check](user-guide.md#check-satisfiability).

### Assigning variables

[`cnf.assign`](cnf.md#normal_form.cnf.assign) replaces variables by constants and then reduces. The result is *not* equivalent
to the input. It is the part that remains to be satisfied after you have chosen those values.
It is satisfiable exactly when the input has a model that agrees with them. This is how you can
[prove a CNF unsatisfiable by cases](examples.md#3-prove-a-cnf-unsatisfiable-by-cases):

```pycon
>>> from normal_form.cnf import assign
>>> y: Cnf = cnf([[1, 2, -3], [-2, 3, -4], [-1, 4]])
>>> print(assign(y, {variable(1): Bool.TRUE}))
Cnf({Clause({-4, -2, 3}), Clause({4})})

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-three-clauses-assign.svg"
<figcaption><strong>Figure 8. Assigning a variable.</strong> Variable a is true, so the clause with a tick is true and disappears. The false literal (red) disappears from its clause. What is still gray is the result.</figcaption>
</figure>

## Combining CNFs, and why it can blow up

The [`prop`](prop.md) module combines CNFs with "and", "or" and "not", and always gives back a
CNF.

**And** ([`cnf_and_cnf`](prop.md#normal_form.prop.cnf_and_cnf)) adds no new clauses: the clauses of $F \wedge G$ are those of $F$ together with those
of $G$.

**Or** ([`cnf_or_cnf`](prop.md#normal_form.prop.cnf_or_cnf)) uses the [distributive law](https://en.wikipedia.org/wiki/Distributive_property), which makes one clause for every pair of clauses:

$$\bigwedge_i C_i \vee \bigwedge_j D_j \equiv \bigwedge_{i,j} (C_i \vee D_j)$$

So the "or" of a CNF with $m$ clauses and a CNF with $n$ clauses has up to $m \times n$
clauses.

**Not** ([`neg_cnf`](prop.md#normal_form.prop.neg_cnf)) uses [De Morgan's laws](https://mathworld.wolfram.com/deMorgansLaws.html). The negation of a clause is a CNF of one-literal clauses. The
negation of a CNF is the disjunction of the negations of its clauses:

$$\neg (C_1 \wedge \cdots \wedge C_m) \equiv \neg C_1 \vee \cdots \vee \neg C_m$$

Each of the $m - 1$ disjunctions multiplies the number of clauses, so negating $m$ clauses of
$k$ literals can give $k^m$ clauses. This example prints $m$ and the number of clauses, for
$k = 2$:

```pycon
>>> from normal_form.prop import neg_cnf
>>> for m in range(1, 7):
...     print(m, len(neg_cnf(cnf([[2 * i + 1, 2 * i + 2] for i in range(m)]))))
1 2
2 4
3 8
4 16
5 32
6 64

```

<figure class="fig">
--8<-- "docs/assets/figures/blow-up.svg"
<figcaption><strong>Figure 9. How negation grows.</strong> Each clause of two literals that you add doubles the number of clauses in the negation.</figcaption>
</figure>

The time grows in the same way, as the [benchmarks](benchmarks.md#negation) show.

A better algorithm would not help with this example, because every CNF equivalent to that
negation has at least $2^m$ clauses. The usual solution is the [*Tseitin transformation*](https://en.wikipedia.org/wiki/Tseytin_transformation). It
adds new variables and gives a short formula, but that formula is only equisatisfiable to the
original, not equivalent. The next section shows how normal-form does this.

### Staying small with helper variables

[`cnf_or_cnf_equisat`](prop.md#normal_form.prop.cnf_or_cnf_equisat) adds two new variables, called
helpers: $s$ for $F$ and $t$ for $G$. The clause $s \vee t$ says that at least one helper is
true. A true helper switches on the clauses of its CNF:

$$(s \vee t) \wedge \bigwedge_i (\neg s \vee C_i) \wedge \bigwedge_j (\neg t \vee D_j)$$

This has $m + n + 1$ clauses instead of $m \times n$. Here the helpers are 5 and 6:

```pycon
>>> from normal_form.prop import cnf_or_cnf_equisat
>>> either: Cnf = cnf_or_cnf_equisat(cnf([[1], [2]]), cnf([[3], [4]]))
>>> for c in sorted(map(sorted, either)):
...     print(c)
[-6, 3]
[-6, 4]
[-5, 1]
[-5, 2]
[5, 6]

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-helpers.svg"
<figcaption><strong>Figure 10. An "or" with helper variables.</strong> The variables e and f stand for the helpers 5 and 6. If e is true, then a and b must be true. If f is true, then c and d must be true.</figcaption>
</figure>

[`neg_cnf_equisat`](prop.md#normal_form.prop.neg_cnf_equisat) does the same for "not", with one
helper for each clause. For the clauses of Figure 9, the number of clauses now grows by 2 each time
instead of doubling:

```pycon
>>> from normal_form.prop import neg_cnf_equisat
>>> for m in range(1, 7):
...     print(m, len(neg_cnf_equisat(cnf([[2 * i + 1, 2 * i + 2] for i in range(m)]))))
1 3
2 5
3 7
4 9
5 11
6 13

```

Every model of the small CNF, without its helpers, is a model of the original formula. Every model
of the original formula becomes a model of the small CNF when the helpers get suitable values. But
the small CNF is not equivalent to the original formula, so take care with two things:

- **Don't negate it.** The negation of the small CNF is always satisfiable, by making all the
  helpers false. The negation of the original formula may not be.
- **Keep its helpers separate.** The helpers are the numbers after the largest variable. If you
  join the result to another CNF with "and", pass that CNF as `avoid`, so that the helpers are new
  there too.

For example, a CNF $F$ implies a CNF $G$ exactly when $F \wedge \neg G$ is unsatisfiable:

```pycon
>>> from normal_form.prop import cnf_and_cnf
>>> from normal_form.sat import cnf_pysat_satcheck
>>> premise: Cnf = cnf([[1], [-1, 2], [-2, 3]])
>>> goal: Cnf = cnf([[2, 4], [3]])
>>> bool(cnf_pysat_satcheck(cnf_and_cnf(premise, neg_cnf_equisat(goal, avoid=premise))))
False

```

So the premise implies the goal.

<figure class="fig">
--8<-- "docs/assets/figures/plot-implies.svg"
<figcaption><strong>Figure 11. Checking an implication.</strong> This CNF says that the premise is true and the goal is false. The variables e and f are the helpers. The highlighted clauses are the unsatisfiable core.</figcaption>
</figure>

### How a smallest negation is found

[`neg_cnf(x, smallest=True)`](prop.md#normal_form.prop.neg_cnf) doesn't multiply clauses out, and
doesn't add variables. It reads the negation from a [truth table](https://mathworld.wolfram.com/TruthTable.html) instead. Take
this CNF as an example, and call it $F$:

$$F = (1 \vee 2) \wedge (\neg 1 \vee 3)$$

**Step 1. Swap true and false.** $\neg F$ is false exactly where $F$ is true. So the models of $F$
are the assignments that $\neg F$ has to rule out. Here there are four, and each of them is ruled out
by the one clause that is false only there. These four clauses are already a CNF of $\neg F$, as in
[Boolean functions](#boolean-functions), but a long one.

**Step 2. Find the short clauses.** An
[implicate](smallest-cnfs.md#how-it-works) of $\neg F$ is a clause that is true whenever $\neg F$ is
true. It can only be false on models of $F$. An implicate is *prime* if no shorter clause inside it is
an implicate too. [Every clause of a smallest CNF is a prime implicate](smallest-cnfs.md#how-it-works),
so we only need to look at those. To find them, start with the clauses from step 1, and leave out
variables for as long as the clause stays false only on models of $F$. In the example, three clauses
are left: $1 \vee \neg 2$, $\neg 1 \vee \neg 3$ and $\neg 2 \vee \neg 3$.

**Step 3. Choose as few as possible.** Together, the chosen clauses must rule out every model of $F$.
This table shows which models each clause rules out:

| Model of $F$ | $1 \vee \neg 2$ | $\neg 1 \vee \neg 3$ | $\neg 2 \vee \neg 3$ |
| --- | :---: | :---: | :---: |
| $\neg 1, 2, \neg 3$ | ✓ | | |
| $\neg 1, 2, 3$ | ✓ | | ✓ |
| $1, \neg 2, 3$ | | ✓ | |
| $1, 2, 3$ | | ✓ | ✓ |

Every row needs a tick. The first row needs the first clause, and the third row needs the second
clause. Those two cover all the rows, so the third clause isn't needed:

$$\neg F \equiv (1 \vee \neg 2) \wedge (\neg 1 \vee \neg 3)$$

<figure class="fig">
<div class="plots">
<div>
<p>All the prime implicates</p>
--8<-- "docs/assets/figures/plot-negation-primes.svg"
</div>
<div>
<p>A smallest negation</p>
--8<-- "docs/assets/figures/plot-negation-smallest.svg"
</div>
</div>
<figcaption><strong>Figure 12. Choosing clauses.</strong> The variables 1, 2 and 3 are shown as a, b and c. Both CNFs are equivalent to the negation of F.</figcaption>
</figure>

Choosing is easy here. In general it is a
[set-cover problem](https://en.wikipedia.org/wiki/Set_cover_problem), which can be hard. A MaxSAT
solver finds an exact answer. If two choices have the same number of clauses, the one with fewer
literals wins.

`steps=True` prints the result of each step, with the letters a, b and c for 1, 2 and 3:

```pycon
>>> f: Cnf = cnf([[1, 2], [-1, 3]])
>>> smallest: Cnf = neg_cnf(f, smallest=True, steps=True)
¬((a ∨ b) ∧ (¬a ∨ c))
= (a ∨ ¬b ∨ c) ∧ (a ∨ ¬b ∨ ¬c) ∧ (¬a ∨ b ∨ ¬c) ∧ (¬a ∨ ¬b ∨ ¬c)  truth table
= (a ∨ ¬b) ∧ (¬a ∨ ¬c) ∧ (¬b ∨ ¬c)  prime implicates
= (a ∨ ¬b) ∧ (¬a ∨ ¬c)              fewest clauses

```

**The two methods meet at step 2.** Remove the clauses that are always true from $F$, multiply its
negation out, and apply `tauto_reduce`. This gives exactly the prime implicates of $\neg F$:

```pycon
>>> tauto_reduce(neg_cnf(f)) == cnf([[1, -2], [-1, -3], [-2, -3]])
True

```

So `minimal_cnf(neg_cnf(x))` reaches a CNF of the same size, but it builds the multiplied-out negation
first. That can have up to $k^m$ clauses, however few variables there are. The truth table has $2^n$
rows for $n$ variables, however many clauses there are. [Smallest CNFs](smallest-cnfs.md#negate-a-cnf)
says when to use which.

A smallest negation can still be large. In the example of Figure 9, no clause of the negation can be
left out, so `smallest=True` gives the same $2^m$ clauses.

## Terminology

Most words on this page have their usual meaning in logic. This section lists those standard
terms first. Then it lists the terms that are less widely known, or that have a special meaning
here.

### Standard terms

You will find these, with these meanings, in logic textbooks and in papers on SAT. The last column
links to a longer explanation on Wolfram MathWorld or Wikipedia, where there is one.

| Term | Meaning | More |
| --- | --- | --- |
| Variable | A symbol that is either true or false. Also called a propositional variable or an atom | [Wikipedia](https://en.wikipedia.org/wiki/Propositional_variable) |
| Literal | A variable or its negation | [MathWorld](https://mathworld.wolfram.com/Literal.html), [Wikipedia](https://en.wikipedia.org/wiki/Literal_(mathematical_logic)) |
| Clause | A disjunction of literals | [MathWorld](https://mathworld.wolfram.com/Clause.html), [Wikipedia](https://en.wikipedia.org/wiki/Clause_(logic)) |
| CNF | A conjunction of clauses. A *k-CNF* has at most $k$ literals per clause (some authors say exactly $k$) | [MathWorld](https://mathworld.wolfram.com/ConjunctiveNormalForm.html), [Wikipedia](https://en.wikipedia.org/wiki/Conjunctive_normal_form) |
| Unit clause | A clause with one literal | [Wikipedia](https://en.wikipedia.org/wiki/Unit_propagation) |
| Truth assignment | A choice of true or false for each variable. It is *partial* if it leaves some out | [Wikipedia](https://en.wikipedia.org/wiki/Valuation_(logic)) |
| Model | An assignment that makes the formula true. Also called a satisfying assignment | [Wikipedia](https://en.wikipedia.org/wiki/Interpretation_(logic)) |
| Satisfiable, unsatisfiable | Satisfiable: having at least one model. Unsatisfiable: having no model | [MathWorld](https://mathworld.wolfram.com/Satisfiable.html), [Wikipedia](https://en.wikipedia.org/wiki/Satisfiability) |
| Tautology, contradiction | Tautology: true under every assignment. Contradiction: false under every assignment | [MathWorld](https://mathworld.wolfram.com/Tautology.html), [Wikipedia](https://en.wikipedia.org/wiki/Tautology_(logic)) |
| Equivalent | Having the same truth value under every assignment | [MathWorld](https://mathworld.wolfram.com/Equivalent.html), [Wikipedia](https://en.wikipedia.org/wiki/Logical_equivalence) |
| Boolean function | A rule that gives true or false for each truth assignment of some variables. See [above](#boolean-functions) | [MathWorld](https://mathworld.wolfram.com/BooleanFunction.html), [Wikipedia](https://en.wikipedia.org/wiki/Boolean_function) |
| Resolution | From $C \vee x$ and $D \vee \neg x$, conclude $C \vee D$ | [MathWorld](https://mathworld.wolfram.com/ResolutionPrinciple.html), [Wikipedia](https://en.wikipedia.org/wiki/Resolution_(logic)) |
| Subsumption | $C$ subsumes $D$ if every literal of $C$ is in $D$ | [Above](#subsumption) |
| DIMACS | The usual text format for CNFs, with integers for literals and `0` ending each clause | [The DIMACS format](dimacs.md) |

### Terms that are not standard everywhere

These are specialist terms, terms borrowed from another field, or terms particular to
normal-form. The links go to Wikipedia, or to the page of these docs that uses the term.

| Term | Meaning here | How standard it is |
| --- | --- | --- |
| Equisatisfiable | Both formulas are satisfiable or both are not | A [specialist term](https://en.wikipedia.org/wiki/Equisatisfiability), used mostly for translations between formulas. It is much weaker than it sounds: *any* two satisfiable CNFs are equisatisfiable, even with no variable in common |
| [`Model`](oracle.md#normal_form.oracle.Model) (the type in `oracle`) | Any truth assignment, in one of the forms that solvers return | Looser than the standard "model", which must make the formula true. [`oracle.is_model`](oracle.md#normal_form.oracle.is_model) checks that it does |
| `TRUE` and `FALSE` literals | The constants $\top$ and $\bot$, allowed inside clauses | Normally constants are not literals. See [above](#the-constants-true-and-false) |
| `Clause`, `Cnf` | *Nonempty* sets of literals and of clauses | The usual definitions allow empty ones |
| Tautological reduction | The rules in the [table above](#tautological-reduction), applied by [`tauto_reduce`](cnf.md#normal_form.cnf.tauto_reduce) | Our name. Each rule is standard, but the set of rules has no common name |
| Smallest CNF | An equivalent CNF with as few clauses, or as few literals, as possible. See [Smallest CNFs](smallest-cnfs.md) | "Minimal" and "minimum" are used for this too, and not always with the same meaning |
| [Prime implicate](smallest-cnfs.md#how-it-works) | A clause that a CNF implies, such that no shorter clause inside it is implied | Standard. The mirror image of a [prime implicant](https://en.wikipedia.org/wiki/Implicant) |
| [Distance-one merging](#distance-one-merging) | Replacing $(C \vee x) \wedge (C \vee \neg x)$ by $C$ | Our name for a standard step, the same one that the [Quine–McCluskey algorithm](https://en.wikipedia.org/wiki/Quine%E2%80%93McCluskey_algorithm) uses to combine terms |
| Reduced | Left unchanged by `tauto_reduce` | Our use. "Reduced" means different things in different papers |
| Isomorphic | Two CNFs are isomorphic if renaming variables and flipping their signs turns one into the other. A *canonical form* is one chosen CNF from each class of isomorphic CNFs. See [`isomorphism`](isomorphism.md) | Common, but some authors allow renaming only |
| [Unsatisfiable core](https://en.wikipedia.org/wiki/Unsatisfiable_core) | Clauses of a CNF that can't all be true. It is *minimal* if it is minimally unsatisfiable. [`unsat_core`](sat.md#normal_form.sat.UnsatCnf.unsat_core) finds one | Standard. A minimal core need not be the smallest one |
| [Minimally unsatisfiable](https://en.wikipedia.org/wiki/Unsatisfiable_core) | Unsatisfiable, but satisfiable once any clause is removed | Standard in work on unsatisfiable cores. Checked by [`is_minimally_unsat`](sat.md#normal_form.sat.is_minimally_unsat) and listed by [`enumerate_cnfs`](isomorphism.md#normal_form.isomorphism.enumerate_cnfs) |
| Saturated | Minimally unsatisfiable, and satisfiable once a literal of one of its variables is added to any clause that lacks it. See [`is_saturated`](sat.md#normal_form.sat.is_saturated) | Standard in work on minimally unsatisfiable CNFs |
| Planted model | An assignment that is chosen first. The formula is then built so that this assignment satisfies it | Common in work on random SAT. Used by [`satisfiable_cnfs`](strategies.md#normal_form.strategies.satisfiable_cnfs) |
| [Oracle](https://en.wikipedia.org/wiki/Test_oracle) | A trusted way to get the right answer. You compare the answers of other code with it | From software testing. In complexity theory, an [oracle](https://en.wikipedia.org/wiki/Oracle_machine) is something else |
| [Metamorphic test](https://en.wikipedia.org/wiki/Metamorphic_testing) | Checking how the answer changes when the input is changed in a known way. See [Metamorphic testing](testing-sat-code.md#metamorphic-testing) | From software testing |
| [Pigeonhole formula](https://en.wikipedia.org/wiki/Pigeonhole_principle) | Says that $m + 1$ pigeons fit in $m$ holes and no two share a hole, so it is unsatisfiable | Standard in [proof complexity](https://en.wikipedia.org/wiki/Proof_complexity). See the [third solved example](examples.md#3-prove-a-cnf-unsatisfiable-by-cases) |
| Full tree, complementary units | Full tree: all $2^k$ clauses that hold each of $k$ variables once. Complementary units: the pair $(x) \wedge (\neg x)$ | Our names for two families of unsatisfiable CNFs, made by [`full_tree`](strategies.md#normal_form.strategies.full_tree) and [`complementary_units`](strategies.md#normal_form.strategies.complementary_units) |
