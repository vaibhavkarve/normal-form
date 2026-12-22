r"""Canonical forms, symmetries and enumeration of small Cnfs, up to isomorphism.

Two Cnfs are *isomorphic* when one can be turned into the other by renaming Variables and
flipping their polarities (replacing a Variable by its negation everywhere). The order of
Clauses and Lits doesn't matter either, because a `Cnf` is a set of sets.

* `canonical_form` picks one Cnf from each isomorphism class, and `canonical_key` turns it
  into bytes. `isomorphic` compares two Cnfs.
* `automorphisms` lists the symmetries of a Cnf: the renamings and flips that leave it
  unchanged. `automorphism_count` counts them without listing them.
* `enumerate_cnfs` lists the Cnfs on a number of Variables, one per isomorphism class.

Everything here is about how a Cnf is written, not what it means. Two equivalent Cnfs, such
as :math:`(1)` and :math:`(1 \vee 2) \wedge (1 \vee \neg 2)`, need not be isomorphic. The
Bools ``TRUE`` and ``FALSE`` are only ever matched with themselves, and nothing is
simplified first.

The work is done on a coloured graph, with one vertex per Clause and one per Lit. Edges
join each Variable to its negation, and each Clause to its Lits. The symmetries of this graph
are exactly those of the Cnf. The graph is canonicalised by
[canonaut](https://pypi.org/project/canonaut/), a Rust port of
[nauty](https://pallini.di.uniroma1.it/). canonaut is an optional dependency: install it
with ``pip install "normal-form[isomorphism]"``.
"""

import functools as ft
import itertools as it
import operator
from collections import Counter
from collections.abc import Callable, Hashable, Iterable, Iterator, Mapping
from typing import NamedTuple, TypeAlias, cast

try:
    import canonaut
except ImportError as error:
    raise ImportError(
        'normal_form.isomorphism needs canonaut: pip install "normal-form[isomorphism]"'
    ) from error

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
)
from normal_form.oracle import _check_variable_count, _variable_tables
from normal_form.sat import cnf_variables

Renaming: TypeAlias = Mapping[Variable, int]
"""A renaming of Variables that can also flip them.

It maps each Variable to a nonzero integer. ``{1: 2, 2: -1}`` replaces 1 by 2, and 2 by the
negation of 1.
"""


# Canonical Forms
# ===============
def _canonize(cnf_instance: Cnf) -> canonaut.CanonResult:
    """Canonicalise the coloured graph of a Cnf.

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


def _canonical_renaming(cnf_instance: Cnf) -> dict[Variable, int]:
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
        Variable(abs(literal)): number if literal > 0 else -number
        for number, literal in enumerate(sorted(positive_lits, key=positions.__getitem__), 1)
    }


def apply_renaming(cnf_instance: Cnf, renaming: Renaming) -> Cnf:
    """Rename and flip the Variables of a Cnf.

    Unlike `oracle.rename_variables`, this can also flip the polarity of Variables.

    Args:
       cnf_instance: the Cnf to rename in.
       renaming: the integer that replaces each Variable that changes. Variables it leaves
          out stay as they are.

    Return:
       ``cnf_instance`` with each Lit ``v`` replaced by ``renaming[v]``, and ``-v`` by
       ``-renaming[v]``.

    Raises:
       ValueError: if a new Lit is zero, or two Variables of the Cnf would become the same
          Variable.
    """
    variables: frozenset[Variable] = cnf_variables(cnf_instance)
    new_lits: dict[Lit, Lit] = {
        sign * var: sign * renaming.get(var, var) for var in variables for sign in (1, -1)
    }
    if len(set(new_lits.values())) < 2 * len(variables):
        raise ValueError("The renaming has a zero, or merges two Variables of the Cnf.")
    return cnf(
        [new_lits.get(literal, literal) for literal in clause] for clause in cnf_instance
    )


def canonical_form(cnf_instance: Cnf) -> Cnf:
    """Return the canonical form of a Cnf.

    The canonical form is isomorphic to the Cnf, and two Cnfs have the same canonical form
    exactly when they are isomorphic. Its Variables are numbered from 1 up, with no gaps.
    This function is idempotent.

    The canonical form is the same on every run, but a different version of canonaut may
    choose a different Cnf from the same class. If you store canonical forms, store the
    version of canonaut too.

    Args:
       cnf_instance: the Cnf.

    Return:
       The Cnf that represents the isomorphism class of ``cnf_instance``.
    """
    return apply_renaming(cnf_instance, _canonical_renaming(cnf_instance))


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
def automorphisms(cnf_instance: Cnf) -> Iterator[dict[Variable, int]]:
    """List the symmetries of a Cnf, lazily.

    A symmetry is a `Renaming` that leaves the Cnf unchanged when `apply_renaming` applies
    it. There can be as many as :math:`2^n n!` for :math:`n` Variables, so check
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
    max_clauses: int | None = None,
    minimally_unsat: bool = False,
) -> Iterator[Cnf]:
    """List the Cnfs on exactly ``n_vars`` Variables, one per isomorphism class.

    Only Cnfs without the Bools ``TRUE`` and ``FALSE``, and without Clauses that hold both a
    Variable and its negation, are listed. Cnfs with fewer Clauses come first.

    The number of classes grows very fast with ``n_vars``. The filters are applied during
    the search, so they also make it faster. The search keeps every class with the current
    number of Clauses in memory.

    Args:
       n_vars: the number of Variables. Each Cnf uses all of them.
       k: if given, list only the Cnfs whose Clauses all have ``k`` Lits.
       max_clauses: if given, list only the Cnfs with at most this many Clauses.
       minimally_unsat: if ``True``, list only the minimally unsatisfiable Cnfs. These are
          unsatisfiable, but removing any Clause makes them satisfiable.

    Return:
       An iterator over the canonical forms of the Cnfs, in an order that is the same on
       every run.

    Raises:
       ValueError: if ``n_vars``, ``k`` or ``max_clauses`` is less than 1.
       TooManyVariablesError: if ``n_vars`` is more than `oracle.MAX_VARIABLES`.
    """
    if any(limit is not None and limit < 1 for limit in (n_vars, k, max_clauses)):
        raise ValueError("n_vars, k and max_clauses must be at least 1.")
    _check_variable_count(n_vars)
    return _grow(n_vars, _candidates(n_vars, k), max_clauses, minimally_unsat)


def _candidates(n_vars: int, k: int | None) -> list[_Candidate]:
    """List the Clauses that a Cnf on the Variables 1 to ``n_vars`` can have.

    Args:
       n_vars: the number of Variables.
       k: the number of Lits in each Clause, or ``None`` for any number.

    Return:
       The Clauses that don't hold a Variable and its negation. Bit :math:`x` of
       ``falsified`` is set when assignment number :math:`x` makes the Clause false.
    """
    full: int
    tables: list[int]
    full, tables = _variable_tables(n_vars)
    sizes: Iterable[int] = range(1, n_vars + 1) if k is None else [k]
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
    minimally_unsat: bool,
) -> Iterator[Cnf]:
    """Grow Cnfs one Clause at a time, keeping one per isomorphism class at each step.

    Args:
       n_vars: the number of Variables that a listed Cnf must have.
       candidates: the Clauses to build Cnfs from.
       max_clauses: the most Clauses in a Cnf, or ``None`` for no limit.
       minimally_unsat: whether to list only the minimally unsatisfiable Cnfs.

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
    for _ in it.count() if max_clauses is None else range(max_clauses):
        level = sorted(
            {canonical_form(child) for parent in level for child in extend(parent)},
            key=int_repr,
        )
        if not level:
            return
        for cnf_instance in level:
            if len(cnf_variables(cnf_instance)) == n_vars and (
                not minimally_unsat
                or ft.reduce(operator.or_, map(falsified.__getitem__, cnf_instance)) == full
            ):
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
