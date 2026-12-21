# Agent instructions

How to work on `normal-form`. These rules apply to every change, whoever or
whatever makes it.

## Workflow

- One pull request per change.
- After every change, run these three in this order, and fix each before moving on:

  ```shell
  just lint       # ruff check (including docstring rules) and ruff format --check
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
- Add type hints everywhere; ty checks them.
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
  `Variable`, `Lit`, `Clause` and `Cnf`, and the Hypothesis profiles.
- Cap a slow property at a share of the profile's examples, such as
  `settings(max_examples=max(10, settings().max_examples // 10))`, not at a
  fixed number. A fixed number would also cap the thorough profile.
- Search harder with `uv run pytest --no-cov --hypothesis-profile=thorough`
  (5,000 examples per property).
- Warnings are errors in tests (`filterwarnings = ["error"]`).

## Docs

- `README.md` is the single source for the docs home page
  (`docs/index.md` includes it).
- A new module needs a page: run `just _write_md` and add it to the API
  Reference in `mkdocs.yml`. CI builds the docs with `mkdocs build --strict`.

## Contributions

Outside contributions come as issues only. See [CONTRIBUTING.md](CONTRIBUTING.md).
