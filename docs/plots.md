# Plotting CNFs

[`normal_form.plotting`](plotting.md) draws a small CNF as a grid. Use it to see how a formula is
built, which clauses an assignment breaks, or why a formula is unsatisfiable. It needs one
extra package:

```shell
python3 -m pip install "normal-form[plot]"
```

| To see | Use |
| --- | --- |
| Which variables are in which clauses | [`plot_matrix`](#draw-a-cnf-as-a-grid) |
| What an assignment does to each clause | [`plot_matrix`](#show-an-assignment) with the assignment |
| Which clauses make a CNF unsatisfiable | [`plot_matrix`](#show-a-conflict) with the result of a solver |

The plot chooses its own colours and sizes, so there is nothing to set.

## Draw a CNF as a grid

[`plot_matrix`](plotting.md#normal_form.plotting.plot_matrix) has one row for each clause and one
column for each variable. Read it from left to right: each row is one clause.

```pycon
>>> from normal_form.cnf import Bool, Cnf, cnf, variable
>>> from normal_form.plotting import Plot, plot_matrix
>>> x: Cnf = cnf([[1, 2, -3], [-2, 3, -4], [-1, 4], [2, 3]])
>>> plot: Plot = plot_matrix(x)

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-matrix.svg"
<figcaption><strong>Figure 1. A CNF as a grid.</strong> Each row is one clause. A plus marks a variable, a minus marks its negation, and a dot means that the variable is not in the clause.</figcaption>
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
<figcaption><strong>Figure 2. What an assignment does.</strong> Variable a is true and d is false. True literals turn green, false ones turn red, and those without a value stay grey. A tick marks a true clause, a cross marks a false one, and a question mark means that it depends on variables without a value.</figcaption>
</figure>

The title says what the plot shows about the whole CNF. It is "Satisfiable" if every clause is true.
Otherwise it is "SAT-status unknown", because another assignment might make every clause true.

The functions that [check satisfiability](user-guide.md#check-satisfiability) find an assignment
if there is one, and you can pass their result directly:

```pycon
>>> from normal_form.sat import cnf_pysat_satcheck
>>> plot = plot_matrix(x, cnf_pysat_satcheck(x))

```

## Show a conflict

If the CNF is unsatisfiable, then those functions return an [`UnsatCnf`](sat.md#normal_form.sat.UnsatCnf). The plot
then highlights clauses that can't all be true:

```pycon
>>> y: Cnf = cnf([[1, 2], [1, -2], [-1, 2], [-1, -2], [1, -3], [3, 4]])
>>> bool(cnf_pysat_satcheck(y))
False
>>> plot = plot_matrix(y, cnf_pysat_satcheck(y))

```

<figure class="fig">
--8<-- "docs/assets/figures/plot-conflict.svg"
<figcaption><strong>Figure 3. Why a CNF is unsatisfiable.</strong> The four highlighted clauses conflict. The other two play no part in it.</figcaption>
</figure>

Every highlighted clause is needed: without any one of them, the others can all be true. A CNF can
have several such sets of clauses. The plot shows one of them, which need not be the smallest. To get
the clauses themselves,
[call `unsat_core`](user-guide.md#find-out-why-a-cnf-is-unsatisfiable).

## Large CNFs

The plot leaves out names and formulas that would be too small to read. A plot of more than 300
clauses or 300 variables would not be readable, so it raises a `ValueError`.

## Formulas in a notebook

A notebook also shows a `Cnf` or a `Clause` as a formula, such as
$(a \vee b \vee \neg c) \wedge (\neg a \vee d)$. This needs no extra packages. A CNF with more than
200 literals is shown as text instead. Use `print` to see the numbers of the variables.
