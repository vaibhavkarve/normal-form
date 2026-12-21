# Background: graph satisfiability and graphsat

normal-form came out of [Vaibhav Karve](https://vaibhavkarve.github.io)'s PhD research on graph
satisfiability with [Anil N. Hirani](https://faculty.math.illinois.edu/~hirani/), in the
Department of Mathematics at the University of Illinois at Urbana-Champaign.

!!! warning "Placeholder: research narrative"

    To be written by the author: what question the research asked, what it found, and how the
    code came to be a separate package.

## normal-form and graphsat

[graphsat](https://github.com/vaibhavkarve/graphsat) is the Python package for that research. It
works with graphs, hypergraphs and multi-hypergraphs, and asks questions about the CNFs that live
on them. The two packages divide the work:

| normal-form | graphsat |
| --- | --- |
| Variables, literals, clauses and CNFs | Graphs, hypergraphs and multi-hypergraphs |
| Simplifying and combining CNFs | Local graph rewriting, and checking reduction rules |
| Checking whether a CNF is satisfiable | Checking whether a graph is satisfiable |

graphsat depends on normal-form, and not the other way round. If you only need CNFs, you only
need normal-form.

## Thesis, papers and software

- **Thesis:** *[PLACEHOLDER: title, year and link]*
- **Papers:** *[PLACEHOLDER: titles, authors, years and links]*
- **graphsat software:** [doi:10.5281/zenodo.4662169](https://zenodo.org/record/4662169)
