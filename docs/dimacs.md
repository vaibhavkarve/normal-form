# The DIMACS format

DIMACS CNF is the plain-text format that nearly every SAT solver reads. Benchmark collections
use it too, usually in files ending in `.cnf`. It is named after
[DIMACS](http://dimacs.rutgers.edu/), the Center for Discrete Mathematics and Theoretical
Computer Science at Rutgers University, which introduced it for a solver challenge in 1993.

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

- **Comments** start with `c`. Programs ignore them.
- **The problem line**, `p cnf 3 2`, says that this is a CNF with 3 variables and 2 clauses. It
  comes before every clause.
- **Clauses** are lists of integers. `3` is variable 3 and `-3` is its negation. `0` is not a
  literal: it marks the end of a clause.

It is the `0`, not the end of the line, that ends a clause. So a clause can span several lines,
and several clauses can share one. Variables are numbered from 1 up to the number in the problem
line, but they don't all have to appear.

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

The 1993 document is a suggestion, and practice has drifted from it. This is what
`cnf_from_dimacs` does where files or tools disagree:

| Question | 1993 document | `cnf_from_dimacs` |
| --- | --- | --- |
| Where can comments go? | Before the problem line | Anywhere, on a line of their own |
| Can a clause span lines? | Yes | Yes. The [SAT Competition](https://satcompetition.github.io/2026/benchmarks.html) wants each clause on one line, which is how `cnf_to_dimacs` writes them |
| Does the last clause need its `0`? | Yes, but its own example leaves it out | Yes, or it raises a `ValueError` |
| Must the clause count be right? | Yes, by definition | Yes, or it raises a `ValueError` |
| Can a clause be empty? | Not mentioned | Yes. A lone `0` is the clause that is always false |
| What does a line with just `%` mean? | Not mentioned | The end of the clauses, as in [SATLIB](https://www.cs.ubc.ca/~hoos/SATLIB/benchm.html) files |

```pycon
>>> cnf_from_dimacs("p cnf 2 2\n1 0\n-1 2")
Traceback (most recent call last):
    ...
ValueError: The last Clause does not end with 0.

```

A `Cnf` doesn't remember everything in a file. Comments, the order of clauses, repeated clauses
and unused variables are lost, so writing a file back out can change its problem line.

`cnf_to_dimacs` simplifies the CNF with `tauto_reduce` first, because DIMACS has no way to write
the constants `TRUE` and `FALSE` inside a clause. A CNF that is always true becomes a file with no
clauses, and one that reduces to false becomes a file with one empty clause:

```pycon
>>> print(cnf_to_dimacs(cnf([[1, -1]])))
p cnf 0 0
>>> from normal_form.cnf import FALSE_CNF
>>> print(cnf_to_dimacs(FALSE_CNF))
p cnf 0 1
0

```

For reading and writing files on disk, see the
[User guide](user-guide.md#read-and-write-dimacs).
