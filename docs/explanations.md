# Step-by-step explanations

Add `steps=True` to a function call to see how it reached its result. Use it to teach or learn
how CNFs are negated, combined, simplified and solved, or to find out why a simplifier gave the
answer it did.

```pycon
>>> from normal_form.cnf import Cnf, cnf
>>> from normal_form.prop import neg_cnf
>>> x: Cnf = cnf([[1, 2], [-1, 3]])
>>> y: Cnf = neg_cnf(x, steps=True)
¬((a ∨ b) ∧ (¬a ∨ c))
= ¬(a ∨ b) ∨ ¬(¬a ∨ c)                         De Morgan
= (¬a ∧ ¬b) ∨ (a ∧ ¬c)                         De Morgan
= (a ∨ ¬a) ∧ (a ∨ ¬b) ∧ (¬a ∨ ¬c) ∧ (¬b ∨ ¬c)  distribute

```

Each line is [equivalent](theory.md#truth-assignments-and-satisfiability) to the one above it, and the reason is on the right. Variables 1 to 26
are shown as the letters a to z. Variable 27 is shown as x₂₇, and so on.

[`plot_matrix`](plots.md) draws the first and the last CNF with the same letters:

<figure class="fig">
<div class="plots">
<div>
<p>The CNF</p>
--8<-- "docs/assets/figures/plot-negate-before.svg"
</div>
<div>
<p>Its negation</p>
--8<-- "docs/assets/figures/plot-negate-after.svg"
</div>
</div>
<figcaption><strong>Figure 1. A CNF and its negation.</strong> Each clause of the negation takes one literal from each clause of the CNF, and flips its sign. The ± marks a clause that has both a and its negation.</figcaption>
</figure>

The steps are only printed. The function still returns its usual result:

```pycon
>>> y == neg_cnf(x)
True

```

These functions accept `steps`:

| Function | Steps |
| --- | --- |
| [`cnf_or_cnf`](prop.md#normal_form.prop.cnf_or_cnf), [`neg_cnf`](prop.md#normal_form.prop.neg_cnf) | The lines of the derivation. `neg_cnf` can also [find a smallest negation](#find-a-smallest-negation-step-by-step) |
| [`tauto_reduce`](cnf.md#normal_form.cnf.tauto_reduce), [`reduce_cnf`](cnf_simplify.md#normal_form.cnf_simplify.reduce_cnf), and the functions they are made of | Each clause that is removed, shortened or merged |
| [`cnf_bruteforce_satcheck`](sat.md#normal_form.sat.cnf_bruteforce_satcheck) | Each assignment that is tried |

## Get LaTeX

Use `steps="latex"` or `steps="LaTeX"` to print the steps as LaTeX:

```pycon
>>> y = neg_cnf(x, steps="latex")
\begin{aligned}
& \neg ((a \vee b) \wedge (\neg a \vee c)) \\
& = \neg (a \vee b) \vee \neg (\neg a \vee c) && \text{De Morgan} \\
& = (\neg a \wedge \neg b) \vee (a \wedge \neg c) && \text{De Morgan} \\
& = (a \vee \neg a) \wedge (a \vee \neg b) \wedge (\neg a \vee \neg c) \wedge (\neg b \vee \neg c) && \text{distribute}
\end{aligned}

```

Paste it between `\[` and `\]` in a document that uses the `amsmath` package. It looks like this:

$$
\begin{aligned}
& \neg ((a \vee b) \wedge (\neg a \vee c)) \\
& = \neg (a \vee b) \vee \neg (\neg a \vee c) && \text{De Morgan} \\
& = (\neg a \wedge \neg b) \vee (a \wedge \neg c) && \text{De Morgan} \\
& = (a \vee \neg a) \wedge (a \vee \neg b) \wedge (\neg a \vee \neg c) \wedge (\neg b \vee \neg c) && \text{distribute}
\end{aligned}
$$

## Save the steps

The steps are printed to standard output. To send them to a file instead, use `redirect_stdout`
from Python's standard library:

```pycon
>>> import tempfile
>>> from contextlib import redirect_stdout
>>> from pathlib import Path
>>> with tempfile.TemporaryDirectory() as folder:
...     path: Path = Path(folder) / "steps.tex"
...     with path.open("w", encoding="utf-8") as file, redirect_stdout(file):
...         y = neg_cnf(cnf([[1, 2]]), steps="latex")
...     print(path.read_text(encoding="utf-8"))
\begin{aligned}
& \neg (a \vee b) \\
& = \neg a \wedge \neg b && \text{De Morgan}
\end{aligned}
<BLANKLINE>

```

To get the steps as a string, redirect to an `io.StringIO()`. `redirect_stdout` affects the whole
program while its block runs, so don't use it when other threads are printing.

## Find a smallest negation step by step

With `smallest=True`, [`neg_cnf`](prop.md#normal_form.prop.neg_cnf) finds a negation with as few
clauses as possible. It works in a different way, so it prints different steps:

```pycon
>>> y = neg_cnf(x, smallest=True, steps=True)
¬((a ∨ b) ∧ (¬a ∨ c))
= (a ∨ ¬b ∨ c) ∧ (a ∨ ¬b ∨ ¬c) ∧ (¬a ∨ b ∨ ¬c) ∧ (¬a ∨ ¬b ∨ ¬c)  truth table
= (a ∨ ¬b) ∧ (¬a ∨ ¬c) ∧ (¬b ∨ ¬c)  prime implicates
= (a ∨ ¬b) ∧ (¬a ∨ ¬c)              fewest clauses

```

- *Truth table*: one clause for each assignment that makes the original CNF true.
- *Prime implicates*: all the shortest clauses that follow from the line above.
- *Fewest clauses*: as few of those as are enough.

Each line is still equivalent to the one above it. [Theory](theory.md#how-a-smallest-negation-is-found)
explains why the steps work. The steps don't show how the solver makes the last choice. Keep to a few
variables, since the *truth table* line can have $2^n$ clauses for $n$ variables.

## Simplify step by step

A simplifier replaces a few clauses at a time, so each step shows only the clauses that change.
The last line shows the whole result.

```pycon
>>> from normal_form.cnf_simplify import reduce_cnf
>>> z: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2], [4, 5], [4, 5, -6], [6, -6]])
>>> z = reduce_cnf(z, steps=True)
f ∨ ¬f = ⊤                          always true
(a ∨ b ∨ c) ∧ (a ∨ b ∨ ¬c) = a ∨ b  merge
(a ∨ b) ∧ (a ∨ ¬b) = a              merge
(d ∨ e) ∧ (d ∨ e ∨ ¬f) = d ∨ e      subsumption
Result: a ∧ (d ∨ e)

```

<figure class="fig">
<div class="plots">
<div>
<p>Before</p>
--8<-- "docs/assets/figures/plot-six-clauses.svg"
</div>
<div>
<p>After</p>
--8<-- "docs/assets/figures/plot-six-clauses-after.svg"
</div>
</div>
<figcaption><strong>Figure 2. From six clauses to two.</strong> The variables b, c and f are gone, because the value of the CNF never depended on them.</figcaption>
</figure>

A clause that equals ⊤ ([`TRUE`](theory.md#the-constants-true-and-false)) adds nothing, so it disappears. Theory explains
[merging](theory.md#distance-one-merging) and [subsumption](theory.md#subsumption).

## Search step by step

[`cnf_bruteforce_satcheck`](sat.md#normal_form.sat.cnf_bruteforce_satcheck) first reduces the CNF, and then tries one assignment after another. Each
step of the search shows an assignment, and a clause that it makes false. The search stops at
the first assignment that makes every clause true.

```pycon
>>> from normal_form.sat import cnf_bruteforce_satcheck
>>> cnf_bruteforce_satcheck(cnf([[1, 2], [-1, 2], [-1, -2]]), steps=True)
a = ⊤, b = ⊤  falsifies ¬a ∨ ¬b
a = ⊤, b = ⊥  falsifies ¬a ∨ b
a = ⊥, b = ⊤  satisfies every clause
SatCnf(sat_assignment={1: <Bool.FALSE: 'F'>, 2: <Bool.TRUE: 'T'>})

```

<figure class="fig">
<div class="plots">
<div>
<p>First step</p>
--8<-- "docs/assets/figures/plot-search-1.svg"
</div>
<div>
<p>Second step</p>
--8<-- "docs/assets/figures/plot-search-2.svg"
</div>
<div>
<p>Third step</p>
--8<-- "docs/assets/figures/plot-search-3.svg"
</div>
</div>
<figcaption><strong>Figure 3. The three steps of the search.</strong> The first two assignments each make one clause false, which has a cross. The third makes every clause true.</figcaption>
</figure>

If no assignment works, the last line is `Result: ⊥`. Keep to a few variables here, since the
number of steps can double with each one.
