"""Check the catalogue of minimally unsatisfiable CNFs in ``catalogue/``.

The checks try every assignment, renaming and set of clauses by themselves. They share no
code with the enumeration and the canonical forms that build the catalogue.
"""

import itertools as it
import json
import runpy
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TypeAlias

import pytest

from normal_form.cnf import cnf
from normal_form.sat import cnf_from_dimacs_file

ROOT: Path = Path(__file__).resolve().parents[2]
SCRIPT: dict[str, object] = runpy.run_path(str(ROOT / "catalogue" / "build.py"))
DATA: Path = ROOT / "catalogue" / "minimally-unsatisfiable.jsonl"
ENTRIES: list[dict[str, object]] = list(map(json.loads, DATA.read_text().splitlines()))
Clauses: TypeAlias = frozenset[frozenset[int]]


def clauses_of(entry: dict[str, object]) -> Clauses:
    rows: object = entry["clauses"]
    assert isinstance(rows, list)
    return frozenset(map(frozenset, rows))


def false_under(clause: frozenset[int], n: int) -> int:
    """The set of assignments that make a clause false, one bit for each."""
    return sum(
        1 << x
        for x in range(2**n)
        if all((x >> (abs(lit) - 1) & 1) == (lit < 0) for lit in clause)
    )


def is_minimally_unsat(clauses: Clauses, n: int) -> bool:
    def satisfiable(subset: Clauses) -> bool:
        falsified: int = 0
        for clause in subset:
            falsified |= false_under(clause, n)
        return falsified != 2 ** (2**n) - 1

    return not satisfiable(clauses) and all(satisfiable(clauses - {c}) for c in clauses)


def images(clauses: Clauses, n: int) -> Iterator[Clauses]:
    """The clauses under every renaming and flipping of the variables 1 to n."""
    for order in it.permutations(range(1, n + 1)):
        for signs in it.product((1, -1), repeat=n):
            new: dict[int, int] = {
                old: sign * name
                for old, sign, name in zip(range(1, n + 1), signs, order, strict=True)
            }
            yield frozenset(
                frozenset(new[abs(lit)] if lit > 0 else -new[abs(lit)] for lit in clause)
                for clause in clauses
            )


def every_minimally_unsat(n: int) -> Iterator[Clauses]:
    """Every minimally unsatisfiable set of clauses on the variables 1 to n."""
    every: list[frozenset[int]] = [
        frozenset(sign * var for var, sign in zip(range(1, n + 1), signs, strict=True) if sign)
        for signs in it.product((0, 1, -1), repeat=n)
        if any(signs)
    ]
    masks: list[int] = [false_under(clause, n) for clause in every]
    full: int = 2 ** (2**n) - 1

    def grow(chosen: list[int], start: int) -> Iterator[Clauses]:
        for new in range(start, len(every)):
            picked: list[int] = [*chosen, new]
            seen: int = 0
            twice: int = 0
            for index in picked:
                twice |= seen & masks[index]
                seen |= masks[index]
            # In a minimally unsatisfiable set, and in every part of it, each clause is
            # the only false one under some assignment.
            if all(masks[index] & ~twice for index in picked):
                if seen == full:
                    used: set[int] = {abs(lit) for index in picked for lit in every[index]}
                    if len(used) == n:
                        yield frozenset(every[index] for index in picked)
                else:
                    yield from grow(picked, new + 1)

    return grow([], 0)


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda entry: str(entry["id"]))
def test_entry(entry: dict[str, object]) -> None:
    clauses: Clauses = clauses_of(entry)
    n: object = entry["n"]
    assert isinstance(n, int)
    assert {abs(lit) for clause in clauses for lit in clause} == set(range(1, n + 1))
    assert entry["m"] == len(clauses)
    assert str(entry["id"]).startswith(f"mu-{n}-{len(clauses)}-")
    assert is_minimally_unsat(clauses, n)
    assert entry["automorphisms"] == sum(image == clauses for image in images(clauses, n))


@pytest.mark.parametrize("n", [1, 2, 3])
def test_one_entry_for_each_class(n: int) -> None:
    """The catalogue matches a separate search: nothing is missing, and nothing is twice."""
    listed: list[Clauses] = [clauses_of(e) for e in ENTRIES if e["n"] == n]
    covered: Counter[Clauses] = Counter(
        image for clauses in listed for image in set(images(clauses, n))
    )
    assert set(covered) == set(every_minimally_unsat(n))
    assert set(covered.values()) == {1}


def test_ids_are_unique() -> None:
    assert len({entry["id"] for entry in ENTRIES}) == len(ENTRIES)


def test_files_are_up_to_date(tmp_path: Path) -> None:
    main: Callable[[list[str]], None] = SCRIPT["main"]  # ty: ignore[invalid-assignment]
    main(["--out", str(tmp_path), "--dimacs", str(tmp_path / "dimacs")])
    assert (tmp_path / DATA.name).read_text() == DATA.read_text(), "run `just catalogue`"
    page_text: Callable[[list[dict[str, object]]], str]
    page_text = SCRIPT["page_text"]  # ty: ignore[invalid-assignment]
    assert (ROOT / "docs" / "catalogue.md").read_text() == page_text(ENTRIES), (
        "run `just catalogue`"
    )
    versions: dict[str, object] = json.loads((tmp_path / "versions.json").read_text())
    assert versions["complete_up_to_n"] == 3
    for entry in ENTRIES:
        written: Path = tmp_path / "dimacs" / f"{entry['id']}.cnf"
        assert cnf_from_dimacs_file(written) == cnf(clauses_of(entry))


def test_an_entry_keeps_its_id_and_clauses() -> None:
    build: Callable[[int, list[dict[str, object]]], list[dict[str, object]]]
    build = SCRIPT["build"]  # ty: ignore[invalid-assignment]
    # Another CNF of the class of mu-2-3-1, under an ID that a build would not choose.
    old: dict[str, object] = {
        "id": "mu-2-3-7",
        "n": 2,
        "m": 3,
        "clauses": [[-1], [-2], [1, 2]],
        "automorphisms": 2,
    }
    entries: list[dict[str, object]] = build(2, [old])
    assert old in entries
    assert [e["id"] for e in entries] == ["mu-1-2-1", "mu-2-3-7", "mu-2-3-8", "mu-2-4-1"]


def test_an_id_is_never_dropped() -> None:
    build: Callable[[int, list[dict[str, object]]], list[dict[str, object]]]
    build = SCRIPT["build"]  # ty: ignore[invalid-assignment]
    satisfiable: dict[str, object] = {
        "id": "mu-1-1-1",
        "n": 1,
        "m": 1,
        "clauses": [[1]],
        "automorphisms": 1,
    }
    with pytest.raises(ValueError, match="mu-1-1-1"):
        build(1, [satisfiable])


def test_the_page_is_written_only_for_the_catalogue_in_the_repository() -> None:
    page: Path = ROOT / "docs" / "catalogue.md"
    before: str = page.read_text()
    main: Callable[[list[str]], None] = SCRIPT["main"]  # ty: ignore[invalid-assignment]
    main([])
    assert page.read_text() == before
