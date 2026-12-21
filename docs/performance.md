# Performance

This page is for people changing normal-form. For how fast it is, see
[Benchmarks](benchmarks.md).

The `benchmarks/` folder holds [pytest-benchmark](https://pytest-benchmark.readthedocs.io/)
benchmarks. They exist to answer one question: **did this change make anything faster or
slower?** Nothing is stored between runs and there is no history of results; each comparison
times the base and the change side by side on the same machine.

## Running the benchmarks

```shell
just bench                 # time everything once (about 45 seconds)
just bench "-k solver"     # only the benchmarks whose names match
just bench-compare         # compare the working tree against origin/main
just bench-compare v0.1.16 --threshold 0.1   # against another ref, flag changes over 10%
```

`just bench-compare` checks out the base ref in a temporary git worktree, runs the working
tree's benchmarks against the base's library code, runs them again against the working tree,
and prints a Markdown table. Because both sides run the same benchmark files, a benchmark of
a function the base lacks is reported as *new*. Uncommitted changes are included on the
working-tree side.

Each benchmark is compared by its fastest round, the statistic least affected by other
programs on the machine. A change counts as *slower* or *faster* only when it is more than the
threshold (default 20%); anything smaller is treated as noise.

Iteration order of sets depends on Python's string hashing, and some reductions take very
different times for different orders. Both recipes therefore set `PYTHONHASHSEED=0`, which
makes repeated runs agree to within a few percent. If you run `pytest benchmarks` by hand,
set it too.

## In CI

The *Benchmarks* workflow runs `just bench-compare` on every pull request that touches the
library, the benchmarks or the dependencies. It writes the table to the job summary and adds a
warning for each regression. Shared GitHub runners are noisy, so the job never fails a pull
request; treat a warning as a prompt to rerun locally.

## What is measured

| File | Benchmarks |
| --- | --- |
| `test_bench_cnf.py` | `lit`, `clause`, `cnf`, `tauto_reduce` (also on an already reduced Cnf), `assign` and `cnf_variables` on growing random 3-SAT Cnfs |
| `test_bench_simplify.py` | `tautologically_reduce_cnf`, `reduce_distance_one_clauses` and `reduce_cnf` |
| `test_bench_prop.py` | growth of `cnf_and_cnf`, `cnf_or_cnf` and `neg_cnf` |
| `test_bench_sat.py` | the brute-force solver as the number of variables grows, PySAT, MiniSat and z3 side by side (and PySAT without normal-form), and DIMACS conversion |

Instances are random 3-SAT at the phase transition (about 4.26 clauses per variable), made by
a seeded generator in `benchmarks/instances.py`, so every run times the same formulas.

## Adding a benchmark

Add a `test_*` function that takes the `benchmark` fixture to a file in `benchmarks/`, and
build its input outside the timed call:

```python
@pytest.mark.benchmark(group="my_function")
@pytest.mark.parametrize("n", [10, 50])
def test_my_function(benchmark, n):
    benchmark(my_function, random_3sat(n))
```

Keep the whole suite under about a minute, so that a comparison, which runs it twice, stays
quick.
