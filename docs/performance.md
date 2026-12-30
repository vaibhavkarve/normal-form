# Performance

This page is for people who are changing normal-form. To see how fast normal-form is, read
[Benchmarks](benchmarks.md) instead.

The `benchmarks/` folder holds [pytest-benchmark](https://pytest-benchmark.readthedocs.io/)
benchmarks. They exist to answer one question: **did this change make anything faster or
slower?** Nothing is stored between runs, so there is no history of results. Instead, each
comparison times two versions on the same machine: the *base* (the version you compare against)
and your change.

## Running the benchmarks

```shell
just bench                 # time everything once (about 45 seconds)
just bench "-k solver"     # only the benchmarks whose names match
just bench-compare         # compare the working tree against origin/main
just bench-compare v0.1.16 --threshold 0.1   # against another ref, flag changes over 10%
```

`just bench-compare` works in four steps:

1. It checks out the base ref in a temporary git worktree.
2. It runs the working tree's benchmarks against the base's library code.
3. It runs the same benchmarks against the working tree's library code.
4. It prints a Markdown table that compares the two.

Uncommitted changes are included on the working-tree side. Both sides run the same benchmark
files, so if a benchmark uses a function that the base lacks, it is reported as *new*.

Each benchmark is compared by its fastest round, because that number is the least affected by
other programs on the machine. A change counts as *slower* or *faster* only when it is more
than the threshold (default 20%). Anything smaller is treated as noise.

The iteration order of a set depends on Python's string hashing, and some reductions take very
different times for different orders. So both recipes set `PYTHONHASHSEED=0`, which makes
repeated runs agree to within a few percent. If you run `pytest benchmarks` by hand, set it
too.

## In CI

The *Benchmarks* workflow runs `just bench-compare` on every pull request that touches the
library, the benchmarks or the dependencies. It writes the table to the job summary and adds a
warning for each regression. Shared GitHub runners are noisy, so the job never fails a pull
request. If you see a warning, run the comparison again on your own machine.

## What is measured

| File | Benchmarks |
| --- | --- |
| `test_bench_cnf.py` ([`cnf`](cnf.md)) | `lit`, `clause`, `cnf`, `tauto_reduce` (also on an already reduced Cnf), `assign` and `cnf_variables` on random 3-SAT Cnfs of increasing size |
| `test_bench_simplify.py` ([`cnf_simplify`](cnf_simplify.md)) | `tautologically_reduce_cnf`, `reduce_distance_one_clauses` and `reduce_cnf` |
| `test_bench_isomorphism.py` ([`isomorphism`](isomorphism.md)) | `canonical_form` and `first_forms` on random 3-SAT Cnfs, and listing the minimally unsatisfiable 3-CNFs on 4 variables |
| `test_bench_minimization.py` ([`minimization`](minimization.md)) | a smallest CNF for random Boolean functions and for random 3-CNFs, and for all functions of 3 variables |
| `test_bench_prop.py` ([`prop`](prop.md)) | growth of `cnf_and_cnf`, `cnf_or_cnf` and `neg_cnf` |
| `test_bench_saturation.py` ([`sat`](sat.md)) | checking whether a CNF is minimally unsatisfiable, and whether it is saturated |
| `test_bench_sat.py` ([`sat`](sat.md)) | the brute-force solver as the number of variables grows, PySAT, MiniSat and z3 side by side (and PySAT without normal-form), and [DIMACS](dimacs.md) conversion |
| `test_bench_unsat_core.py` ([`sat`](sat.md)) | finding a minimal unsatisfiable core, and a smallest one |

The [Benchmarks](benchmarks.md#how-these-were-measured) page uses the same formulas. They are random 3-SAT at the phase transition (about 4.26 clauses per variable). A
seeded generator in `benchmarks/instances.py` makes them, so every run times the same formulas.

## Adding a benchmark

Add a `test_*` function to a file in `benchmarks/`. The function takes the `benchmark` fixture,
and it should build its input outside the timed call:

```python
@pytest.mark.benchmark(group="my_function")
@pytest.mark.parametrize("n", [10, 50])
def test_my_function(benchmark, n):
    benchmark(my_function, random_3sat(n))
```

A comparison runs the whole suite twice. To keep comparisons quick, keep the suite under about
a minute.
