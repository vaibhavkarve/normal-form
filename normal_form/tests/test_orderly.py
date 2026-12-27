"""Tests of the parts of the orderly search that `enumerate_cnfs` doesn't show."""

import math
import multiprocessing
from array import array
from collections.abc import Generator
from pathlib import Path

import pytest

from normal_form import _orderly, isomorphism


def tables(n_vars: int) -> _orderly.Tables:
    """Return the tables of a search for minimally unsatisfiable Cnfs."""
    candidates: list[isomorphism._Candidate] = isomorphism._candidates(n_vars, None, None)
    return _orderly.build_tables(
        n_vars,
        [item.clause for item in candidates],
        [item.falsified for item in candidates],
        None,
        minimally_unsat=True,
    )


def found(searched: _orderly.Tables) -> list[array]:
    return list(_orderly.search(searched, processes=1, progress=False))


def test_one_set_of_tables_can_be_searched_twice() -> None:
    searched: _orderly.Tables = tables(3)
    assert found(searched) == found(searched)
    assert len(found(searched)) == 39


def test_tables_of_many_variables_do_not_fit() -> None:
    # The sizes are those of the 2-Clauses, which are 2 n (n - 1) in number.
    assert _orderly.fits(6, 60)
    assert not _orderly.fits(7, 84)


def test_cnfs_are_written_out_before_memory_fills(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected: list[array] = found(tables(3))
    monkeypatch.setattr(_orderly, "_BUFFERED", 1)
    assert found(tables(3)) == expected


def test_a_worker_searches_every_task_that_is_left(tmp_path: Path) -> None:
    searched: _orderly.Tables = tables(3)
    tasks: list[_orderly.Node] = []
    spool: _orderly.Spool = _orderly.Spool(tmp_path, "")
    _orderly.walk(searched, _orderly.root(searched), spool, tasks)
    spool.flush()
    _orderly.walk_tasks(searched, tasks, multiprocessing.Value("i", 0), tmp_path)
    assert list(_orderly._read(tmp_path)) == found(searched)


def test_closing_a_parallel_search_stops_its_workers(tmp_path: Path) -> None:
    searched: _orderly.Tables = tables(4)
    tasks: list[_orderly.Node] = []
    _orderly.walk(searched, _orderly.root(searched), _orderly.Spool(tmp_path, ""), tasks)
    running: Generator[int] = _orderly._walk_in_parallel(
        searched, tasks, tmp_path, processes=2
    )
    assert 0 <= next(running) <= len(tasks)
    running.close()
    assert not multiprocessing.active_children()


def test_a_failed_worker_is_an_error() -> None:
    _orderly._check_exit(0)
    with pytest.raises(RuntimeError, match="exit code 1"):
        _orderly._check_exit(1)


def test_clause_images_are_the_renamings() -> None:
    searched: _orderly.Tables = tables(3)
    renamings: int = math.factorial(3) * 2**3
    for row in searched.images:
        # Each renaming sends a Clause to exactly one Clause.
        assert sum(image.bit_count() for image in row) == renamings
