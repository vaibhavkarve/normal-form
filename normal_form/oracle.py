"""Exact checks of SAT results on small Cnfs, for testing SAT code.

A SAT solver, a Cnf encoding or a SAT-backed feature is only as trustworthy as the
checks run on it. This module gives checks with no solver inside them:

* `is_model` checks a solver's model against a Cnf.
* `is_satisfiable`, `equivalent` and `equisatisfiable` decide their answer by brute
  force, over all :math:`2^n` truth-assignments. They refuse Cnfs with more than
  `MAX_VARIABLES` Variables, by raising `TooManyVariablesError`.
* The metamorphic helpers `rename_variables`, `flip_polarities`, `shuffle_clauses` and
  `add_clause` change a Cnf in a way whose effect on the answer is known, so a solver's
  answers on the old and new Cnf can be checked against each other.

Brute force here builds the truth table of a Cnf as one Python integer, with bit
:math:`x` set when assignment number :math:`x` satisfies it. A Lit's table is a fixed
bit pattern, a Clause's table is the bitwise OR of its Lits' tables, and a Cnf's is
the bitwise AND of its Clauses' tables. So each check costs one big-integer operation
per Lit, however many assignments there are.

`normal_form.strategies` generates Cnfs with known answers to feed these checks.
"""

import functools as ft
import itertools as it
import operator
import random
from collections.abc import Iterable, Mapping
from typing import Final, TypeAlias

from normal_form.cnf import (
    TRUE_LIT,
    Bool,
    Clause,
    Cnf,
    Lit,
    Variable,
    clause,
    cnf,
    neg,
    variable,
)
from normal_form.sat import cnf_variables

MAX_VARIABLES: Final[int] = 20
"""The most Variables that the brute-force checks accept (about a million assignments)."""

Model: TypeAlias = Mapping[Variable, Bool] | Mapping[int, bool] | Iterable[int]
"""A truth-assignment, in any of the forms that solvers return.

Either a mapping from Variables to ``Bool.TRUE``/``Bool.FALSE`` (an `Assignment`), a
mapping from positive integers to Python bools, or an iterable of nonzero integers in
the DIMACS style of PySAT models, where ``v`` means Variable ``v`` is TRUE and ``-v``
means it is FALSE.
"""


class TooManyVariablesError(ValueError):
    """A brute-force check was asked about more than `MAX_VARIABLES` Variables."""


# Checking Models
# ===============
def model_values(model: Model) -> dict[Variable, bool]:
    """Convert a truth-assignment in any form to a dict of Python bools.

    Args:
       model: an Assignment, a mapping from positive integers to bools, or an iterable
          of nonzero integers (see `Model`).

    Return:
       A dict mapping each Variable that ``model`` assigns to its truth value.

    Raises:
       ValueError: if a key is not positive, an integer is zero, or ``model`` gives
          both ``v`` and ``-v``.
       TypeError: if a mapping's value is neither a Bool nor a bool.
    """
    if isinstance(model, Mapping):
        return {variable(key): _truth_value(value) for key, value in model.items()}
    values: dict[Variable, bool] = {}
    for value in model:
        if value == 0:
            raise ValueError("A model's integers must be nonzero.")
        key: Variable = variable(abs(value))
        if values.setdefault(key, value > 0) != (value > 0):
            raise ValueError(f"The model gives both {key} and {-key}.")
    return values


def _truth_value(value: Bool | bool) -> bool:  # noqa: FBT001 (the bool is the data)
    """Convert a Bool or a bool to a bool.

    Args:
       value: ``Bool.TRUE``, ``Bool.FALSE``, ``True`` or ``False``.

    Return:
       ``True`` for ``Bool.TRUE`` or ``True``, ``False`` otherwise.

    Raises:
       TypeError: if ``value`` is neither a Bool nor a bool.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, Bool):
        return value is Bool.TRUE
    raise TypeError(f"A model's values must be Bools or bools, not {value!r}.")


def is_model(cnf_instance: Cnf, model: Model) -> bool:
    """Check that a truth-assignment satisfies a Cnf.

    The assignment may be partial. It satisfies the Cnf if every way of filling in the
    Variables it leaves out does, which is when each Clause holds a Lit that it makes
    true, the TRUE Lit, or both ``v`` and ``-v`` for a Variable ``v`` that it leaves
    out. So the ``sat_assignment`` of an `sat.SatCnf`, which leaves out the Variables that
    tautological reduction removed, passes.

    Args:
       cnf_instance: the Cnf to check against.
       model: the truth-assignment, in any form of `Model`.

    Return:
       ``True`` if ``model`` satisfies ``cnf_instance``.

    Raises:
       ValueError: if ``model`` is malformed (see `model_values`).
       TypeError: if ``model`` is malformed (see `model_values`).
    """
    values: dict[Variable, bool] = model_values(model)
    return all(_clause_holds(clause_instance, values) for clause_instance in cnf_instance)


def _clause_holds(clause_instance: Clause, values: Mapping[Variable, bool]) -> bool:
    """Check that a partial truth-assignment satisfies a Clause, however it is completed.

    Args:
       clause_instance: the Clause to check.
       values: the truth value of each assigned Variable.

    Return:
       ``True`` if the Clause holds a Lit made true, the TRUE Lit, or a Lit and its
       negation over an unassigned Variable.
    """
    for literal in clause_instance:
        if literal is TRUE_LIT:
            return True
        if isinstance(literal, Bool):
            continue
        key: Variable = Variable(abs(literal))
        if key in values:
            if values[key] == (literal > 0):
                return True
        elif -literal in clause_instance:
            return True
    return False


# Brute Force
# ===========
def _check_variable_count(count: int) -> None:
    """Refuse to brute-force more than `MAX_VARIABLES` Variables.

    Args:
       count: the number of Variables to brute-force.

    Raises:
       TooManyVariablesError: if ``count > MAX_VARIABLES``.
    """
    if count > MAX_VARIABLES:
        raise TooManyVariablesError(
            f"Brute force over {count} Variables would check 2^{count} assignments; "
            f"the limit is {MAX_VARIABLES} Variables. Use a SAT solver instead."
        )


def _variable_tables(count: int) -> tuple[int, list[int]]:
    """Return the truth tables of ``count`` Variables over all their assignments.

    Assignment number :math:`x` makes Variable number :math:`j` true when bit
    :math:`j` of :math:`x` is set, so the table of Variable :math:`j` repeats a block
    of :math:`2^j` zeros followed by :math:`2^j` ones.

    Args:
       count: the number of Variables.

    Return:
       The table that is true on every assignment, and one table per Variable.
    """
    size: int = 1 << count
    tables: list[int] = []
    for position in range(count):
        width: int = 2 << position
        table: int = ((1 << (width // 2)) - 1) << (width // 2)
        while width < size:  # Repeat the block by doubling, as shifts are cheap.
            table |= table << width
            width *= 2
        tables.append(table)
    full: int = (1 << size) - 1
    return full, tables


def _truth_table(cnf_instance: Cnf, index: Mapping[Variable, int], count: int) -> int:
    """Return a Cnf's truth table over ``count`` Variables.

    Args:
       cnf_instance: the Cnf.
       index: the position of each of the Cnf's Variables, from 0 to ``count - 1``.
       count: the number of Variables in the table.

    Return:
       An integer whose bit :math:`x` is set when assignment number :math:`x` (see
       `_variable_tables`) satisfies the Cnf.
    """
    full: int
    tables: list[int]
    full, tables = _variable_tables(count)

    def lit_table(literal: Lit) -> int:
        if isinstance(literal, Bool):
            return full if literal is TRUE_LIT else 0
        table: int = tables[index[Variable(abs(literal))]]
        return table if literal > 0 else full ^ table

    result: int = full
    for clause_instance in cnf_instance:
        result &= ft.reduce(operator.or_, map(lit_table, clause_instance), 0)
        if not result:
            break
    return result


def _truth_tables(*cnf_instances: Cnf) -> list[int]:
    """Return the truth tables of Cnfs over the union of their Variables.

    Args:
       cnf_instances: the Cnfs.

    Return:
       One truth table per Cnf (see `_truth_table`), all over the same Variables.

    Raises:
       TooManyVariablesError: if the Cnfs have more than `MAX_VARIABLES` Variables.
    """
    variables: list[Variable] = sorted(frozenset().union(*map(cnf_variables, cnf_instances)))
    _check_variable_count(len(variables))
    index: dict[Variable, int] = {var: position for position, var in enumerate(variables)}
    return [
        _truth_table(cnf_instance, index, len(variables)) for cnf_instance in cnf_instances
    ]


def is_satisfiable(cnf_instance: Cnf) -> bool:
    """Decide by brute force whether a Cnf is satisfiable.

    Args:
       cnf_instance: a Cnf with at most `MAX_VARIABLES` Variables.

    Return:
       ``True`` if some truth-assignment satisfies ``cnf_instance``.

    Raises:
       TooManyVariablesError: if the Cnf has more than `MAX_VARIABLES` Variables.
    """
    return _truth_tables(cnf_instance)[0] != 0


def equivalent(cnf1: Cnf, cnf2: Cnf) -> bool:
    """Decide by brute force whether two Cnfs are logically equivalent.

    Two Cnfs are equivalent when every truth-assignment of the Variables of both gives
    them the same truth value.

    Args:
       cnf1: the first Cnf.
       cnf2: the second Cnf.

    Return:
       ``True`` if ``cnf1`` and ``cnf2`` are equivalent.

    Raises:
       TooManyVariablesError: if the two Cnfs together have more than `MAX_VARIABLES`
          Variables.
    """
    table1: int
    table2: int
    table1, table2 = _truth_tables(cnf1, cnf2)
    return table1 == table2


def equisatisfiable(cnf1: Cnf, cnf2: Cnf) -> bool:
    """Decide by brute force whether two Cnfs are both satisfiable or both unsatisfiable.

    Args:
       cnf1: the first Cnf.
       cnf2: the second Cnf.

    Return:
       ``True`` if ``cnf1`` and ``cnf2`` are both satisfiable or both unsatisfiable.

    Raises:
       TooManyVariablesError: if either Cnf has more than `MAX_VARIABLES` Variables.
    """
    return is_satisfiable(cnf1) == is_satisfiable(cnf2)


# Metamorphic Helpers
# ===================
def rename_variables(cnf_instance: Cnf, renaming: Mapping[int, int]) -> Cnf:
    """Rename the Variables of a Cnf, and flip the polarity of some of them.

    A negative new name also flips the Variable: ``{1: -2}`` replaces 1 by the negation of
    2, and the negation of 1 by 2.

    Expected effect: the new Cnf is satisfiable exactly when the old one is, and a
    model of the old Cnf becomes a model of the new one by renaming its Variables the
    same way, and flipping the truth values of those that were flipped.

    Args:
       cnf_instance: the Cnf to rename in.
       renaming: the new name of each Variable that changes, negated to flip it too.
          Variables it leaves out stay as they are.

    Return:
       ``cnf_instance`` with each Lit ``v`` replaced by ``renaming[v]``, and ``-v`` by
       ``-renaming[v]``.

    Raises:
       ValueError: if a new name is zero, or two Variables of the Cnf would get the same
          name, flipped or not.
    """
    variables: frozenset[Variable] = cnf_variables(cnf_instance)
    new_names: dict[int, int] = {var: renaming.get(var, var) for var in variables}
    if len({variable(abs(name)) for name in new_names.values()}) < len(variables):
        raise ValueError("The renaming gives two Variables of the Cnf the same name.")

    def rename(literal: Lit) -> Lit:
        if isinstance(literal, Bool):
            return literal
        return new_names[abs(literal)] if literal > 0 else -new_names[abs(literal)]

    return cnf(map(rename, clause_instance) for clause_instance in cnf_instance)


def flip_polarities(cnf_instance: Cnf, variables: Iterable[int]) -> Cnf:
    """Swap the Lits ``v`` and ``-v`` of some Variables in a Cnf.

    Expected effect: the new Cnf is satisfiable exactly when the old one is, and a
    model of the old Cnf becomes a model of the new one by flipping the truth values of
    the same Variables. Flipping the same Variables twice gives back the old Cnf.

    Args:
       cnf_instance: the Cnf to flip in.
       variables: the Variables whose Lits to swap.

    Return:
       ``cnf_instance`` with each Lit over one of ``variables`` negated.
    """
    flipped: frozenset[int] = frozenset(map(variable, variables))

    def flip(literal: Lit) -> Lit:
        if isinstance(literal, Bool) or abs(literal) not in flipped:
            return literal
        return neg(literal)

    return cnf(map(flip, clause_instance) for clause_instance in cnf_instance)


def shuffle_clauses(clauses: Iterable[Iterable[Lit]], rng: random.Random) -> list[list[Lit]]:
    """Put the Clauses of a Cnf, and the Lits of each Clause, in a random order.

    A `Cnf` has no order, so this returns lists, for solvers that take their input as a
    sequence of Clauses. Expected effect: none. The lists describe the same Cnf, so a
    solver must give the same answer on them.

    Args:
       clauses: the Clauses, as a Cnf or as any iterable of iterables of Lits.
       rng: the random number generator to shuffle with, such as one drawn from
          ``hypothesis.strategies.randoms()``. The same seed gives the same order.

    Return:
       The Clauses as lists of Lits, shuffled.
    """
    rows: list[list[Lit]] = sorted(sorted(clause_instance) for clause_instance in clauses)
    for row in rows:
        rng.shuffle(row)
    rng.shuffle(rows)
    return rows


def add_clause(cnf_instance: Cnf, new_clause: Iterable[Lit]) -> Cnf:
    """Add a Clause to a Cnf.

    Expected effect: every model of the new Cnf is a model of the old one. So an
    unsatisfiable Cnf stays unsatisfiable, and a model of the old Cnf stays a model of
    the new one if it satisfies the added Clause. A satisfiable Cnf may become
    unsatisfiable.

    Args:
       cnf_instance: the Cnf to add to.
       new_clause: the Lits of the Clause to add.

    Return:
       The Cnf with the Clauses of ``cnf_instance`` and ``new_clause``.
    """
    return cnf(it.chain(cnf_instance, [clause(new_clause)]))
