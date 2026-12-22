# Step-by-step explanations

[`explain`](trace.md#normal_form.trace.explain) calls a function for you, and shows the steps that led to its result. Use it to
teach or learn how CNFs are negated, combined, simplified and solved, or to find out why a
simplifier gave the answer it did.

Pass it the function, then the function's arguments:

```pycon
>>> from normal_form.cnf import Cnf, cnf
>>> from normal_form.prop import neg_cnf
>>> from normal_form.trace import explain
>>> x: Cnf = cnf([[1, 2], [-1, 3]])
>>> print(explain(neg_cnf, x))
¬((a ∨ b) ∧ (¬a ∨ c))
= ¬(a ∨ b) ∨ ¬(¬a ∨ c)                         De Morgan
= (¬a ∧ ¬b) ∨ (a ∧ ¬c)                         De Morgan
= (a ∨ ¬a) ∧ (a ∨ ¬b) ∧ (¬a ∨ ¬c) ∧ (¬b ∨ ¬c)  distribute

```

Each line is [equivalent](theory.md#truth-assignments-and-satisfiability) to the one above it, and the reason is on the right. Variables 1 to 26
are shown as the letters a to z. Variable 27 is shown as x₂₇, and so on.

## Typeset the steps

In a Jupyter notebook, leave out the `print`. The steps then appear as typeset mathematics:

$$
\begin{aligned}
& \neg ((a \vee b) \wedge (\neg a \vee c)) \\
& = \neg (a \vee b) \vee \neg (\neg a \vee c) && \text{De Morgan} \\
& = (\neg a \wedge \neg b) \vee (a \wedge \neg c) && \text{De Morgan} \\
& = (a \vee \neg a) \wedge (a \vee \neg b) \wedge (\neg a \vee \neg c) \wedge (\neg b \vee \neg c) && \text{distribute}
\end{aligned}
$$

To put them in a document of your own, copy the LaTeX. It needs the `amsmath` package.

```pycon
>>> print(explain(neg_cnf, cnf([[1, 2]])).latex)
\begin{aligned}
& \neg (a \vee b) \\
& = \neg a \wedge \neg b && \text{De Morgan}
\end{aligned}

```

## Explain a simplification

A simplifier replaces a few clauses at a time, so each step shows only the clauses that change.
The last line shows the whole result.

```pycon
>>> from normal_form.cnf_simplify import reduce_cnf
>>> y: Cnf = cnf([[1, 2, 3], [1, 2, -3], [1, -2], [4, 5], [4, 5, -6], [6, -6]])
>>> print(explain(reduce_cnf, y))
f ∨ ¬f = ⊤                          always true
(a ∨ b ∨ c) ∧ (a ∨ b ∨ ¬c) = a ∨ b  merge
(a ∨ b) ∧ (a ∨ ¬b) = a              merge
(d ∨ e) ∧ (d ∨ e ∨ ¬f) = d ∨ e      subsumption
Result: a ∧ (d ∨ e)

```

A clause that equals ⊤ ([`TRUE`](theory.md#the-constants-true-and-false)) adds nothing, so it disappears. Theory explains
[merging](theory.md#distance-one-merging) and [subsumption](theory.md#subsumption).

## Explain a search

[`cnf_bruteforce_satcheck`](sat.md#normal_form.sat.cnf_bruteforce_satcheck) tries one assignment after another. Each step shows an assignment,
and a clause that it makes false. The search stops at the first assignment that makes every
clause true.

```pycon
>>> from normal_form.sat import cnf_bruteforce_satcheck
>>> print(explain(cnf_bruteforce_satcheck, cnf([[1, 2], [-1, 2], [-1, -2]])))
a = ⊤, b = ⊤  falsifies ¬a ∨ ¬b
a = ⊤, b = ⊥  falsifies ¬a ∨ b
a = ⊥, b = ⊤  satisfies every clause

```

Keep to a few variables here, since the number of steps can double with each one.

## Use the steps in code

An explanation holds the function's `result` and a tuple of `steps`. Each step is a record:
a [`Line`](trace.md#normal_form.trace.Line), an [`Equation`](trace.md#normal_form.trace.Equation) or a [`Trial`](trace.md#normal_form.trace.Trial). For example, this code picks out the merges:

```pycon
>>> from normal_form.trace import Equation, Explanation, Rule
>>> explanation: Explanation[Cnf] = explain(reduce_cnf, y)
>>> explanation.result == reduce_cnf(y)
True
>>> for step in explanation.steps:
...     if isinstance(step, Equation) and step.rule is Rule.MERGE:
...         print(step.after)
Clause({1, 2})
Clause({1})

```

You can also explain a function of your own. It shows the steps of every function that it calls
from this list:

| Function | Steps |
| --- | --- |
| [`cnf_or_cnf`](prop.md#normal_form.prop.cnf_or_cnf), [`neg_cnf`](prop.md#normal_form.prop.neg_cnf) | The lines of the derivation |
| [`tauto_reduce`](cnf.md#normal_form.cnf.tauto_reduce) on a CNF, [`reduce_cnf`](cnf_simplify.md#normal_form.cnf_simplify.reduce_cnf) | Each clause that is removed, shortened or merged |
| [`cnf_bruteforce_satcheck`](sat.md#normal_form.sat.cnf_bruteforce_satcheck) | Each assignment that is tried |

Here, negating a CNF twice gives extra clauses, and `tauto_reduce` removes them:

```pycon
>>> from normal_form.cnf import tauto_reduce
>>> def negate_and_tidy(formula: Cnf) -> Cnf:
...     return tauto_reduce(neg_cnf(formula))
>>> print(explain(negate_and_tidy, cnf([[1, 2], [1]])))
¬(a ∧ (a ∨ b))
= ¬a ∨ ¬(a ∨ b)      De Morgan
= ¬a ∨ (¬a ∧ ¬b)     De Morgan
= ¬a ∧ (¬a ∨ ¬b)     distribute
¬a ∧ (¬a ∨ ¬b) = ¬a  subsumption
Result: ¬a

```
