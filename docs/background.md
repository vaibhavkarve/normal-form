# Background: graph satisfiability and graphsat

normal-form began as part of the PhD research that I
([Vaibhav Karve](https://vaibhavkarve.github.io)) did in the Department of Mathematics at the
University of Illinois at Urbana-Champaign.

## How it started

Working under the supervision of [Anil N. Hirani](https://faculty.math.illinois.edu/~hirani/),
I developed a new [decision problem](https://en.wikipedia.org/wiki/Decision_problem) called **GraphSAT**. Take a CNF, which is a Boolean formula
in [conjunctive normal form](theory.md#variables-literals-clauses-and-cnfs). Make a vertex of each variable and an edge of each clause, and
ignore which literals were negated. The result is a graph, and many CNFs share the same graph.
GraphSAT asks whether *every* CNF on a given graph is
[satisfiable](theory.md#truth-assignments-and-satisfiability).

<figure class="fig">
--8<-- "docs/assets/figures/cnf-to-graph.svg"
<figcaption><strong>Figure 1. Two CNFs, one graph.</strong> Each variable becomes a vertex and each clause becomes an edge. The negations are ignored, so both CNFs give the same triangle.</figcaption>
</figure>

[Plots](plots.md) of the two CNFs, with variables 1 to 3 as the letters a to c, show what they share:

<figure class="fig">
<div class="plots">
<div>
<p>First CNF</p>
--8<-- "docs/assets/figures/plot-triangle-1.svg"
</div>
<div>
<p>Second CNF</p>
--8<-- "docs/assets/figures/plot-triangle-2.svg"
</div>
</div>
<figcaption><strong>Figure 2. Same places, different signs.</strong> Each row has tiles in the columns of the two vertices that its edge joins. Only the signs differ.</figcaption>
</figure>

The theory soon led me to computer searches for small unsatisfiable CNFs. I wanted to do those
searches in Python, with a clear view of everything inside: the CNFs, their literals, their
assignments, their satisfiability, and every intermediate step of a calculation. The result was
[graphsat](https://github.com/vaibhavkarve/graphsat), a GPL-licensed library written in a
functional and [literate programming](https://en.wikipedia.org/wiki/Literate_programming) style. It let me compute my results, and publish the code
alongside my [thesis and papers](#thesis-papers-and-software).

## Why normal-form is separate

Later, I realized that graphsat was doing too many jobs. It dealt with CNFs, with graphs and
multi-[hypergraphs](https://mathworld.wolfram.com/Hypergraph.html), and with the GraphSAT problem itself. This goes against the
[single-responsibility principle](https://en.wikipedia.org/wiki/Single-responsibility_principle), which says that one piece of software should do one job. So I
split graphsat into several libraries, and the part about CNFs became normal-form.

Since then, I have found more uses for normal-form. [Why normal-form?](why.md) describes them,
starting with testing SAT code.

## normal-form and graphsat

Today the two packages divide the work like this:

| normal-form | graphsat |
| --- | --- |
| Variables, literals, clauses and CNFs | Graphs, hypergraphs and multi-hypergraphs |
| [Simplifying](user-guide.md#simplify) and [combining](user-guide.md#build-cnfs) CNFs | Local graph rewriting, and checking reduction rules |
| Checking whether a CNF is [satisfiable](user-guide.md#check-satisfiability) | Checking whether a graph is satisfiable |

graphsat depends on normal-form, but normal-form does not depend on graphsat. If you only need
CNFs, you only need normal-form.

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
