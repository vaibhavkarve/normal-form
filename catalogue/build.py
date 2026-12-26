"""Build the catalogue of small minimally unsatisfiable CNFs.

A CNF is *minimally unsatisfiable* if it is unsatisfiable, but removing any clause makes it
satisfiable. The catalogue holds one such CNF from each isomorphism class: two CNFs are the
same if renaming and flipping variables turns one into the other.

``just catalogue`` writes three files:

* ``catalogue/minimally-unsatisfiable.jsonl``: one CNF per line.
* ``catalogue/versions.json``: the versions of normal-form and canonaut that wrote it.
* ``docs/catalogue.md``: the page of the docs site that shows the CNFs.

An entry keeps its ``id`` when the catalogue is built again, even if a new version of
canonaut picks a different CNF to stand for its class. Pass ``--max-n`` and ``--out`` to
build a larger catalogue somewhere else, and ``--dimacs`` to write DIMACS copies.
"""

import argparse
import json
from collections import Counter
from collections.abc import Iterable, Sequence
from importlib.metadata import version
from pathlib import Path
from typing import NamedTuple, TypedDict

from normal_form.cnf import Cnf, cnf, int_repr
from normal_form.isomorphism import automorphism_count, canonical_form, enumerate_cnfs
from normal_form.sat import cnf_to_dimacs, cnf_variables

HERE: Path = Path(__file__).resolve().parent
PAGE: Path = HERE.parent / "docs" / "catalogue.md"
DATA_NAME: str = "minimally-unsatisfiable.jsonl"
VERSIONS_NAME: str = "versions.json"
MAX_N: int = 3
"""The catalogue in the repository has every class with at most this many variables."""


class Entry(TypedDict):
    """One line of the catalogue.

    Attributes:
        id: ``mu-<n>-<m>-<number>``. It never changes once given out.
        n: the number of variables.
        m: the number of clauses.
        clauses: the clauses, as lists of nonzero integers.
        automorphisms: how many ways of renaming and flipping variables leave the CNF
            unchanged.
    """

    id: str
    n: int
    m: int
    clauses: list[list[int]]
    automorphisms: int


class Size(NamedTuple):
    """The number of variables and of clauses of a CNF."""

    n: int
    m: int


def entry_cnf(entry: Entry) -> Cnf:
    """Return the CNF of an entry."""
    return cnf(entry["clauses"])


def read_entries(path: Path) -> list[Entry]:
    """Read a catalogue file, or return no entries if there is none."""
    if not path.exists():
        return []
    return list(map(json.loads, path.read_text().splitlines()))


def build(max_n: int, previous: Iterable[Entry] = ()) -> list[Entry]:
    """List the classes with at most ``max_n`` variables, as catalogue entries.

    Args:
        max_n: the largest number of variables.
        previous: the entries of an earlier build. A class that is among them keeps its
            ``id`` and its clauses.

    Returns:
        The entries, ordered by number of variables, then of clauses, then ``id``.

    Raises:
        ValueError: if an entry of ``previous`` with at most ``max_n`` variables matches
            no class, so that its ``id`` would be lost.
    """
    known: dict[Cnf, Entry] = {
        canonical_form(entry_cnf(entry)): entry for entry in previous if entry["n"] <= max_n
    }
    used: Counter[Size] = Counter()
    for entry in known.values():
        size: Size = Size(entry["n"], entry["m"])
        used[size] = max(used[size], int(entry["id"].rsplit("-", 1)[1]))
    entries: list[Entry] = []
    for n in range(1, max_n + 1):
        for found in enumerate_cnfs(n, minimally_unsat=True, progress=False):
            old: Entry | None = known.pop(found, None)
            if old is None:
                size = Size(n, len(found))
                used[size] += 1
                old = {
                    "id": f"mu-{n}-{size.m}-{used[size]}",
                    "n": n,
                    "m": size.m,
                    "clauses": [
                        [int(str(literal)) for literal in row] for row in int_repr(found)
                    ],
                    "automorphisms": automorphism_count(found),
                }
            entries.append(old)
    if known:
        lost: str = ", ".join(sorted(entry["id"] for entry in known.values()))
        raise ValueError(f"These entries are no longer found: {lost}")
    return sorted(entries, key=lambda e: (e["n"], e["m"], int(e["id"].rsplit("-", 1)[1])))


def data_text(entries: Iterable[Entry]) -> str:
    """Write entries as JSON Lines."""
    return "".join(f"{json.dumps(entry)}\n" for entry in entries)


def latex(entry: Entry) -> str:
    r"""Write the CNF of an entry in LaTeX, such as ``(\neg 1) \wedge (1)``."""
    return r" \wedge ".join(
        "("
        + r" \vee ".join(
            rf"\neg {-literal}" if literal < 0 else str(literal)
            for literal in sorted(clause, key=abs)
        )
        + ")"
        for clause in entry["clauses"]
    )


def page_text(entries: Sequence[Entry]) -> str:
    """Write the page of the docs site that shows the catalogue."""
    sizes: Counter[Size] = Counter(Size(entry["n"], entry["m"]) for entry in entries)
    variables: list[int] = sorted({size.n for size in sizes})
    lines: list[str] = [
        "<!-- Written by catalogue/build.py. Run `just catalogue` to change it. -->",
        "",
        "# Catalogue of minimally unsatisfiable CNFs",
        "",
        "A CNF is [minimally unsatisfiable](theory.md#terms-that-are-not-standard-everywhere)",
        "if it is unsatisfiable, but removing any clause makes it satisfiable. Every",
        "unsatisfiable CNF contains one. This page lists them up to renaming and flipping",
        "variables: one CNF stands for all those that differ only in this way.",
        "",
        f"The list is complete for up to {max(variables)} variables. "
        "[Counting CNFs](counting.md#minimally-unsatisfiable-cnfs)",
        "plots some of them.",
        "",
        "## Download",
        "",
        f"[`{DATA_NAME}`]"
        f"(https://github.com/vaibhavkarve/normal-form/blob/main/catalogue/{DATA_NAME})",
        "has one CNF per line, in [JSON Lines](https://jsonlines.org/):",
        "",
        "```json",
        json.dumps(next(e for e in entries if e["id"] == "mu-2-3-1")),
        "```",
        "",
        "| Field | Meaning |",
        "| --- | --- |",
        "| `id` | A name that stays the same when the catalogue is built again |",
        "| `n` | The number of variables |",
        "| `m` | The number of clauses |",
        "| `clauses` | The clauses. A negative number is a negated variable |",
        "| `automorphisms` | How many renamings and flips leave the CNF unchanged |",
        "",
        "## Build a larger one",
        "",
        "In a copy of the repository, this command adds the classes with 4 variables, and",
        "writes each CNF as a [DIMACS](dimacs.md) file too:",
        "",
        "```shell",
        "uv run python catalogue/build.py --max-n 4 --out build --dimacs build/dimacs",
        "```",
        "",
        "## How many there are",
        "",
        "| Variables | Classes | By number of clauses |",
        "| --- | --- | --- |",
    ]
    for n in variables:
        by_m: list[str] = [
            f"{size.m} clauses: {count}"
            for size, count in sorted(sizes.items())
            if size.n == n
        ]
        total: int = sum(count for size, count in sizes.items() if size.n == n)
        lines.append(f"| {n} | {total} | {', '.join(by_m)} |")
    for n in variables:
        lines += [
            "",
            f"## {n} variable{'s' if n > 1 else ''}",
            "",
            "| ID | CNF | Symmetries |",
            "| --- | --- | --- |",
            *(
                f"| `{e['id']}` | ${latex(e)}$ | {e['automorphisms']} |"
                for e in entries
                if e["n"] == n
            ),
        ]
    return "\n".join(lines) + "\n"


def write_dimacs(entries: Iterable[Entry], folder: Path) -> None:
    """Write each entry to ``<id>.cnf`` in ``folder``, in the DIMACS format."""
    folder.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        found: Cnf = entry_cnf(entry)
        assert len(cnf_variables(found)) == entry["n"]
        (folder / f"{entry['id']}.cnf").write_text(cnf_to_dimacs(found))


def main(arguments: Sequence[str] | None = None) -> None:
    """Build the catalogue and write its files.

    Args:
        arguments: the command line arguments, or `None` to read them from ``sys.argv``.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="Build the catalogue of small minimally unsatisfiable CNFs."
    )
    parser.add_argument("--max-n", type=int, default=MAX_N, help="most variables")
    parser.add_argument("--out", type=Path, default=HERE, help="folder for the data files")
    parser.add_argument("--dimacs", type=Path, help="folder for one DIMACS file per CNF")
    options: argparse.Namespace = parser.parse_args(arguments)
    # A larger build elsewhere keeps the IDs that the repository has given out.
    previous: list[Entry] = read_entries(options.out / DATA_NAME) or read_entries(
        HERE / DATA_NAME
    )
    entries: list[Entry] = build(options.max_n, previous)
    options.out.mkdir(parents=True, exist_ok=True)
    (options.out / DATA_NAME).write_text(data_text(entries))
    versions: dict[str, str | int] = {
        "complete_up_to_n": options.max_n,
        "normal-form": version("normal-form"),
        "canonaut": version("canonaut"),
    }
    (options.out / VERSIONS_NAME).write_text(json.dumps(versions, indent=2) + "\n")
    if options.dimacs:
        write_dimacs(entries, options.dimacs)
    if options.out.resolve() == HERE and options.max_n == MAX_N:
        PAGE.write_text(page_text(entries))


if __name__ == "__main__":
    main()
