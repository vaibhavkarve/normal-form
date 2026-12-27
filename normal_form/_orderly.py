"""Orderly search for Cnfs up to renaming and flipping Variables, in pure Python.

This is the search behind `isomorphism.enumerate_cnfs`. It grows a Cnf by adding Clauses
in increasing order, and keeps it only if its sorted Clause numbers are the first among
those of all its renamings and flips. Every prefix of such a Cnf is first too, so each
class is reached exactly once, and no set of seen Cnfs is needed.

Two things make each step cheap:

* A Clause is a number, and the assignments that make it false are the bits of an int.
* A set of renamings is also one int, with bit :math:`g` for renaming number :math:`g`,
  so one ``&`` or ``|`` acts on all :math:`2^n n!` of them at once.

Found Cnfs are written to files, one set of files per size, so that they can be read back
with fewer Clauses first without being held in memory.

Nothing here is kept in module-level state: a search is described by a `Tables`, which is
passed to every function that needs it.
"""

import functools as ft
import itertools as it
import math
import multiprocessing
import operator
import tempfile
from array import array
from collections.abc import Generator, Iterator, Sequence
from dataclasses import dataclass, field
from multiprocessing.context import BaseContext
from multiprocessing.process import BaseProcess
from multiprocessing.sharedctypes import Synchronized
from pathlib import Path
from typing import Final, NamedTuple, TypeAlias, cast

from tqdm.auto import tqdm

from normal_form.cnf import Clause

MAX_TABLE_BYTES: Final[int] = 1 << 28
"""The most memory (256 MiB) that the tables of renamings may take. See `fits`."""

_SPLIT_SIZE: Final[int] = 3
"""The number of Clauses at which the search is cut into independent subtrees."""

_BUFFERED: Final[int] = 1 << 16
"""The most Clause numbers that are held in memory before they are written to files."""


class Node(NamedTuple):
    """A Cnf that is first among its renamings, with what is needed to extend it.

    Attributes:
       chosen: the numbers of its Clauses, in increasing order.
       own: for each Clause, the assignments that only it makes false. Empty unless the
          search is for minimally unsatisfiable Cnfs.
       covered: the assignments that some Clause makes false.
       variables: the Variables that it uses, as bits.
       images: for each Clause number ``d``, the renamings that send some Clause of this
          Cnf to Clause ``d``.
       candidates: the numbers of the Clauses that may still be added, all of them larger
          than those in ``chosen``.
    """

    chosen: tuple[int, ...]
    own: list[int]
    covered: int
    variables: int
    images: list[int]
    candidates: Sequence[int]


@dataclass(frozen=True, kw_only=True)
class Tables:
    """Everything about a search that doesn't change while it runs.

    Attributes:
       falsified: for each Clause, the assignments that make it false.
       used: for each Clause, its Variables as bits.
       images: ``images[c][d]`` is the set of renamings that send Clause ``c`` to
          Clause ``d``.
       full: the set of all assignments.
       all_variables: all the Variables as bits.
       renamings: the set of all renamings.
       max_clauses: the most Clauses in a Cnf.
       minimally_unsat: whether to search for the minimally unsatisfiable Cnfs only.
    """

    falsified: list[int]
    used: list[int]
    images: list[list[int]] = field(repr=False)
    full: int
    all_variables: int
    renamings: int
    max_clauses: int
    minimally_unsat: bool


def fits(n_vars: int, n_clauses: int) -> bool:
    """Say whether the tables of a search are small enough to build.

    There is one set of renamings, of :math:`2^n n!` bits, for each pair of Clauses.

    Args:
       n_vars: the number of Variables.
       n_clauses: the number of Clauses that a Cnf can have.

    Return:
       ``True`` if the tables take at most `MAX_TABLE_BYTES`.
    """
    return n_clauses**2 * (math.factorial(n_vars) << n_vars) // 8 <= MAX_TABLE_BYTES


def build_tables(
    n_vars: int,
    clauses: list[Clause],
    falsified: list[int],
    max_clauses: int | None,
    *,
    minimally_unsat: bool,
) -> Tables:
    """Prepare a search.

    Args:
       n_vars: the number of Variables that a found Cnf must have.
       clauses: the Clauses to build Cnfs from, without Bools. Renaming or flipping the
          Variables of one must give another one.
       falsified: for each Clause, the assignments that make it false.
       max_clauses: the most Clauses in a Cnf, or ``None`` for no limit.
       minimally_unsat: whether to search for the minimally unsatisfiable Cnfs only.

    Return:
       The tables.
    """
    literal_images: dict[int, dict[int, int]] = _literal_images(n_vars)
    # A Clause holds Lits, but these ones hold no Bools.
    lit_sets: list[list[int]] = [[cast(int, literal) for literal in item] for item in clauses]
    by_size: dict[int, list[int]] = {}
    for number, clause_instance in enumerate(lit_sets):
        by_size.setdefault(len(clause_instance), []).append(number)

    images: list[list[int]] = [[0] * len(clauses) for _ in clauses]
    for same_size in by_size.values():
        for target in same_size:
            # For each Lit, the renamings that send it into the target Clause.
            into: dict[int, int] = {
                literal: ft.reduce(operator.or_, map(row.__getitem__, lit_sets[target]))
                for literal, row in literal_images.items()
            }
            for source in same_size:
                images[source][target] = ft.reduce(
                    operator.and_, map(into.__getitem__, lit_sets[source])
                )

    return Tables(
        falsified=falsified,
        used=[sum(1 << (abs(literal) - 1) for literal in item) for item in lit_sets],
        images=images,
        full=(1 << (1 << n_vars)) - 1,
        all_variables=(1 << n_vars) - 1,
        renamings=(1 << (math.factorial(n_vars) << n_vars)) - 1,
        max_clauses=len(clauses) if max_clauses is None else max_clauses,
        minimally_unsat=minimally_unsat,
    )


def _literal_images(n_vars: int) -> dict[int, dict[int, int]]:
    """Find the renamings that send each Lit to each other Lit.

    Args:
       n_vars: the number of Variables.

    Return:
       A table whose entry ``[x][y]`` is the set of renamings that send Lit ``x`` to
       Lit ``y``.
    """
    variables: range = range(1, n_vars + 1)
    n_bytes: int = ((math.factorial(n_vars) << n_vars) + 7) // 8
    # Fill bytearrays, because setting one bit of a large int copies the whole int.
    bits: dict[tuple[int, int], bytearray] = {
        (var, sign * image): bytearray(n_bytes)
        for var in variables
        for image in variables
        for sign in (1, -1)
    }
    renamings: Iterator[tuple[int, ...]] = (
        tuple(map(operator.mul, order, signs))
        for order in it.permutations(variables)
        for signs in it.product((1, -1), repeat=n_vars)
    )
    for number, renaming in enumerate(renamings):
        for var, image in zip(variables, renaming, strict=True):
            bits[var, image][number >> 3] |= 1 << (number & 7)
    table: dict[int, dict[int, int]] = {
        sign * var: {} for var in variables for sign in (1, -1)
    }
    for (var, image), renaming_bits in bits.items():
        # Negating a Lit negates its image.
        table[var][image] = table[-var][-image] = int.from_bytes(renaming_bits, "little")
    return table


def root(tables: Tables) -> Node:
    """Return the empty Cnf, where a search starts."""
    n_clauses: int = len(tables.falsified)
    return Node((), [], 0, 0, [0] * n_clauses, range(n_clauses))


def _is_first(chosen: tuple[int, ...], images: list[int], renamings: int) -> bool:
    """Say whether a Cnf is first among all its renamings.

    Args:
       chosen: the numbers of its Clauses, in increasing order.
       images: for each Clause number, the renamings whose image of the Cnf has it.
       renamings: the set of all renamings.

    Return:
       ``True`` if no renaming gives sorted Clause numbers that come before ``chosen``.
    """
    # The renamings whose image agrees with ``chosen`` on every number up to ``number``.
    tied: int = renamings
    previous: int = 0
    for member in chosen:
        for number in range(previous, member):
            if tied & images[number]:
                return False  # An image has a Clause that ``chosen`` lacks, so comes first.
        tied &= images[member]
        previous = member + 1
    return True


def symmetry_count(tables: Tables, chosen: Sequence[int]) -> int:
    """Count the renamings that leave a Cnf unchanged.

    Args:
       tables: the search.
       chosen: the numbers of the Clauses of the Cnf.

    Return:
       The number of renamings that send every Clause of the Cnf to one of its Clauses.
    """
    kept: int = tables.renamings
    for source in chosen:
        row: list[int] = tables.images[source]
        kept &= ft.reduce(operator.or_, map(row.__getitem__, chosen))
    return kept.bit_count()


# A child is the Clause numbers of a Cnf, whether to list it, and its Node if it may
# have children of its own.
Child: TypeAlias = tuple[tuple[int, ...], bool, Node | None]


def _children(tables: Tables, node: Node) -> Iterator[Child]:
    """Add each candidate Clause to a Cnf, and keep the results that are first.

    Args:
       tables: the search.
       node: the Cnf to extend.

    Return:
       An iterator over the children, in the order of the added Clause.
    """
    for position, new in enumerate(node.candidates):
        chosen: tuple[int, ...] = (*node.chosen, new)
        images: list[int] = list(map(operator.or_, node.images, tables.images[new]))
        if not _is_first(chosen, images, tables.renamings):
            continue
        variables: int = node.variables | tables.used[new]
        later: Sequence[int] = node.candidates[position + 1 :]
        yield (
            chosen,
            variables == tables.all_variables,
            Node(chosen, [], 0, variables, images, later)
            if later and len(chosen) < tables.max_clauses
            else None,
        )


def _unsat_children(tables: Tables, node: Node) -> Iterator[Child]:
    """Add each Clause that can lead to a minimally unsatisfiable Cnf.

    A Cnf is unsatisfiable when each assignment falsifies some Clause, and minimally so
    when each Clause also has an assignment that only it falsifies. Adding Clauses never
    gives a Clause such an assignment back. So every candidate here leaves each Clause
    one, and a Cnf that falsifies everything is minimally unsatisfiable.

    Args:
       tables: the search.
       node: the Cnf to extend, which is satisfiable.

    Return:
       An iterator over the children, in the order of the added Clause.
    """
    falsified: list[int] = tables.falsified
    full: int = tables.full
    # ``rest[i]`` is what the candidates from number ``i`` on can falsify together.
    rest: list[int] = list(
        it.accumulate(
            map(falsified.__getitem__, reversed(node.candidates)), operator.or_, initial=0
        )
    )[::-1]
    for position, new in enumerate(node.candidates):
        if node.covered | rest[position] != full:
            return  # The assignments that are left can't all be falsified any more.
        mask: int = falsified[new]
        covered: int = node.covered | mask
        chosen: tuple[int, ...] = (*node.chosen, new)
        variables: int = node.variables | tables.used[new]
        if covered == full:
            if variables == tables.all_variables:
                images: list[int] = list(map(operator.or_, node.images, tables.images[new]))
                if _is_first(chosen, images, tables.renamings):
                    yield chosen, True, None
            continue
        if len(chosen) >= tables.max_clauses:
            continue
        own: list[int] = [assignments & ~mask for assignments in node.own]
        own.append(mask & ~node.covered)
        later: list[int] = []
        reachable: int = covered
        for other in node.candidates[position + 1 :]:
            other_mask: int = falsified[other]
            if other_mask & ~covered:
                for assignments in own:
                    if not assignments & ~other_mask:
                        break
                else:
                    later.append(other)
                    reachable |= other_mask
        if reachable != full:
            continue
        images = list(map(operator.or_, node.images, tables.images[new]))
        if _is_first(chosen, images, tables.renamings):
            yield chosen, False, Node(chosen, own, covered, variables, images, later)


class Spool:
    """Write Clause numbers to files in a folder, one file for each size of Cnf."""

    def __init__(self, folder: Path, name: str) -> None:
        """Start with nothing written.

        Args:
           folder: where the files go.
           name: what tells these files apart from those of other spools.
        """
        self.folder: Path = folder
        self.name: str = name
        self.buffers: dict[int, array[int]] = {}
        self.buffered: int = 0

    def add(self, chosen: tuple[int, ...]) -> None:
        """Add a Cnf, given by the numbers of its Clauses."""
        self.buffers.setdefault(len(chosen), array("H")).extend(chosen)
        self.buffered += len(chosen)
        if self.buffered >= _BUFFERED:
            self.flush()

    def flush(self) -> None:
        """Append what is in memory to the files."""
        for size, numbers in self.buffers.items():
            with (self.folder / f"{size}-{self.name}").open("ab") as file:
                numbers.tofile(file)
        self.buffers.clear()
        self.buffered = 0


def walk(tables: Tables, node: Node, spool: Spool, frontier: list[Node] | None) -> None:
    """Search the subtree below a Node, depth first.

    Args:
       tables: the search.
       node: where to start.
       spool: where to write the Cnfs that are found.
       frontier: if given, don't search below Cnfs of `_SPLIT_SIZE` Clauses, but add
          their Nodes to this list.
    """
    children: Iterator[Child] = (
        _unsat_children(tables, node) if tables.minimally_unsat else _children(tables, node)
    )
    for chosen, listed, child in children:
        if listed:
            spool.add(chosen)
        if child is None:
            continue
        if frontier is not None and len(chosen) == _SPLIT_SIZE:
            frontier.append(child)
        else:
            walk(tables, child, spool, frontier)


def walk_tasks(
    tables: Tables, tasks: list[Node], next_task: "Synchronized[int]", folder: Path
) -> None:
    """Search one subtree after another, until none is left.

    This is what each worker process runs.

    Args:
       tables: the search.
       tasks: the roots of the subtrees.
       next_task: the number of the first subtree that no worker has taken, shared by
          all the workers.
       folder: where to write the Cnfs that are found.
    """
    while True:
        with next_task.get_lock():
            number: int = next_task.value
            next_task.value = number + 1
        if number >= len(tasks):
            return
        spool: Spool = Spool(folder, f"{number:08d}")
        walk(tables, tasks[number], spool, None)
        spool.flush()


def _walk_in_parallel(
    tables: Tables, tasks: list[Node], folder: Path, processes: int
) -> Generator[int]:
    """Search the subtrees in several processes.

    Args:
       tables: the search.
       tasks: the roots of the subtrees.
       folder: where to write the Cnfs that are found.
       processes: the number of worker processes.

    Return:
       An iterator that gives the number of subtrees taken so far, a few times a second
       while the workers run.

    Raises:
       RuntimeError: if a worker process fails.
    """
    context: BaseContext = multiprocessing.get_context()
    next_task: Synchronized[int] = context.Value("i", 0)
    # The tables go to each worker once, as an argument, not once for each subtree.
    workers: list[BaseProcess] = [
        context.Process(
            target=walk_tasks, args=(tables, tasks, next_task, folder), daemon=True
        )
        for _ in range(processes)
    ]
    try:
        for worker in workers:
            worker.start()
        for worker in workers:
            while worker.is_alive():
                worker.join(0.1)
                yield min(next_task.value, len(tasks))
            _check_exit(worker.exitcode)
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join()


def _check_exit(exitcode: int | None) -> None:
    """Raise if a worker process didn't finish its work.

    Args:
       exitcode: the exit code of the process.

    Raises:
       RuntimeError: if the exit code is not zero.
    """
    if exitcode != 0:
        raise RuntimeError(f"A worker process failed with exit code {exitcode}.")


def search(tables: Tables, *, processes: int, progress: bool) -> Iterator[array]:
    """Run a search, and list what it finds, Cnfs with fewer Clauses first.

    The order is the same on every run, for any number of processes.

    Args:
       tables: the search.
       processes: the number of processes to search with. 1 searches in this process.
       progress: whether to show a progress bar.

    Return:
       An iterator over the found Cnfs, each given by the numbers of its Clauses.
    """
    with tempfile.TemporaryDirectory(prefix="normal-form-") as name:
        folder: Path = Path(name)
        tasks: list[Node] = []
        # This spool's name sorts before the workers', but they share no size.
        spool: Spool = Spool(folder, "")
        walk(tables, root(tables), spool, tasks)
        spool.flush()
        with tqdm(
            total=len(tasks),
            desc="Searching Cnfs",
            unit=" subtrees",
            delay=1,
            leave=False,
            disable=not progress,
        ) as bar:
            if processes == 1:
                for task in tasks:
                    walk(tables, task, spool, None)
                    bar.update()
                spool.flush()
            else:
                for taken in _walk_in_parallel(tables, tasks, folder, processes):
                    bar.update(taken - bar.n)
        yield from _read(folder)


def _read(folder: Path) -> Iterator[array]:
    """Read back the Cnfs in a folder of spooled files, the smallest ones first.

    Args:
       folder: where the files are.

    Return:
       An iterator over the Clause numbers of each Cnf.
    """
    paths: list[tuple[int, str, Path]] = sorted(
        (int(size), name, path)
        for path in folder.iterdir()
        for size, _, name in [path.name.partition("-")]
    )
    for size, _, path in paths:
        with path.open("rb") as file:
            for record in iter(ft.partial(file.read, 2 * size), b""):
                yield array("H", record)
