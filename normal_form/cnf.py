"""Constructors and functions for sentences in conjunctive normal form (Cnf)."""

# Imports
# =======
from __future__ import annotations

import functools as ft
import itertools as it
from collections.abc import Iterable, Iterator, Mapping
from enum import Enum
from typing import (
    Final,
    NewType,
    TypeAlias,
    assert_never,
    cast,
    final,
    overload,
)

from loguru import logger

from normal_form import trace

# Classes and Types
# =================
Variable = NewType("Variable", int)
Variable.__doc__ = """`Variable` is a subtype of `int`."""


@final
@ft.total_ordering
class Bool(Enum):
    """The two Boolean constants, ordered before every integer.

    ``TRUE`` is truthy and ``FALSE`` is falsy, so a Bool can be used directly in an ``if``.
    """

    FALSE = "F"
    TRUE = "T"

    def __bool__(self) -> bool:
        """Say whether this is ``TRUE``."""
        return self is Bool.TRUE

    def __lt__(self, other: object) -> bool:
        """Order Bools before every int, and FALSE before TRUE."""
        if isinstance(other, int):
            return True
        if isinstance(other, Bool):
            return self.value < other.value
        return NotImplemented


Lit: TypeAlias = int | Bool
"""A literal: a nonzero integer (a Variable or its negation) or a Bool.

Literals are plain values, not wrapped in a class, so building, hashing and comparing
them costs no more than for the ints and Bools themselves.
"""


class Clause(frozenset[Lit]):
    """`Clause` is a subclass of `frozenset[Lit]`."""

    def __repr__(self) -> str:
        """Show the Clause's Lit values in sorted order."""
        sorted_lit_values: Iterator[str] = map(str, sorted(self))
        return f"Clause({{{', '.join(sorted_lit_values)}}})"

    def _repr_latex_(self) -> str | None:
        """Show the Clause as math in a notebook. See `trace.notebook_latex`."""
        return trace.notebook_latex([self])


class Cnf(frozenset[Clause]):
    """`Cnf` is a subclass of `frozenset[Clause]`."""

    def __str__(self) -> str:
        """Pretty print a Cnf, with its Clauses in the order of `sorted_values`."""
        sorted_clause_values: Iterator[str] = map(str, sorted(self, key=sorted_values))
        return f"Cnf({{{', '.join(sorted_clause_values)}}})"

    def _repr_latex_(self) -> str | None:
        """Show the Cnf as math in a notebook. See `trace.notebook_latex`."""
        return trace.notebook_latex(self)


Assignment: TypeAlias = Mapping[Variable, Bool]  # defines a type alias


# Constructor Functions
# =====================
def variable(positive_int: int | Variable) -> Variable:
    """Constructor-function for Variable type.

    By definition, a `Variable` is just a positive integer.  This
    function is idempotent.

    Args:
       positive_int: a positive integer.

    Return:
       If input is indeed positive, then return ``positive_int``
       after casting to Variable.

    Raises:
       ValueError: if ``positive_int <= 0``.
    """
    if positive_int <= 0:
        raise ValueError("Variable must be a positive integer.")
    return Variable(positive_int)


def lit(int_or_bool: Lit) -> Lit:
    """Constructor-function for Lit type.

    A Lit is the nonzero int or the Bool itself, so this only checks its input. This
    function is idempotent.

    Args:
       int_or_bool: a nonzero integer or a Bool.

    Return:
       ``int_or_bool`` unchanged.

    Raises:
       ValueError: if ``int_or_bool`` is zero.
       TypeError: if ``int_or_bool`` is neither an int nor a Bool.
    """
    if not int_or_bool and not isinstance(int_or_bool, Bool):  # FALSE is falsy but valid.
        raise ValueError("Lit must be a nonzero integer or Bool member.")
    if isinstance(int_or_bool, (int, Bool)):
        return int_or_bool
    raise TypeError("Lit must be either Bool or int.")


def clause(lit_iterable: Iterable[Lit]) -> Clause:
    """Constructor-function for Clause type.

    By definition, a `Clause` is a nonempty frozenset of Lits. This function is idempotent.

    Args:
       lit_iterable: a nonempty iterable of ints or Bools.

    Return:
       Check that each element in the iterable satisfies axioms for being a Lit and then cast
          to Clause. A Clause is returned as is, since it was checked when it was made.

    Raises:
       ValueError: if ``lit_iterable`` is an empty iterable, or holds a zero.
       TypeError: if ``lit_iterable`` holds something other than an int or a Bool.

    """
    if isinstance(lit_iterable, Clause):
        return lit_iterable
    lit_set: frozenset[Lit] = frozenset(lit_iterable)
    if not lit_set:
        raise ValueError(f"Encountered empty input {list(lit_set)}.")
    for value in lit_set:
        if not (isinstance(value, (int, Bool)) and value != 0):
            lit(value)  # Raises the error that says what is wrong with ``value``.
    return Clause(lit_set)


def cnf(clause_collection: Iterable[Iterable[Lit]]) -> Cnf:
    """Constructor-function for Cnf type.

    By definition, a `Cnf` is a nonempty frozenset of Clauses. This function is idempotent.

    Args:
       clause_collection: a nonempty iterable (list,
          tuple, set, frozenset) of nonempty collections of integers or Bools.

    Return:
       Check that each element in the iterable satisfies axioms for being a Clause and
          then cast to Cnf. A Cnf is returned as is, since it was checked when it was made.

    Raises:
       ValueError: if ``clause_collection`` is an empty iterable.
    """
    if isinstance(clause_collection, Cnf):
        return clause_collection
    clause_set: frozenset[Clause] = frozenset(map(clause, clause_collection))
    if not clause_set:
        raise ValueError(f"Encountered empty input {list(clause_set)}.")
    return Cnf(clause_set)


# Helpful Constants
# =================
TRUE_CLAUSE: Final[Clause] = clause([Bool.TRUE])
FALSE_CLAUSE: Final[Clause] = clause([Bool.FALSE])
TRUE_CNF: Final[Cnf] = cnf([TRUE_CLAUSE])
FALSE_CNF: Final[Cnf] = cnf([FALSE_CLAUSE])  # not documented, for internal use only
TRUE_LIT: Final[Lit] = Bool.TRUE
FALSE_LIT: Final[Lit] = Bool.FALSE


# Basic Functions
# ===============
def neg(literal: Lit) -> Lit:
    """Negate a Lit.

    This function is an involution.

    Args:
       literal: a Lit formed from a nonzero integer or from a Bool.

    Return:
       Return the Lit cast from the negative of ``literal``. If ``literal`` is of type
          Bool, then return ``TRUE`` for ``FALSE``, ``FALSE`` for ``TRUE``.

    """
    if isinstance(literal, Bool):
        return Bool.FALSE if literal is Bool.TRUE else Bool.TRUE
    return -literal


def absolute_value(literal: Lit) -> Lit:
    """Unnegated form of a Lit.

    Only defined for Lits formed from nonzero integers. This function is idempotent.

    Args:
       literal: a Lit formed from a nonzero integer.

    Return:
       The Lit of the absolute value of ``literal``.

    Raises:
       ValueError: if ``literal`` is formed from a Bool (``TRUE`` or ``FALSE``).
    """
    if isinstance(literal, Bool):
        raise ValueError(f"absolute_value is not defined for Bool-valued {literal}.")
    return abs(literal)


def lits(cnf_instance: Cnf) -> frozenset[Lit]:
    """Return frozenset of all Lits that appear in a Cnf.

    Args:
       cnf_instance: the Cnf to collect Lits from.

    Return:
       A frozenset of all lits that appear in a Cnf.
    """
    return frozenset.union(*cnf_instance)


# Functions for Simplification
# ============================
def tautologically_reduce_clause(
    clause_instance: Clause, *, steps: trace.Steps = False
) -> Clause:
    r"""Reduce a Clause using various tautologies.

    The order in which these reductions are performed is important. This function is
    idempotent.

    Tautologies affecting Clauses:
       (⊤ ∨ c = ⊤)  (⊥ = ⊥)  (⊥ ∨ c = c)  (c ∨ ¬c = ⊤),
       where `x` is a Clause, `⊤` represents ``TRUE``, `⊥` represents ``FALSE``, and `∨` is
          disjunction.

    Args:
       clause_instance: an abstract set (a set or a frozenset) of Lits.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.

    Return:
       The Clause formed by performing all the above-mentioned tautological reductions.
    """
    log: trace.Log = trace.new_log(steps)
    reduced: Clause = _reduce_clause(clause_instance)
    if log is not None:
        log.extend(_clause_reduction_steps([clause_instance]))
    trace.print_steps(steps, log, Cnf([reduced]))
    return reduced


def _reduce_clause(clause_instance: Clause) -> Clause:
    """Do the work of `tautologically_reduce_clause`, without steps."""
    if TRUE_LIT in clause_instance:
        return TRUE_CLAUSE
    if FALSE_LIT in clause_instance:
        if len(clause_instance) == 1:
            return FALSE_CLAUSE
        clause_instance = clause(clause_instance - {FALSE_LIT})
    if _has_complementary_lits(clause_instance):
        return TRUE_CLAUSE
    return _as_clause(clause_instance)


def tautologically_reduce_cnf(cnf_instance: Cnf, *, steps: trace.Steps = False) -> Cnf:
    r"""Reduce a Cnf using various tautologies.

    The order in which these reductions are performed is important. This function is
    idempotent. It makes a single pass over the Clauses, with no recursion.

    Tautologies affecting Cnfs:
       (x ∧ ⊥ = ⊥)  (⊤ = ⊤)  (⊤ ∧ x = x),
       where `x` is a Cnf, `⊤` represents ``TRUE``, `⊥` represents ``FALSE``, and `∧` is
       conjunction.
    There is also a special reduction for Cnfs:
       (x ∧ y = x  IF  x < y),
       where `x` is a Cnf, `y` is another Cnf, and `x < y` means that every clause of `x`
       is also present as a clause in `y`.

    Args:
       cnf_instance: an abstract set (set or frozenset) of abstract sets
          of Lits.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.

    Return:
       The Cnf formed by first reducing all the clauses tautologically and then performing all
       the above-mentioned tautological reductions on the Cnf itself.
    """
    log: trace.Log = trace.new_log(steps)
    reduced: Cnf = reduce_and_log(cnf_instance, log)
    trace.print_steps(steps, log, reduced)
    return reduced


def reduce_and_log(cnf_instance: Cnf, log: trace.Log) -> Cnf:
    """Do the work of `tautologically_reduce_cnf`, and record the steps without printing.

    Args:
       cnf_instance: the Cnf to reduce.
       log: the log to add the steps to, or ``None`` to record nothing.

    Return:
       The reduced Cnf.
    """
    clause_set_reduced: set[Clause]
    if lits(cnf_instance).isdisjoint((TRUE_LIT, FALSE_LIT)):
        # The common case: no TRUE/FALSE Lits, so a Clause only reduces if it is `c ∨ ¬c`.
        clause_set_reduced = {
            TRUE_CLAUSE if _has_complementary_lits(clause_instance) else clause_instance
            for clause_instance in map(_as_clause, cnf_instance)
        }
    else:
        clause_set_reduced = set(map(_reduce_clause, cnf_instance))

    if log is not None:
        log.extend(_clause_reduction_steps(cnf_instance))
    if FALSE_CLAUSE in clause_set_reduced:
        if log is not None:
            others: set[Clause] = clause_set_reduced - {FALSE_CLAUSE, TRUE_CLAUSE}
            log.extend(trace.false_clause_steps(FALSE_CLAUSE, others))
        return FALSE_CNF
    if clause_set_reduced == set(TRUE_CNF):
        return TRUE_CNF
    clause_set_reduced.discard(TRUE_CLAUSE)

    kept: list[Clause] = drop_subsumed_clauses(clause_set_reduced)
    if log is not None:
        log.extend(trace.subsumption_steps(clause_set_reduced, kept))
    # Every kept Clause is already a valid, reduced Clause, so skip `cnf`'s checks.
    return Cnf(kept)


def _clause_reduction_steps(clauses: Iterable[Clause]) -> Iterator[trace.Equation]:
    """Explain the reduction of each Clause on its own.

    Args:
       clauses: the Clauses, before they are reduced.

    Return:
       One step for each Clause that `tautologically_reduce_clause` changes.
    """
    for before in sorted(map(_as_clause, clauses), key=trace.clause_order):
        after: Clause = _reduce_clause(before)
        if after != before:
            rule: trace.Rule = (
                trace.Rule.ALWAYS_TRUE
                if after == TRUE_CLAUSE
                else trace.Rule.DROP_FALSE_LITERAL
            )
            yield trace.Equation((before,), after, rule)


def drop_subsumed_clauses(clauses: Iterable[Clause]) -> list[Clause]:
    """Keep only the Clauses that have no proper subset among ``clauses``.

    Only a smaller Clause can be a proper subset, so visit the Clauses one size at a
    time, from smallest to largest, testing each against the Clauses kept from smaller
    sizes. Each kept Clause is filed under one of its Lits (its "watch"). A kept Clause
    that is a subset of the current Clause has its watch in the current Clause, so only
    the kept Clauses filed under the current Clause's Lits need checking.

    Args:
       clauses: distinct Clauses.

    Return:
       The Clauses of ``clauses`` that no other Clause of ``clauses`` subsumes.
    """
    kept_by_watch: dict[Lit, list[Clause]] = {}
    kept: list[Clause] = []
    for _, same_size in it.groupby(sorted(clauses, key=len), key=len):
        new: list[Clause] = [
            clause_instance
            for clause_instance in same_size
            if not (kept_by_watch and _is_subsumed(clause_instance, kept_by_watch))
        ]
        for clause_instance in new:
            kept_by_watch.setdefault(next(iter(clause_instance)), []).append(clause_instance)
        kept.extend(new)
    return kept


def _as_clause(lit_set: frozenset[Lit]) -> Clause:
    """Return a set of Lits as a Clause, without copying it if it already is one.

    Args:
       lit_set: a Clause, or another nonempty frozenset of Lits.

    Return:
       ``lit_set`` itself if it is a Clause, otherwise ``clause(lit_set)``.
    """
    return lit_set if isinstance(lit_set, Clause) else clause(lit_set)


def _has_complementary_lits(clause_instance: Clause) -> bool:
    """Say whether a Clause with only integer Lits holds a Lit and its negation.

    Args:
       clause_instance: a Clause with no TRUE or FALSE Lits.

    Return:
       ``True`` if the Clause is of the form `c ∨ ¬c ∨ ...`, so reduces to TRUE.
    """
    return any(-cast(int, literal) in clause_instance for literal in clause_instance)


def _is_subsumed(clause_instance: Clause, kept_by_watch: Mapping[Lit, list[Clause]]) -> bool:
    """Say whether a kept Clause is a subset of a Clause.

    This is the subsumption test of `tautologically_reduce_cnf`.

    Args:
       clause_instance: the Clause to test.
       kept_by_watch: the Clauses kept so far, each filed under one of its own Lits.

    Return:
       ``True`` if some kept Clause, filed under a Lit of ``clause_instance``, is a
       subset of ``clause_instance``.
    """
    return any(
        kept_clause <= clause_instance
        for literal in clause_instance
        for kept_clause in kept_by_watch.get(literal, ())
    )


@overload
def tauto_reduce(
    clause_instance: Clause, /, *, steps: trace.Steps = False
) -> Clause: ...  # pragma: nocover


@overload
def tauto_reduce(
    cnf_instance: Cnf, /, *, steps: trace.Steps = False
) -> Cnf: ...  # pragma: nocover


def tauto_reduce(arg: Clause | Cnf, /, *, steps: trace.Steps = False) -> Clause | Cnf:
    """Tautologically reduce a Clause or a Cnf.

    Dispatches to `tautologically_reduce_clause` or `tautologically_reduce_cnf`.

    Args:
       arg: the Clause or Cnf to reduce.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.

    Return:
       The reduced Clause or Cnf, of the same type as ``arg``.
    """
    match arg:
        case Clause():
            return tautologically_reduce_clause(arg, steps=steps)
        case Cnf():
            return tautologically_reduce_cnf(arg, steps=steps)
        case _ as unreachable:
            assert_never(unreachable)


# Functions for Assignment
# ========================
def assign_variable_in_lit(literal: Lit, variable_instance: Variable, boolean: Bool) -> Lit:
    """Assign Bool value to a Variable if present in Lit.

    Replace all instances of ``variable_instance`` and its negation with ``boolean`` and its
    negation respectively. Leave all else unchanged. This function is idempotent.

    Args:
       literal: the Lit to assign in.
       variable_instance: the Variable to replace.
       boolean: either ``TRUE`` or ``FALSE``.

    Return:
       Lit formed by assigning ``variable_instance`` to ``boolean`` in ``literal``.
    """
    if literal == variable_instance:
        return boolean
    if literal == -variable_instance:
        return neg(boolean)
    return literal


def assign_variable_in_clause(
    clause_instance: Clause, variable_instance: Variable, boolean: Bool
) -> Clause:
    """Assign Bool value to a Variable if present in Clause.

    Replace all instances of ``variable_instance`` and its negation in ``clause_instance`` with
    ``boolean`` and its negation respectively. Leave all else unchanged. Perform tautological
    reductions on the Clause before returning results. This function is idempotent.

    Args:
       clause_instance: an abstract set (set or frozenset) of Lits.
       variable_instance: the Variable to replace.
       boolean: either ``TRUE`` or ``FALSE``.

    Return:
       Tautologically-reduced Clause formed by assigning ``variable_instance`` to ``boolean``
          in ``clause_instance``.
    """
    return tautologically_reduce_clause(
        clause(
            assign_variable_in_lit(literal, variable_instance, boolean)
            for literal in clause_instance
        )
    )


def assign_variable_in_cnf(
    cnf_instance: Cnf, variable_instance: Variable, boolean: Bool
) -> Cnf:
    """Assign Bool value to a Variable if present in Cnf.

    Replace all instances of ``variable_instance`` and its negation in ``cnf_instance`` with
    ``boolean`` and its negation respectively. Leave all else unchanged. Perform tautological
    reductions on the Cnf before returning results. This function is idempotent.

    Args:
       cnf_instance: an abstract set (set or frozenset) of abstract sets
          of Lits.
       variable_instance: the Variable to replace.
       boolean: either ``TRUE`` or ``FALSE``.

    Return:
       Tautologically-reduced Cnf formed by assigning ``variable_instance`` to ``boolean`` in
          ``cnf_instance``.
    """
    return assign(cnf_instance, {variable_instance: boolean})


def assign(cnf_instance: Cnf, assignment: Assignment) -> Cnf:
    """Assign Bool values to Variables if present in Cnf.

    For each Variable (key) in ``assignment``, replace the Variable and its negation in
    ``cnf_instance`` using the Bool (value) in ``assignment``. The final output is always
    tautologically reduced. This function is idempotent.

    Args:
       cnf_instance: the Cnf to assign in.
       assignment: a dict with keys being Variables to be replaced and
          values being Bools that the Variables are to be assigned to.  The ``assignment``
          dict need not be complete and can be partial.

    Edge case:
       An empty assignment dict results in ``cnf_instance`` simply getting tautologically
          reduced.

    Return:
       Tautologically-reduced Cnf formed by replacing every key in the ``assignment`` dict (and
          those keys' negations) by corresponding Bool values.

    This makes a single pass over the Clauses: a Clause that holds a Lit made TRUE (or
    the TRUE Lit) is dropped, and the Lits made FALSE (and the FALSE Lit) are removed from
    every other Clause. A Clause left empty makes the whole Cnf FALSE. The remaining
    Clauses are then reduced once.
    """
    true_lits: set[Lit] = {TRUE_LIT}
    false_lits: set[Lit] = {FALSE_LIT}
    for variable_instance, boolean in assignment.items():
        if boolean is Bool.TRUE:
            true_lits.add(variable_instance)
            false_lits.add(-variable_instance)
        else:
            true_lits.add(-variable_instance)
            false_lits.add(variable_instance)

    remaining: list[Clause] = []
    for clause_instance in cnf_instance:
        if not true_lits.isdisjoint(clause_instance):
            continue
        left: frozenset[Lit] = clause_instance - false_lits
        if not left:
            return FALSE_CNF
        # Every Lit left is an int Lit of the original Clause, so skip `clause`'s checks.
        unchanged: bool = len(left) == len(clause_instance)
        remaining.append(clause_instance if unchanged else Clause(left))
    if not remaining:
        return TRUE_CNF
    return tautologically_reduce_cnf(Cnf(remaining))


def sorted_values(clause_instance: Clause) -> tuple[Lit, ...]:
    """Return the values of a Clause's Lits in sorted order (Bools first, then ints).

    Sets iterate in an order that can change from run to run, because the hashes of Lits
    and Bools depend on Python's hash seed. Comparing these tuples gives a total order
    on Clauses that does not, so use it as a sort key wherever the order of Clauses is
    visible. (Clauses' own ``<`` means "is a proper subset of", which is not a total
    order.)

    Args:
       clause_instance: the Clause to convert.

    Return:
       The values (ints or Bools) of the Clause's Lits, sorted.
    """
    return tuple(sorted(clause_instance))


def int_repr(cnf_instance: Cnf) -> tuple[tuple[Lit, ...], ...]:
    """Represent a Cnf as a tuple of tuples of Lit values, in a fixed order.

    Each Clause's values are sorted, and the Clauses are sorted by those tuples, so the
    result depends only on the Cnf, not on the order its sets iterate in.

    Args:
       cnf_instance: the Cnf to convert.

    Return:
       One tuple per Clause, holding the sorted values (ints or Bools) of its Lits.
    """
    return tuple(sorted(map(sorted_values, cnf_instance)))


if __name__ == "__main__":  # pragma: no cover
    logger.info("Literals can be constructed using the lit function")
    logger.info(f"{lit(3) = }")
    logger.info("Cnfs can be constructed using the cnf() function.")
    logger.info(f"{cnf([[1, -2], [3, 500]]) = }")
