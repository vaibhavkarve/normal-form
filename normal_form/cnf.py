"""Constructors and functions for sentences in conjunctive normal form (Cnf)."""

# Imports
# =======
from __future__ import annotations

import functools as ft
from collections.abc import Callable, Generator, Iterable, Iterator, Mapping
from enum import Enum
from typing import (
    Final,
    NewType,
    TypeAlias,
    assert_never,
    final,
    overload,
)

import more_itertools as mit
from attrs import define
from loguru import logger

# Classes and Types
# =================
Variable = NewType("Variable", int)
Variable.__doc__ = """`Variable` is a subtype of `int`."""


@final
@ft.total_ordering
class Bool(Enum):
    """The two Boolean constants, ordered before every integer."""

    FALSE = "F"
    TRUE = "T"

    def __lt__(self, other: object) -> bool:
        """Order Bools before every int, and FALSE before TRUE."""
        if isinstance(other, int):
            return True
        if isinstance(other, Bool):
            return self.value < other.value
        return NotImplemented

    def __eq__(self, other: object) -> bool:
        """Compare by identity with other Bools; a Bool never equals an int."""
        if isinstance(other, int):
            return False
        if isinstance(other, Bool):
            return self is other
        return NotImplemented

    def __hash__(self) -> int:
        """Hash by the underlying value."""
        return hash(self.value)


@define(eq=True, order=True, frozen=True)
class Lit:
    """A literal: a nonzero integer (a Variable or its negation) or a Bool."""

    value: int | Bool

    def __repr__(self) -> str:
        """Show the Lit's value."""
        return f"Lit({self.value})"


class Clause(frozenset[Lit]):
    """`Clause` is a subclass of `frozenset[Lit]`."""

    def __repr__(self) -> str:
        """Show the Clause's Lit values in sorted order."""
        sorted_lit_values: Generator[str, None, None] = (
            str(lit.value) for lit in sorted(self)
        )
        return f"Clause({{{', '.join(sorted_lit_values)}}})"


class Cnf(frozenset[Clause]):
    """`Cnf` is a subclass of `frozenset[Clause]`."""

    def __str__(self) -> str:
        """Pretty print a Cnf, with its Clauses in the order of `sorted_values`."""
        sorted_clause_values: Iterator[str] = map(str, sorted(self, key=sorted_values))
        return f"Cnf({{{', '.join(sorted_clause_values)}}})"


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


def lit(int_or_bool: int | Bool | Lit) -> Lit:
    """Constructor-function for Lit type.

    This function is idempotent.

    Args:
       int_or_bool: a nonzero integer, a Bool, or a Lit.

    Return:
       ``int_or_bool`` wrapped as a Lit, or returned as is if it is already a Lit.

    Raises:
       ValueError: if ``int_or_bool`` is zero.
       TypeError: if ``int_or_bool`` is neither an int nor a Bool.
    """
    if not int_or_bool:
        raise ValueError("Lit must be a nonzero integer or Bool member.")
    if isinstance(int_or_bool, Lit):
        return int_or_bool
    if isinstance(int_or_bool, (int, Bool)):
        return Lit(int_or_bool)
    raise TypeError("Lit must be either Bool or int.")


def clause(lit_iterable: Iterable[int | Bool | Lit]) -> Clause:
    """Constructor-function for Clause type.

    By definition, a `Clause` is a nonempty frozenset of Lits. This function is idempotent.

    Args:
       lit_iterable: a nonempty iterable of ints, Bools, or Lits.

    Return:
       Check that each element in the iterable satisfies axioms for being a Lit and then cast
          to Clause.

    Raises:
       ValueError: if ``lit_iterable`` is an empty iterable.

    """
    head: list[int | Bool | Lit]
    head, lit_iterable = mit.spy(lit_iterable)
    if not head:
        raise ValueError(f"Encountered empty input {list(lit_iterable)}.")
    return Clause(frozenset(map(lit, lit_iterable)))


def cnf(clause_collection: Iterable[Iterable[int | Bool | Lit]]) -> Cnf:
    """Constructor-function for Cnf type.

    By definition, a `Cnf` is a nonempty frozenset of Clauses. This function is idempotent.

    Args:
       clause_collection: a nonempty iterable (list,
          tuple, set, frozenset) of nonempty collections of integers or Bools.

    Return:
       Check that each element in the iterable satisfies axioms for being a Clause and
          then cast to Cnf.

    Raises:
       ValueError: if ``clause_collection`` is an empty iterable.
    """
    head: list[Iterable[int | Bool | Lit]]
    head, clause_collection = mit.spy(clause_collection)
    if not head:
        raise ValueError(f"Encountered empty input {list(clause_collection)}.")
    return Cnf(frozenset(map(clause, clause_collection)))


# Helpful Constants
# =================
TRUE_CLAUSE: Final[Clause] = clause([Bool.TRUE])
FALSE_CLAUSE: Final[Clause] = clause([Bool.FALSE])
TRUE_CNF: Final[Cnf] = cnf([TRUE_CLAUSE])
FALSE_CNF: Final[Cnf] = cnf([FALSE_CLAUSE])  # not documented, for internal use only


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
    match literal.value:
        case Bool():
            return lit(Bool.FALSE if literal.value is Bool.TRUE else Bool.TRUE)
        case int():
            return lit(-literal.value)
        case _ as unreachable:  # pragma: nocover
            assert_never(unreachable)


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
    if isinstance(literal.value, Bool):
        raise ValueError(f"absolute_value is not defined for Bool-valued {literal}.")
    return lit(abs(literal.value))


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
def tautologically_reduce_clause(clause_instance: Clause) -> Clause:
    r"""Reduce a Clause using various tautologies.

    The order in which these reductions are performed is important. This function is
    idempotent.

    Tautologies affecting Clauses:
       (⊤ ∨ c = ⊤)  (⊥ = ⊥)  (⊥ ∨ c = c)  (c ∨ ¬c = ⊤),
       where `x` is a Clause, `⊤` represents ``TRUE``, `⊥` represents ``FALSE``, and `∨` is
          disjunction.

    Args:
       clause_instance: an abstract set (a set or a frozenset) of Lits.

    Return:
       The Clause formed by performing all the above-mentioned tautological reductions.
    """
    if lit(Bool.TRUE) in clause_instance:
        return TRUE_CLAUSE
    if set(clause_instance) == {lit(Bool.FALSE)}:
        return FALSE_CLAUSE
    if lit(Bool.FALSE) in clause_instance:
        clause_instance = clause(
            [literal for literal in clause_instance if literal != lit(Bool.FALSE)]
        )
    if not set(map(neg, clause_instance)).isdisjoint(clause_instance):
        return TRUE_CLAUSE
    return clause(clause_instance)


def tautologically_reduce_cnf(cnf_instance: Cnf) -> Cnf:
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

    Return:
       The Cnf formed by first reducing all the clauses tautologically and then performing all
       the above-mentioned tautological reductions on the Cnf itself.
    """
    clause_set_reduced: set[Clause]
    clause_set_reduced = set(map(tautologically_reduce_clause, cnf_instance))

    if FALSE_CLAUSE in clause_set_reduced:
        return FALSE_CNF
    if clause_set_reduced == set(TRUE_CNF):
        return TRUE_CNF
    clause_set_reduced.discard(TRUE_CLAUSE)

    # Special reduction: keep only the Clauses that have no proper subset in the Cnf.
    # Visiting Clauses from smallest to largest means every Clause that could subsume
    # the current one has already been seen. Distinct Clauses of equal size are never
    # subsets of each other, so `<=` against a kept Clause means a proper subset.
    return cnf(ft.reduce(_keep_unless_subsumed, sorted(clause_set_reduced, key=len), ()))


def _keep_unless_subsumed(
    kept: tuple[Clause, ...], clause_instance: Clause
) -> tuple[Clause, ...]:
    """Add a Clause to the kept Clauses unless one of them is a subset of it.

    This is the step function that `tautologically_reduce_cnf` folds over its Clauses.

    Args:
       kept: the Clauses kept so far.
       clause_instance: the next Clause to consider.

    Return:
       ``kept`` unchanged if some kept Clause is a subset of ``clause_instance``,
       otherwise ``kept`` with ``clause_instance`` appended.
    """
    if any(kept_clause <= clause_instance for kept_clause in kept):
        return kept
    return (*kept, clause_instance)


@overload
def tauto_reduce(clause_instance: Clause, /) -> Clause: ...  # pragma: nocover


@overload
def tauto_reduce(cnf_instance: Cnf, /) -> Cnf: ...  # pragma: nocover


def tauto_reduce(arg: Clause | Cnf, /) -> Clause | Cnf:
    """Tautologically reduce a Clause or a Cnf.

    Dispatches to `tautologically_reduce_clause` or `tautologically_reduce_cnf`.

    Args:
       arg: the Clause or Cnf to reduce.

    Return:
       The reduced Clause or Cnf, of the same type as ``arg``.
    """
    match arg:
        case Clause():
            return tautologically_reduce_clause(arg)
        case Cnf():
            return tautologically_reduce_cnf(arg)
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
    if literal.value == variable_instance:
        return lit(boolean)
    if literal.value == -variable_instance:
        return neg(lit(boolean))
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
    assign_variable: Callable[[Lit], Lit]
    assign_variable = ft.partial(
        assign_variable_in_lit, variable_instance=variable_instance, boolean=boolean
    )
    mapped_lits: set[Lit]
    mapped_lits = set(map(assign_variable, clause_instance))

    return tauto_reduce(clause(mapped_lits))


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
    assign_variable: Callable[[Clause], Clause]
    assign_variable = ft.partial(
        assign_variable_in_clause, variable_instance=variable_instance, boolean=boolean
    )

    mapped_clauses: set[Clause]
    mapped_clauses = set(map(assign_variable, cnf_instance))

    return tauto_reduce(cnf(mapped_clauses))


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
    """
    for variable_instance, boolean in assignment.items():
        cnf_instance = assign_variable_in_cnf(cnf_instance, variable_instance, boolean)
    return tauto_reduce(cnf_instance)


def sorted_values(clause_instance: Clause) -> tuple[int | Bool, ...]:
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
    return tuple(sorted(literal.value for literal in clause_instance))


def int_repr(cnf_instance: Cnf) -> tuple[tuple[int | Bool, ...], ...]:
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
