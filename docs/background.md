# Background: graph satisfiability and graphsat

I'm [Vaibhav Karve](https://vaibhavkarve.github.io), the author of normal-form. It began as part
of my PhD research in the Department of Mathematics at the University of Illinois at
Urbana-Champaign.

## How it started

Working under the supervision of [Anil N. Hirani](https://faculty.math.illinois.edu/~hirani/), I
developed a new decision problem called **GraphSAT**. Take a CNF, make a vertex of each variable
and an edge of each clause, and forget which literals were negated. What is left is a graph, and
many CNFs share the same one. GraphSAT asks whether *every* CNF on a given graph is satisfiable.

The theory soon led me to computer searches for small unsatisfiable CNFs. I wanted to do those in
Python, with a clear view of everything inside: the CNFs, their literals, their assignments,
their satisfiability, and every intermediate step of a calculation. The result was
[graphsat](https://github.com/vaibhavkarve/graphsat), a GPL-licensed library written in a
functional and literate programming style. It let me compute my results, and publish the code
alongside my [thesis and papers](#thesis-papers-and-software).

## Why normal-form is separate

Later, I realized that graphsat was doing too many jobs. It dealt with CNFs, with graphs and
multi-hypergraphs, and with the GraphSAT problem itself, which goes against the
single-responsibility principle: one piece of software, one job. So I split it into several
libraries, and the part about CNFs became normal-form.

Since then, I have found gaps in the existing tools that normal-form is a good fit for.
[Why normal-form?](why.md) describes them, starting with testing SAT code.

## normal-form and graphsat

Today the two packages divide the work like this:

| normal-form | graphsat |
| --- | --- |
| Variables, literals, clauses and CNFs | Graphs, hypergraphs and multi-hypergraphs |
| Simplifying and combining CNFs | Local graph rewriting, and checking reduction rules |
| Checking whether a CNF is satisfiable | Checking whether a graph is satisfiable |

graphsat depends on normal-form, and not the other way round. If you only need CNFs, you only
need normal-form.

## Thesis, papers and software

- **Thesis:** Vaibhav Karve,
  [*Graphical structure of unsatisfiable boolean formulae*](https://hdl.handle.net/2142/110504),
  PhD thesis, University of Illinois at Urbana-Champaign, 2021.
- **Paper:** Vaibhav Karve and Anil N. Hirani,
  [*The complete set of minimal simple graphs that support unsatisfiable 2-CNFs*](https://doi.org/10.1016/j.dam.2019.12.017),
  Discrete Applied Mathematics. Also on [arXiv](https://arxiv.org/abs/1812.10849) (2018).
- **Paper:** Vaibhav Karve and Anil N. Hirani,
  [*GraphSAT – a decision problem connecting satisfiability and graph theory*](https://arxiv.org/abs/2105.11390),
  arXiv, 2021.
- **Software:** graphsat, [doi:10.5281/zenodo.4662169](https://zenodo.org/record/4662169).
