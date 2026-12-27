r"""Canonical forms, symmetries and enumeration of small Cnfs, up to isomorphism.

Two Cnfs are *isomorphic* when one can be turned into the other by renaming Variables and
flipping their polarities (replacing a Variable by its negation everywhere). The order of
Clauses and Lits doesn't matter either, because a `Cnf` is a set of sets.

* `canonical_form` picks one Cnf from each isomorphism class, and `canonical_key` turns it
  into bytes. `isomorphic` compares two Cnfs.
* `first_form` picks the Cnf of a class that comes first in sorted order, and counts the
  symmetries. `first_forms` does the same for many Cnfs.
* `automorphisms` lists the symmetries of a Cnf: the renamings and flips that leave it
  unchanged. `automorphism_count` counts them without listing them.
* `enumerate_cnfs` lists the Cnfs on a number of Variables, one per isomorphism class.
  `enumerate_first_forms` lists their first forms, with their numbers of symmetries.

Everything here is about how a Cnf is written, not what it means. Two equivalent Cnfs, such
as :math:`(1)` and :math:`(1 \vee 2) \wedge (1 \vee \neg 2)`, need not be isomorphic. The
Bools ``TRUE`` and ``FALSE`` are only ever matched with themselves, and nothing is
simplified first.

`first_form` tries the renamings and flips itself, in pure Python. For the other functions,
the work is done on a colored graph, with one vertex per Clause and one per Lit. Edges
join each Variable to its negation, and each Clause to its Lits. The symmetries of this graph
are exactly those of the Cnf. The graph is canonicalized by
[canonaut](https://pypi.org/project/canonaut/), a Rust port of
[nauty](https://pallini.di.uniroma1.it/). canonaut is an optional dependency: install it
with ``pip install "normal-form[isomorphism]"``.
"""

import functools as ft
import itertools as it
import math
import operator
from collections import Counter
from collections.abc import Callable, Hashable, Iterable, Iterator, Mapping
from typing import Final, NamedTuple, TypeAlias, cast

from tqdm.auto import tqdm

try:
    import canonaut
except ImportError as error:
    raise ImportError(
        'normal_form.isomorphism needs canonaut: pip install "normal-form[isomorphism]"'
    ) from error

from normal_form import _orderly
from normal_form.cnf import (
    TRUE_LIT,
    Bool,
    Clause,
    Cnf,
    Lit,
    Variable,
    cnf,
    int_repr,
    lits,
    sorted_values,
)
from normal_form.oracle import (
    TooManyVariablesError,
    _check_variable_count,
    _variable_tables,
    rename_variables,
)
from normal_form.sat import cnf_variables


# Canonical Forms
# ===============
def _canonize(cnf_instance: Cnf) -> canonaut.CanonResult:
    """Canonicalize the colored graph of a Cnf.

    Args:
       cnf_instance: the Cnf.

    Return:
       canonaut's result. The graph's vertices are the Cnf's Lits, the negations of its
       integer Lits, and its Clauses.
    """
    variables: frozenset[Variable] = cnf_variables(cnf_instance)
    colors: dict[Hashable, str] = {
        **{sign * var: "literal" for var in variables for sign in (1, -1)},
        **{
            literal: "true" if literal is TRUE_LIT else "false"
            for literal in lits(cnf_instance)
            if isinstance(literal, Bool)
        },
        **dict.fromkeys(cnf_instance, "clause"),
    }
    edges: list[tuple[Lit | Clause, Lit | Clause]] = [
        *((var, -var) for var in variables),
        *((literal, clause) for clause in cnf_instance for literal in clause),
    ]
    # Fix the backend, because canonaut's two backends give different canonical forms.
    return canonaut.canonize(edges, nodes=list(colors), colors=colors, backend="dense")


def _canonical_renaming(cnf_instance: Cnf) -> dict[int, int]:
    """Find a renaming that turns a Cnf into its canonical form.

    Variables are numbered in the order that their Lits have in the canonical graph. Of the
    two Lits of a Variable, the one in more Clauses becomes the positive one, and the first
    one in the canonical graph if there is a tie.

    Args:
       cnf_instance: the Cnf.

    Return:
       The renaming, onto the Variables from 1 up.
    """
    counts: Counter[Lit] = Counter(it.chain.from_iterable(cnf_instance))
    positions: dict[Hashable, int] = _canonize(cnf_instance).positions
    positive_lits: list[int] = [
        min(var, -var, key=lambda literal: (-counts[literal], positions[literal]))
        for var in cnf_variables(cnf_instance)
    ]
    return {
        abs(literal): number if literal > 0 else -number
        for number, literal in enumerate(sorted(positive_lits, key=positions.__getitem__), 1)
    }


def canonical_form(cnf_instance: Cnf) -> Cnf:
    """Return the canonical form of a Cnf.

    The canonical form is isomorphic to the Cnf, and two Cnfs have the same canonical form
    exactly when they are isomorphic. Its Variables are numbered from 1 up, with no gaps, and
    each Variable is in at least as many Clauses as its negation is. This function is
    idempotent.

    The canonical form is the same on every run, but a different version of canonaut or
    normal-form may choose a different Cnf from the same class. If you store canonical forms,
    store both versions too. There is no simpler description of the choice: for example, it
    need not be the first Cnf of its class in alphabetical order.

    Args:
       cnf_instance: the Cnf.

    Return:
       The Cnf that represents the isomorphism class of ``cnf_instance``.
    """
    return rename_variables(cnf_instance, _canonical_renaming(cnf_instance))


def canonical_key(cnf_instance: Cnf) -> bytes:
    """Return a key that two Cnfs share exactly when they are isomorphic.

    The key is the canonical form as ASCII text, with Clauses separated by commas and Lits
    by spaces, such as ``b"-2,-1,1 2"``. The note on versions in `canonical_form` applies to
    it too.

    Args:
       cnf_instance: the Cnf.

    Return:
       The key.
    """
    rows: tuple[tuple[Lit, ...], ...] = int_repr(canonical_form(cnf_instance))
    return ",".join(" ".join(map(_lit_text, row)) for row in rows).encode("ascii")


def _lit_text(literal: Lit) -> str:
    """Write a Lit as text: an integer, or ``T`` or ``F`` for a Bool."""
    return literal.value if isinstance(literal, Bool) else str(literal)


def isomorphic(cnf1: Cnf, cnf2: Cnf) -> bool:
    """Decide whether two Cnfs are the same up to renaming and flipping Variables.

    Args:
       cnf1: the first Cnf.
       cnf2: the second Cnf.

    Return:
       ``True`` if some renaming and flipping of Variables turns ``cnf1`` into ``cnf2``.
    """
    # Isomorphic Cnfs have Clauses of the same sizes, which is quick to check.
    if Counter(map(len, cnf1)) != Counter(map(len, cnf2)):
        return False
    return canonical_form(cnf1) == canonical_form(cnf2)


# Symmetries
# ==========
def automorphisms(cnf_instance: Cnf) -> Iterator[dict[int, int]]:
    """List the symmetries of a Cnf, lazily.

    A symmetry is a renaming that leaves the Cnf unchanged when `oracle.rename_variables`
    applies it. It maps each Variable to its new name, negated if the Variable is flipped
    too. There can be as many as :math:`2^n n!` symmetries for :math:`n` Variables, so check
    `automorphism_count` before you list them all.

    Args:
       cnf_instance: the Cnf.

    Return:
       An iterator over the symmetries, each one once, including the one that changes
       nothing. Each symmetry has every Variable of the Cnf as a key.
    """
    variables: list[Variable] = sorted(cnf_variables(cnf_instance))
    for symmetry in _canonize(cnf_instance).automorphism_group():
        yield {var: cast(int, symmetry[var]) for var in variables}


def automorphism_count(cnf_instance: Cnf) -> int:
    """Count the symmetries of a Cnf, without listing them.

    Args:
       cnf_instance: the Cnf.

    Return:
       The number of renamings that `automorphisms` gives.
    """
    return _canonize(cnf_instance).group_order


# First Forms
# ===========
MAX_FIRST_FORM_VARIABLES: Final[int] = 8
"""The most Variables that `first_form` accepts. Its cost grows with :math:`2^n n!`."""


# A Clause as its Lits in increasing order, and what no renaming changes about it: its
# Bools, its number of Lits and its number of Variables.
_Row: TypeAlias = tuple[Lit, ...]
_Shape: TypeAlias = tuple[frozenset[Bool], int, int]


class _Column(dict[_Row, int]):
    """For one target Clause, the renamings that send each source Clause to it.

    An entry is worked out the first time that it is asked for.
    """

    def __init__(self, into: Mapping[Lit, int]) -> None:
        """Start with no entries.

        Args:
           into: for each Lit, the renamings that send it to some Lit of the target.
        """
        super().__init__()
        self.into: Mapping[Lit, int] = into

    def __missing__(self, source: _Row) -> int:
        """Work out the renamings that send ``source`` to the target.

        A renaming keeps different Lits different, so for Clauses of the same shape it is
        enough that each Lit of the source goes to some Lit of the target.
        """
        # -1 has every bit set, so it is what the empty Clause gives.
        renamings: int = ft.reduce(operator.and_, map(self.into.__getitem__, source), -1)
        self[source] = renamings
        return renamings


class _Renamings(NamedTuple):
    """All the renamings and flips of :math:`n` Variables, as sets held in ints.

    Attributes:
       everything: the set of all renamings, with bit :math:`g` for renaming number
          :math:`g`.
       rows: a function that lists every Clause of a shape, in sorted order, each with
          the shape.
       column: a function that gives the `_Column` of a target Clause.
    """

    everything: int
    rows: Callable[[_Shape], list[tuple[_Row, _Shape]]]
    column: Callable[[_Row], _Column]


def first_form(cnf_instance: Cnf) -> tuple[Cnf, int]:
    """Find the Cnf that comes first among all renamings and flips of a Cnf.

    Rename the Variables to 1, 2, ..., :math:`n` and flip them in every possible way. Write
    each result as `cnf.int_repr` does: the Lits of each Clause in increasing order, and
    the Clauses in the order of those tuples. The first form is the result that comes
    first. So, unlike `canonical_form`, its choice has a simple definition that other
    programs can reproduce, and it doesn't depend on canonaut. But it takes much longer to
    find for many Variables.

    To find the first forms of many Cnfs, use `first_forms`, which is faster.

    Args:
       cnf_instance: the Cnf.

    Return:
       The first form, and the number of symmetries, as `automorphism_count` counts them.

    Raises:
       TooManyVariablesError: if the Cnf has more than `MAX_FIRST_FORM_VARIABLES`
          Variables.
    """
    return next(first_forms([cnf_instance]))


def first_forms(cnf_instances: Iterable[Cnf]) -> Iterator[tuple[Cnf, int]]:
    """Find the first form of each of many Cnfs, lazily. See `first_form`.

    What is worked out for one Cnf is kept for the later ones, as long as the iterator is
    in use. Nothing is kept for Cnfs on so many Variables that it could take more than
    256 MiB, which happens from 6 Variables on.

    Args:
       cnf_instances: the Cnfs.

    Return:
       An iterator over the first form of each Cnf, in the same order.

    Raises:
       TooManyVariablesError: if a Cnf has more than `MAX_FIRST_FORM_VARIABLES`
          Variables.
    """
    renamings: Callable[[int], _Renamings] = ft.cache(_renamings)
    for cnf_instance in cnf_instances:
        variables: list[Variable] = sorted(cnf_variables(cnf_instance))
        if len(variables) > MAX_FIRST_FORM_VARIABLES:
            raise TooManyVariablesError(
                f"first_form takes at most {MAX_FIRST_FORM_VARIABLES} Variables, "
                f"not {len(variables)}."
            )
        numbered: Cnf = rename_variables(
            cnf_instance, {var: number for number, var in enumerate(variables, 1)}
        )
        yield _first_form(numbered, renamings(len(variables)))


def _renamings(n_vars: int) -> _Renamings:
    """Prepare the renamings and flips of the Variables 1 to ``n_vars``.

    Args:
       n_vars: the number of Variables.

    Return:
       The renamings.
    """
    everything: int = (1 << (math.factorial(n_vars) << n_vars)) - 1
    images: dict[Lit, dict[Lit, int]] = {
        **{constant: {constant: everything} for constant in Bool},
        **{
            x: {y: sent for y, sent in row.items()}
            for x, row in _orderly._literal_images(n_vars).items()
        },
    }
    literals: tuple[Lit, ...] = (*Bool, *range(-n_vars, 0), *range(1, n_vars + 1))

    def rows(shape: _Shape) -> list[tuple[_Row, _Shape]]:
        size: int = shape[1]
        return [
            (row, shape) for row in it.combinations(literals, size) if _shape(row) == shape
        ]

    def column(target: _Row) -> _Column:
        return _Column(
            {
                x: ft.reduce(operator.or_, (row.get(y, 0) for y in target), 0)
                for x, row in images.items()
            }
        )

    # Keep the columns only where all of them together fit in memory.
    small: bool = _orderly.fits(n_vars, 3**n_vars)
    return _Renamings(everything, ft.cache(rows), ft.cache(column) if small else column)


def _shape(row: _Row) -> _Shape:
    """Describe what no renaming changes about a Clause.

    Args:
       row: the Lits of the Clause.

    Return:
       Its Bools, its number of Lits, and its number of Variables.
    """
    constants: frozenset[Bool] = frozenset(x for x in row if isinstance(x, Bool))
    return constants, len(row), len({abs(x) for x in row if not isinstance(x, Bool)})


def _first_form(cnf_instance: Cnf, renamings: _Renamings) -> tuple[Cnf, int]:
    """Find the first form of a Cnf on the Variables 1 to :math:`n`.

    Walk all Clauses in sorted order. Take a Clause if some renaming that is still left
    sends the Cnf to one that has it, and then keep only those renamings. The Clauses
    taken are the first form, and the renamings left at the end are those that give it.

    Args:
       cnf_instance: the Cnf.
       renamings: the renamings of its Variables.

    Return:
       The first form, and the number of symmetries.
    """
    by_shape: dict[_Shape, list[_Row]] = {}
    for row in int_repr(cnf_instance):
        by_shape.setdefault(_shape(row), []).append(row)
    # A Clause can only be the image of one of the same shape.
    targets: list[tuple[_Row, _Shape]] = sorted(
        it.chain.from_iterable(map(renamings.rows, by_shape))
    )
    left: int = renamings.everything
    taken: list[_Row] = []
    for target, shape in targets:
        if len(taken) == len(cnf_instance):
            break
        column: _Column = renamings.column(target)
        having: int = 0
        for source in by_shape[shape]:
            having |= column[source]
        if left & having:
            left &= having
            taken.append(target)
    return cnf(taken), left.bit_count()


# Enumeration
# ===========
class _Candidate(NamedTuple):
    """A Clause that an enumeration may add, and the assignments that make it false."""

    clause: Clause
    falsified: int


def enumerate_cnfs(
    n_vars: int,
    *,
    k: int | None = None,
    max_clause_size: int | None = None,
    max_clauses: int | None = None,
    minimally_unsat: bool = False,
    progress: bool = True,
    processes: int = 1,
) -> Iterator[Cnf]:
    """List the Cnfs on exactly ``n_vars`` Variables, one per isomorphism class.

    Only Cnfs without the Bools ``TRUE`` and ``FALSE``, and without Clauses that hold both a
    Variable and its negation, are listed. Cnfs with fewer Clauses come first.

    The number of classes grows very fast with ``n_vars``. The filters are applied during
    the search, so they also make it faster.

    The search is an orderly one: it grows a Cnf by adding Clauses in a fixed order, and
    keeps it only if it comes first among all its renamings and flips. So it needs no list
    of the Cnfs that it has seen, and its memory doesn't grow with their number. It writes
    what it finds to a temporary folder and gives the Cnfs out once it has finished, so
    that those with fewer Clauses come first.

    This search needs a table with :math:`2^n n!` bits for each pair of Clauses. If that is
    more than 256 MiB, which happens from about 7 Variables on, the search instead keeps
    every class with the current number of Clauses in memory. It then gives out the Cnfs of
    each size as soon as it has them, and ignores ``processes``.

    Args:
       n_vars: the number of Variables. Each Cnf uses all of them.
       k: if given, list only the Cnfs whose Clauses all have ``k`` Lits.
       max_clause_size: if given, list only the Cnfs whose Clauses have at most this many
          Lits. If ``k`` is larger than this, there are no such Cnfs.
       max_clauses: if given, list only the Cnfs with at most this many Clauses.
       minimally_unsat: if ``True``, list only the minimally unsatisfiable Cnfs. These are
          unsatisfiable, but removing any Clause makes them satisfiable.
       progress: ``True`` to show a progress bar, ``False`` to hide it. For each number of
          Clauses in turn, the bar counts the smaller Cnfs extended so far, and shows how
          many Cnfs were listed. The orderly search counts the parts of the search that are
          done instead. The bar appears only once the search has run for a second, and is
          removed when the search ends or the iterator is closed.
       processes: the number of processes to search with. The result is the same for any
          number. With more than 1, a script must call this function under
          ``if __name__ == "__main__":``, as `multiprocessing` requires.

    Return:
       An iterator over the canonical forms of the Cnfs, in an order that is the same on
       every run.

    Raises:
       ValueError: if ``n_vars``, ``k``, ``max_clause_size``, ``max_clauses`` or
          ``processes`` is less than 1.
       RuntimeError: if a worker process fails.
       TooManyVariablesError: if ``n_vars`` is more than `oracle.MAX_VARIABLES`.
    """
    _check_limits(n_vars, k, max_clause_size, max_clauses, processes)
    _check_variable_count(n_vars)
    candidates: list[_Candidate] = _candidates(n_vars, k, max_clause_size)
    if not _orderly.fits(n_vars, len(candidates)):
        return _grow(
            n_vars,
            candidates,
            max_clauses,
            minimally_unsat=minimally_unsat,
            progress=progress,
        )
    return _orderly_search(
        n_vars,
        candidates,
        max_clauses,
        minimally_unsat=minimally_unsat,
        progress=progress,
        processes=processes,
    )


def enumerate_first_forms(
    n_vars: int,
    *,
    k: int | None = None,
    max_clause_size: int | None = None,
    max_clauses: int | None = None,
    minimally_unsat: bool = False,
    progress: bool = True,
    processes: int = 1,
) -> Iterator[tuple[Cnf, int]]:
    """List the first form of each Cnf that `enumerate_cnfs` lists, in sorted order.

    The result is the same set as ``first_forms(enumerate_cnfs(...))``, but it takes much
    less time, because the search itself finds the first forms. Cnfs with fewer Clauses
    come first, and Cnfs with the same number of Clauses come in the order of
    `cnf.int_repr`.

    Where the search doesn't fit in memory (see `enumerate_cnfs`), this function
    rewrites each Cnf with `first_forms`, and holds all the Cnfs of one size in memory to
    sort them.

    Args:
       n_vars: the number of Variables. Each Cnf uses all of them.
       k: as for `enumerate_cnfs`.
       max_clause_size: as for `enumerate_cnfs`.
       max_clauses: as for `enumerate_cnfs`.
       minimally_unsat: as for `enumerate_cnfs`.
       progress: as for `enumerate_cnfs`.
       processes: as for `enumerate_cnfs`.

    Return:
       An iterator over each first form and its number of symmetries, as `first_form`
       gives them.

    Raises:
       ValueError: if ``n_vars``, ``k``, ``max_clause_size``, ``max_clauses`` or
          ``processes`` is less than 1.
       RuntimeError: if a worker process fails.
       TooManyVariablesError: if ``n_vars`` is more than `MAX_FIRST_FORM_VARIABLES`.
    """
    _check_limits(n_vars, k, max_clause_size, max_clauses, processes)
    if n_vars > MAX_FIRST_FORM_VARIABLES:
        raise TooManyVariablesError(
            f"enumerate_first_forms takes at most {MAX_FIRST_FORM_VARIABLES} Variables, "
            f"not {n_vars}."
        )
    # The search gives a Cnf as the numbers of its Clauses, and keeps the renaming whose
    # sorted numbers come first. So number the Clauses in sorted order.
    candidates: list[_Candidate] = sorted(
        _candidates(n_vars, k, max_clause_size),
        key=lambda item: sorted_values(item.clause),
    )
    if _orderly.fits(n_vars, len(candidates)):
        return _orderly_first_forms(
            n_vars,
            candidates,
            max_clauses,
            minimally_unsat=minimally_unsat,
            progress=progress,
            processes=processes,
        )
    grown: Iterator[Cnf] = _grow(
        n_vars,
        candidates,
        max_clauses,
        minimally_unsat=minimally_unsat,
        progress=progress,
    )
    return it.chain.from_iterable(
        sorted(same_size, key=lambda pair: int_repr(pair[0]))
        for _, same_size in it.groupby(first_forms(grown), key=lambda pair: len(pair[0]))
    )


def _check_limits(*limits: int | None) -> None:
    """Refuse a limit of an enumeration that is less than 1.

    Args:
       limits: ``n_vars``, ``k``, ``max_clause_size``, ``max_clauses`` and ``processes``.

    Raises:
       ValueError: if one of them is less than 1.
    """
    if any(limit is not None and limit < 1 for limit in limits):
        raise ValueError(
            "n_vars, k, max_clause_size, max_clauses and processes must be at least 1."
        )


def _orderly_first_forms(
    n_vars: int,
    candidates: list[_Candidate],
    max_clauses: int | None,
    *,
    minimally_unsat: bool,
    progress: bool,
    processes: int,
) -> Iterator[tuple[Cnf, int]]:
    """List first forms with the orderly search of `normal_form._orderly`.

    Args:
       n_vars: the number of Variables that a listed Cnf must have.
       candidates: the Clauses to build Cnfs from, in sorted order.
       max_clauses: the most Clauses in a Cnf, or ``None`` for no limit.
       minimally_unsat: whether to list only the minimally unsatisfiable Cnfs.
       progress: whether to show a progress bar.
       processes: the number of processes to search with.

    Return:
       An iterator over first forms and their numbers of symmetries, in sorted order
       within each size.
    """
    clauses: list[Clause] = [item.clause for item in candidates]
    tables: _orderly.Tables = _orderly.build_tables(
        n_vars,
        clauses,
        [item.falsified for item in candidates],
        max_clauses,
        minimally_unsat=minimally_unsat,
    )
    for numbers in _orderly.search(tables, processes=processes, progress=progress):
        yield (
            Cnf(map(clauses.__getitem__, numbers)),
            _orderly.symmetry_count(tables, numbers),
        )


def _orderly_search(
    n_vars: int,
    candidates: list[_Candidate],
    max_clauses: int | None,
    *,
    minimally_unsat: bool,
    progress: bool,
    processes: int,
) -> Iterator[Cnf]:
    """List Cnfs with the orderly search of `normal_form._orderly`.

    Args:
       n_vars: the number of Variables that a listed Cnf must have.
       candidates: the Clauses to build Cnfs from.
       max_clauses: the most Clauses in a Cnf, or ``None`` for no limit.
       minimally_unsat: whether to list only the minimally unsatisfiable Cnfs.
       progress: whether to show a progress bar.
       processes: the number of processes to search with.

    Return:
       An iterator over canonical forms, those with fewer Clauses first.
    """
    clauses: list[Clause] = [item.clause for item in candidates]
    tables: _orderly.Tables = _orderly.build_tables(
        n_vars,
        clauses,
        [item.falsified for item in candidates],
        max_clauses,
        minimally_unsat=minimally_unsat,
    )
    for numbers in _orderly.search(tables, processes=processes, progress=progress):
        yield canonical_form(Cnf(map(clauses.__getitem__, numbers)))


def _candidates(n_vars: int, k: int | None, max_clause_size: int | None) -> list[_Candidate]:
    """List the Clauses that a Cnf on the Variables 1 to ``n_vars`` can have.

    Args:
       n_vars: the number of Variables.
       k: the number of Lits in each Clause, or ``None`` for any number.
       max_clause_size: the most Lits in a Clause, or ``None`` for no limit.

    Return:
       The Clauses that don't hold a Variable and its negation. Bit :math:`x` of
       ``falsified`` is set when assignment number :math:`x` makes the Clause false.
    """
    full: int
    tables: list[int]
    full, tables = _variable_tables(n_vars)
    largest: int = n_vars if max_clause_size is None else min(n_vars, max_clause_size)
    sizes: Iterable[int] = [size for size in range(1, largest + 1) if k is None or size == k]
    return [
        _Candidate(
            Clause(sign * var for var, sign in zip(chosen, signs, strict=True)),
            ft.reduce(
                operator.and_,
                (
                    full ^ tables[var - 1] if sign > 0 else tables[var - 1]
                    for var, sign in zip(chosen, signs, strict=True)
                ),
            ),
        )
        for size in sizes
        for chosen in it.combinations(range(1, n_vars + 1), size)
        for signs in it.product((1, -1), repeat=size)
    ]


def _grow(
    n_vars: int,
    candidates: list[_Candidate],
    max_clauses: int | None,
    *,
    minimally_unsat: bool,
    progress: bool,
) -> Iterator[Cnf]:
    """Grow Cnfs one Clause at a time, keeping one per isomorphism class at each step.

    Args:
       n_vars: the number of Variables that a listed Cnf must have.
       candidates: the Clauses to build Cnfs from.
       max_clauses: the most Clauses in a Cnf, or ``None`` for no limit.
       minimally_unsat: whether to list only the minimally unsatisfiable Cnfs.
       progress: whether to show a progress bar.

    Return:
       An iterator over canonical forms, those with fewer Clauses first.
    """
    falsified: dict[Clause, int] = {item.clause: item.falsified for item in candidates}
    full: int = (1 << (1 << n_vars)) - 1
    extend: Callable[[Cnf], Iterator[Cnf]] = (
        ft.partial(_unsat_extensions, falsified=falsified, full=full)
        if minimally_unsat
        else ft.partial(_extensions, falsified=falsified)
    )
    level: list[Cnf] = [Cnf()]
    listed: int = 0
    with tqdm(unit=" Cnfs", delay=1, leave=False, disable=not progress) as bar:
        for size in it.count(1) if max_clauses is None else range(1, max_clauses + 1):
            bar.reset(total=len(level))
            bar.set_description(f"{size} Clauses")
            bar.set_postfix(listed=listed, refresh=False)
            children: set[Cnf] = set()
            for parent in level:
                children.update(map(canonical_form, extend(parent)))
                bar.update()
            level = sorted(children, key=int_repr)
            if not level:
                return
            for cnf_instance in level:
                if len(cnf_variables(cnf_instance)) == n_vars and (
                    not minimally_unsat
                    or ft.reduce(operator.or_, map(falsified.__getitem__, cnf_instance))
                    == full
                ):
                    listed += 1
                    yield cnf_instance


def _extensions(cnf_instance: Cnf, falsified: Mapping[Clause, int]) -> Iterator[Cnf]:
    """Add each Clause that a Cnf doesn't have yet.

    Args:
       cnf_instance: the Cnf, which may be empty.
       falsified: the Clauses to add, as keys.

    Return:
       An iterator over the Cnfs with one more Clause.
    """
    return (Cnf(cnf_instance | {new}) for new in falsified if new not in cnf_instance)


def _unsat_extensions(
    cnf_instance: Cnf, falsified: Mapping[Clause, int], full: int
) -> Iterator[Cnf]:
    """Add each Clause that can lead from a Cnf to a minimally unsatisfiable one.

    A Cnf is unsatisfiable when each assignment falsifies some Clause. It is minimally so
    when each Clause also has an assignment that falsifies only that Clause. Adding Clauses
    never gives a Clause such an assignment back, so a Cnf where some Clause has none is
    dropped at once.

    Every minimally unsatisfiable Cnf that contains ``cnf_instance`` must falsify each of
    its models. So it is enough to pick one model, and to try the Clauses that falsify it.
    This picks the model that leaves the fewest Clauses to try.

    Args:
       cnf_instance: the Cnf, which may be empty.
       falsified: for each Clause that can be added, the assignments that make it false.
       full: the set of all assignments.

    Return:
       An iterator over the Cnfs with one more Clause. It is empty if ``cnf_instance`` is
       unsatisfiable already.
    """
    masks: list[int] = [falsified[clause] for clause in cnf_instance]
    seen: int = 0
    repeated: int = 0
    for mask in masks:
        repeated |= seen & mask
        seen |= mask
    if seen == full:
        return
    own: list[int] = [mask & ~repeated for mask in masks]
    # Keep the Clauses that leave every Clause, old and new, an assignment of its own.
    allowed: list[_Candidate] = [
        _Candidate(new, new_mask)
        for new, new_mask in falsified.items()
        if new_mask & ~seen and all(mask & ~new_mask for mask in own)
    ]
    models: Iterator[int] = (
        1 << position for position in range(full.bit_length()) if not seen >> position & 1
    )
    choices: list[Clause] = min(
        ([new for new, new_mask in allowed if new_mask & model] for model in models),
        key=len,
    )
    for new in choices:
        yield Cnf(cnf_instance | {new})
