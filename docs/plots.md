# Plotting CNFs

[`normal_form.plotting`](plotting.md) draws pictures of small CNFs. Use them to see how a formula is
built, which clauses an assignment breaks, or why a formula is unsatisfiable. The plots need a few
extra packages:

```shell
python3 -m pip install "normal-form[plot]"
```

| To see | Use |
| --- | --- |
| Which variables are in which clauses | [`plot_matrix`](#draw-a-cnf-as-a-grid) |
| What an assignment does to each clause | [`plot_matrix`](#show-an-assignment) with the assignment |
| Which clauses make a CNF unsatisfiable | [`plot_matrix`](#show-a-conflict) with `False` |
| The same as a graph | [`plot_incidence`](#draw-a-cnf-as-a-graph) |
| Which variables depend on each other | [`plot_interaction`](#show-how-variables-interact) |

The plots choose their own colours and sizes, so there is nothing to set.

## Draw a CNF as a grid

[`plot_matrix`](plotting.md#normal_form.plotting.plot_matrix) has one row for each clause and one
column for each variable. It is the clearest plot for most CNFs, so start with it.

```pycon
>>> from normal_form.cnf import Bool, Cnf, cnf, variable
>>> from normal_form.plotting import Plot, plot_incidence, plot_interaction, plot_matrix
>>> x: Cnf = cnf([[1, 2, -3], [-2, 3, -4], [-1, 4], [2, 3]])
>>> plot: Plot = plot_matrix(x)

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-matrix.svg"
<figcaption><strong>Figure 1. A CNF as a grid.</strong> A plus marks a variable, and a minus marks its negation.</figcaption>
</figure>

Variables 1 to 26 are shown as the letters a to z. Variable 27 is shown as x₂₇, and so on. These are
the same names as in the [step-by-step explanations](explanations.md).

In a notebook, write `plot` on the last line of a cell to see it. Anywhere else, save it to a file
with `plot.savefig("cnf.svg")`. The end of the name chooses the format, such as `.svg`, `.pdf` or
`.png`.

## Show an assignment

Pass an assignment as the second argument to see the value of each literal and each clause. The
assignment can leave out some variables:

```pycon
>>> plot = plot_matrix(x, {variable(1): Bool.TRUE, variable(4): Bool.FALSE})

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-assignment.svg"
<figcaption><strong>Figure 2. What an assignment does.</strong> Variable a is true and d is false. A tick marks a true clause, a cross marks a false one, and a question mark means that it depends on variables without a value.</figcaption>
</figure>

The functions that [check satisfiability](user-guide.md#check-satisfiability) return an assignment
if there is one, so you can pass their result directly:

```pycon
>>> from normal_form.sat import cnf_pysat_satcheck
>>> plot = plot_matrix(x, cnf_pysat_satcheck(x))

```

## Show a conflict

If the CNF is unsatisfiable, then those functions return `False`. The plot then highlights clauses
that can't all be true:

```pycon
>>> y: Cnf = cnf([[1, 2], [1, -2], [-1, 2], [-1, -2], [1, -3], [3, 4]])
>>> cnf_pysat_satcheck(y)
False
>>> plot = plot_matrix(y, cnf_pysat_satcheck(y))

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-conflict.svg"
<figcaption><strong>Figure 3. Why a CNF is unsatisfiable.</strong> The four highlighted clauses conflict. The other two play no part in it.</figcaption>
</figure>

Every highlighted clause is needed: without any one of them, the others can all be true. A CNF can
have several such sets of clauses. The plot shows one of them, which need not be the smallest.

## Draw a CNF as a graph

[`plot_incidence`](plotting.md#normal_form.plotting.plot_incidence) puts the variables on the left and
the clauses on the right. A line joins each variable to each clause that it is in. It takes the same
second argument as `plot_matrix`.

```pycon
>>> plot = plot_incidence(x)

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-incidence.svg"
<figcaption><strong>Figure 4. The CNF of Figure 1 as a graph.</strong> A dashed line means that the variable is negated in that clause.</figcaption>
</figure>

With more than about 20 clauses the lines are hard to follow, and the grid is easier to read.

## Show how variables interact

[`plot_interaction`](plotting.md#normal_form.plotting.plot_interaction) joins two variables if some
clause has both. It shows which parts of a CNF are closely connected and which are separate:

```pycon
>>> z: Cnf = cnf([[1, 2, -3], [-1, 3, 4], [4, -5], [5, 6], [-6, 7], [5, -7], [8, 9]])
>>> plot = plot_interaction(z)

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-interaction.svg"
<figcaption><strong>Figure 5. Variables that share a clause.</strong> Only the clause with d and e links the two groups on the left. Variables h and i share no clause with the others, so they can be solved separately.</figcaption>
</figure>

## Large CNFs

The plots leave out names and formulas that would be too small to read. A plot of more than 300
clauses or 300 variables would not be readable, so it raises a `ValueError`.

## Formulas in a notebook

A notebook also shows a `Cnf` or a `Clause` as a formula, such as
$(a \vee b \vee \neg c) \wedge (\neg a \vee d)$. This needs no extra packages. A CNF with more than
200 literals is shown as text instead. Use `print` to see the numbers of the variables.
