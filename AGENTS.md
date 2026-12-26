# Agent instructions

How to work on `normal-form`. These rules apply to every change, whoever or
whatever makes it.

## Workflow

- One pull request per change.
- After every change, run these three in this order, and fix each before moving on:

  ```shell
  just lint       # ruff check (docstring and annotation rules), ruff format --check,
                  # and the variable-annotation check
  just typecheck  # ty only
  just test       # pytest on Python 3.11 and 3.14, fails below 100% coverage
  ```

  Keep `lint` and `typecheck` as separate recipes. If `just` is missing, install
  it with `uv tool install rust-just`. `just fmt` applies ruff's fixes and
  formatting. Tests need the `minisat` executable (`sudo apt-get install minisat`).
- Test only the oldest and newest supported Python versions (3.11 and 3.14),
  locally and in CI.
- To run a subset of tests, pass `--no-cov`, for example
  `uv run pytest normal_form/tests/test_cnf.py --no-cov`.
- For a change that may affect speed, run `just bench-compare` and put its table in
  the pull request. Add a benchmark to `benchmarks/` for new code that is likely
  to be slow. See `docs/performance.md`.
- Every merge to `main` releases a new patch version automatically. For a minor
  or major release, run `just bump minor` (or `major`) and merge that PR.

## Code

- Every module, class and function outside `normal_form/tests/` has a
  Google-style docstring. ruff enforces this for public names only.
- Prefer small functions composed with `map`, `filter` and `itertools` over
  classes, as the README's Principles section describes.
- Avoid boolean blindness: a bare `True` or `False` at a call site must say
  what it means.
  - Every `bool` parameter is keyword-only (after `*`), in public and private
    functions alike, so calls read `f(cnf, progress=False)`, never `f(cnf, False)`.
    ruff's `FBT` rules enforce this. Tests may take positional bools (pytest passes
    parametrized values by name) and may pass them to check that they are refused.
    Add a test that a new public `bool` option is keyword-only.
  - When a value has more than two cases, or a `bool` would hide what it stands
    for, use an `Enum`, a `Literal` or a named type instead, as `steps` does with
    `True | "latex"`, and as the satchecks do with `SatCnf | UnsatCnf`.
  - Where the bool is the data itself, such as a truth value being converted,
    silence `FBT001` on that line with a `noqa` that says why.
- Annotate every variable, parameter and return type, everywhere: the library,
  tests and benchmarks. This is enforced, and ty checks the types:
  - ruff's `ANN` rules require annotated parameters and return types (tests
    return `-> None`), and forbid `Any` in them; use `object` for "anything".
  - `normal_form/tests/test_variable_annotations.py` (run by `just lint` and
    `just test`) requires every name bound by `=` to be annotated where it is
    first assigned in its scope: `x: int = 1`. For tuple unpacking, declare the
    names first (`head: str` and `rest: list[str]` on their own lines, then
    `head, *rest = ...`). Type aliases use `X: TypeAlias = ...`.
  - Exempt, because Python can't annotate them where they are bound: `for`
    targets, comprehension variables, `with ... as`, `except ... as`, `:=`,
    `match` captures, lambda parameters and `_`. Also exempt: Enum members,
    which must not be annotated, and `NewType`/`TypeVar` definitions.
- No new `# pragma: no cover` to reach coverage. `if __name__ == "__main__":`
  blocks are excluded from coverage already.

## Tests

- Test public behaviour and invariants.
- 100% line and branch coverage is enforced on every run. New code needs a
  test for every branch.
- Consider a [Hypothesis](https://hypothesis.readthedocs.io/) property first
  for every new test. Use fixed examples only when a property doesn't fit:
  too slow per example, or a fixed table that reads better.
- `normal_form/tests/conftest.py` registers the `st.from_type` strategies for
  `Variable`, `Clause` and `Cnf`, and the Hypothesis profiles. `Lit` is the
  union `int | Bool`, which `st.from_type` can't register, so import
  `lit_strategy` from the conftest instead.
- Cap a slow property at a share of the profile's examples, such as
  `settings(max_examples=max(10, settings().max_examples // 10))`, not at a
  fixed number. A fixed number would also cap the thorough profile.
- Search harder with `uv run pytest --no-cov --hypothesis-profile=thorough`
  (5,000 examples per property).
- Warnings are errors in tests (`filterwarnings = ["error"]`).

## Docs

- `README.md` is the single source for the docs home page
  (`docs/index.md` includes it, except the banner and the plots, which it replaces with
  versions that follow the site's light or dark switch). Change those in both files.
- A new module needs a page: run `just _write_md` and add it to the API
  Reference in `mkdocs.yml`. CI builds the docs with `mkdocs build --strict`.
  Link the page to the guides that use the module. The build fails on a link to a heading
  or a function that doesn't exist.
- Examples in the guide pages are tested by `normal_form/tests/test_docs.py`: `python`
  blocks are run, and `pycon` blocks (with `>>>`) also have their output checked. Add a
  new guide page with examples to `GUIDES` there. Annotate variables in them too.
- `docs/assets/figures/generate.py` draws the figures of the guide pages. After you change
  it, or a table in `docs/benchmarks.md`, run `just figures` and commit the SVG files. A
  test fails if they are out of date.
- When a guide page discusses an example CNF, show a plot of it. Add the CNF to `PLOTS` in
  `generate.py`, and run `just figures`. Plots name variables with letters, so say which
  letters stand for which numbers if the page uses numbers.
- A plot of an unsatisfiable CNF always has its unsatisfiable core highlighted. `generate.py`
  does this by itself.

## Catalogue

`catalogue/` holds the minimally unsatisfiable CNFs with up to 3 variables. It is not part of the
package on PyPI. `just catalogue` rebuilds it and `docs/catalogue.md`; don't edit them by hand. An
`id` that has been merged never changes.

## Contributions

Outside contributions come as issues only. See [CONTRIBUTING.md](CONTRIBUTING.md).
