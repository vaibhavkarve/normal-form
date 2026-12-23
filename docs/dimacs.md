# The DIMACS format

DIMACS CNF is the plain-text format that nearly every SAT solver reads. It stores a Boolean
formula in [conjunctive normal form](theory.md#variables-literals-clauses-and-cnfs) (CNF): an "and" of clauses, where each clause is an "or" of
variables and negated variables. Benchmark collections use this format too, usually in files
ending in `.cnf`.

The format is named after [DIMACS](http://dimacs.rutgers.edu/), the Center for Discrete
Mathematics and Theoretical Computer Science at Rutgers University. DIMACS introduced it for a
solver challenge in 1993.

**Official reference:**
[*Satisfiability: Suggested Format*](https://archive.dimacs.rutgers.edu/archive/pub/challenge/sat/doc/satformat.tex)
(DIMACS, last revised May 8, 1993), in the DIMACS archive. That file is LaTeX source; there is a
[PDF copy](https://www.cs.ubc.ca/~babic/doc/dimacs_cnf.pdf) at the University of British
Columbia.

## Reading a file

Here is $(1 \vee \neg 3) \wedge (\neg 1 \vee 2 \vee 3)$:

```text
c A small example
p cnf 3 2
1 -3 0
-1 2 3 0
```

<figure class="fig">
--8<-- "docs/assets/figures/dimacs.svg"
<figcaption><strong>Figure 1. A DIMACS file, line by line.</strong> The 0 at the end of a line is not a literal. It marks the end of a clause.</figcaption>
</figure>

[`plot_matrix`](plots.md) draws this CNF as a grid, with variables 1 to 3 as the letters a to c:

<figure class="fig">
--8<-- "docs/assets/figures/plot-dimacs.svg"
<figcaption><strong>Figure 2. The CNF in the file.</strong> Each row is one clause of the file, and each sign is one of its integers.</figcaption>
</figure>

- **Comments** start with `c`. Programs ignore them.
- **The problem line**, `p cnf 3 2`, says that this is a CNF with 3 variables and 2 clauses. It
  comes before every clause.
- **Clauses** are lists of integers. `3` is variable 3 and `-3` is its negation. `0` is not a
  literal: it marks the end of a clause.

A clause ends at the `0`, not at the end of the line. So a clause can span several lines, and
several clauses can share one line. Variables are numbered from 1 up to the number in the
problem line, but they don't all have to appear.

normal-form uses the same integers for its literals, so a file and a `Cnf` look alike:

```pycon
>>> from normal_form.cnf import Cnf, cnf
>>> from normal_form.sat import cnf_from_dimacs, cnf_to_dimacs
>>> x: Cnf = cnf_from_dimacs("""c A small example
... p cnf 3 2
... 1 -3 0
... -1 2 3 0
... """)
>>> x == cnf([[1, -3], [-1, 2, 3]])
True
>>> print(cnf_to_dimacs(x))
p cnf 3 2
-3 1 0
-1 2 3 0

```

## Where files differ

The 1993 document is only a suggestion, and many files and tools now differ from it. This table
shows what [`cnf_from_dimacs`](sat.md#normal_form.sat.cnf_from_dimacs) does in those cases:

| Question | 1993 document | `cnf_from_dimacs` |
| --- | --- | --- |
| Where can comments go? | Before the problem line | Anywhere, on a line of their own |
| Can a clause span lines? | Yes | Yes. The [SAT Competition](https://satcompetition.github.io/2026/benchmarks.html) asks for each clause on one line, which is how `cnf_to_dimacs` writes them |
| Does the last clause need its `0`? | Yes, but its own example leaves it out | Yes. Otherwise it raises a `ValueError` |
| Must the clause count be right? | Yes, by definition | Yes. Otherwise it raises a `ValueError` |
| Can a clause be empty? | Not mentioned | Yes. A lone `0` is the clause that is always false |
| What does a line with just `%` mean? | Not mentioned | The end of the clauses, as in [SATLIB](https://www.cs.ubc.ca/~hoos/SATLIB/benchm.html) files |

For example, the last clause here has no `0`:

```pycon
>>> cnf_from_dimacs("p cnf 2 2\n1 0\n-1 2")
Traceback (most recent call last):
    ...
ValueError: The last Clause does not end with 0.

```

A `Cnf` doesn't remember everything in a file. Comments, the order of clauses, repeated clauses
and unused variables are lost. So if you read a file and write it out again, its problem line
can change.

[`cnf_to_dimacs`](sat.md#normal_form.sat.cnf_to_dimacs) simplifies the CNF with [`tauto_reduce`](cnf.md#normal_form.cnf.tauto_reduce) first, because DIMACS has no way to
write the [constants `TRUE` and `FALSE`](theory.md#the-constants-true-and-false) inside a clause. A CNF that is always true becomes a
file with no clauses. A CNF that reduces to false becomes a file with one empty clause:

```pycon
>>> print(cnf_to_dimacs(cnf([[1, -1]])))
p cnf 0 0
>>> from normal_form.cnf import FALSE_CNF
>>> print(cnf_to_dimacs(FALSE_CNF))
p cnf 0 1
0

```

For reading and writing files on disk, see the
[User guide](user-guide.md#read-and-write-dimacs). To test a solver that reads this format, see
[Testing SAT code](testing-sat-code.md#testing-a-solver-that-reads-dimacs-files).
