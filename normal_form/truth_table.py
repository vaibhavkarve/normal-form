"""Convert small Cnfs to truth tables, and truth tables to Cnfs.

* `truth_table` gives the value of a Cnf under every truth-assignment.
* `truth_table_from_rule` and `truth_table_from_values` make a table without a Cnf: from a
  Python function such as "exactly two of these are true", or from a list of values.
* `cnf_from_truth_table` builds a Cnf that has a given truth table.

All of them use a `TruthTable`. It has a value for every assignment of its Variables, so no
row can be missing or repeated. Its rows are in the order of `sat.generate_assignments`.
"""

import itertools as it
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Final, final

from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Assignment,
    Bool,
    Clause,
    Cnf,
    Variable,
    cnf,
    variable,
)
from normal_form.minimization import MAX_VARIABLES as MAX_MINIMIZED_VARIABLES
from normal_form.minimization import _check_limits, _smallest_cnf
from normal_form.oracle import _check_variable_count, _truth_table, _truth_value
from normal_form.sat import cnf_variables

MAX_PRINTED_ROWS: Final[int] = 64
"""The most rows that printing a `TruthTable` shows. `TruthTable.rows` gives all of them."""


@final
@dataclass(frozen=True, slots=True)
class TruthTable:
    r"""A truth value for every assignment of some Variables.

    Print it to see it as a table. Two tables are equal when they have the same Variables and
    the same values. `truth_table_from_values` is an easier way to make one from a list.

    Attributes:
       variables: the Variables, in increasing order.
       values: the value of each row, :math:`2^n` of them for :math:`n` Variables. The first
          row makes every Variable true, and the last Variable changes fastest, as in
          ``it.product([TRUE, FALSE], ...)``.

    Raises:
       ValueError: if the Variables are not positive and in increasing order, or the number of
          values is wrong.
       TypeError: if a value is not a Bool.
       TooManyVariablesError: if there are more than `oracle.MAX_VARIABLES` Variables.
    """

    variables: tuple[Variable, ...]
    values: tuple[Bool, ...]

    def __post_init__(self) -> None:
        """Refuse an incomplete or malformed table."""
        _check_variable_count(len(self.variables))
        if self.variables != _sorted_variables(self.variables):
            raise ValueError("A truth table's Variables must be distinct and increasing.")
        size: int = 1 << len(self.variables)
        if len(self.values) != size:
            raise ValueError(
                f"A truth table of {len(self.variables)} Variables needs {size} values, "
                f"not {len(self.values)}."
            )
        if not all(isinstance(value, Bool) for value in self.values):
            raise TypeError("A truth table's values must be Bools.")

    def rows(self) -> Iterator[tuple[Assignment, Bool]]:
        """List the rows of the table.

        Return:
           An iterator over the assignments, each with its value.
        """
        for row, value in zip(_rows(len(self.variables)), self.values, strict=True):
            yield dict(zip(self.variables, row, strict=True)), value

    def __str__(self) -> str:
        """Show the table with a column for each Variable, up to `MAX_PRINTED_ROWS` rows."""
        header: list[str] = [*map(str, self.variables), "value"]
        lines: list[list[str]] = [header]
        for assignment, value in it.islice(self.rows(), MAX_PRINTED_ROWS):
            lines.append([cell.name.lower() for cell in (*assignment.values(), value)])
        widths: list[int] = [max(map(len, column)) for column in zip(*lines, strict=True)]
        text: list[str] = ["  ".join(map(str.ljust, line, widths)).rstrip() for line in lines]
        hidden: int = len(self.values) - MAX_PRINTED_ROWS
        if hidden > 0:
            text.append(f"... and {hidden} more rows")
        return "\n".join(text)


def _rows(count: int) -> Iterator[tuple[Bool, ...]]:
    """List the assignments of some Variables, in the order of a table's rows.

    Args:
       count: the number of Variables.

    Return:
       An iterator over the assignments, each as one Bool per Variable.
    """
    return it.product((Bool.TRUE, Bool.FALSE), repeat=count)


def _sorted_variables(variables: Iterable[int]) -> tuple[Variable, ...]:
    """Check Variables, sort them, and drop repeats.

    Args:
       variables: positive integers.

    Return:
       The distinct Variables, in increasing order.

    Raises:
       ValueError: if one of them is not positive.
    """
    return tuple(sorted(set(map(variable, variables))))


# Making Truth Tables
# ===================
def truth_table(cnf_instance: Cnf, variables: Iterable[int] | None = None) -> TruthTable:
    """Return the truth table of a Cnf.

    Args:
       cnf_instance: the Cnf. It may contain ``TRUE`` and ``FALSE``. It is not reduced first.
       variables: the Variables of the table, in any order. They must include those of the
          Cnf. Pass them to compare Cnfs that don't have the same Variables. ``None`` means
          the Variables that appear in the Cnf.

    Return:
       The value of ``cnf_instance`` under every assignment of the Variables.

    Raises:
       ValueError: if ``variables`` leaves out a Variable of the Cnf, or has one that is not
          positive.
       TooManyVariablesError: if there are more than `oracle.MAX_VARIABLES` Variables.
    """
    needed: frozenset[Variable] = cnf_variables(cnf_instance)
    columns: tuple[Variable, ...]
    columns = _sorted_variables(needed if variables is None else variables)
    if missing := needed.difference(columns):
        raise ValueError(f"The table leaves out Variables of the Cnf: {sorted(missing)}.")
    count: int = len(columns)
    _check_variable_count(count)
    # Number the assignments so that the last Variable is the lowest bit. Then the bits, from
    # highest to lowest, are the rows of the table from first to last.
    index: dict[Variable, int] = {var: i for i, var in enumerate(reversed(columns))}
    bits: str = f"{_truth_table(cnf_instance, index, count):0{1 << count}b}"
    return TruthTable(columns, tuple(Bool.TRUE if bit == "1" else Bool.FALSE for bit in bits))


def truth_table_from_rule(
    rule: Callable[[Mapping[int, bool]], bool | Bool], variables: Iterable[int]
) -> TruthTable:
    """Return the truth table of a rule written in Python.

    For example, ``lambda values: sum(values.values()) == 2`` is the rule "exactly two of the
    Variables are true".

    Args:
       rule: a function that takes a dict from each Variable to ``True`` or ``False``, and
          returns the value of that row. The values are Python bools, not Bools, so that
          ``and``, ``or``, ``not`` and ``sum`` work on them.
       variables: the Variables of the table, in any order.

    Return:
       The table with the value of ``rule`` in each row.

    Raises:
       ValueError: if one of the Variables is not positive.
       TypeError: if ``rule`` returns something other than a bool or a Bool.
       TooManyVariablesError: if there are more than `oracle.MAX_VARIABLES` Variables.
    """
    columns: tuple[Variable, ...] = _sorted_variables(variables)
    _check_variable_count(len(columns))
    assignments: Iterator[dict[int, bool]] = (
        {var: cell is Bool.TRUE for var, cell in zip(columns, row, strict=True)}
        for row in _rows(len(columns))
    )
    return truth_table_from_values(map(rule, assignments), columns)


def truth_table_from_values(
    values: Iterable[bool | Bool], variables: Iterable[int]
) -> TruthTable:
    """Return the truth table with the given values.

    Args:
       values: the value of each row, from the row where every Variable is true to the row
          where every Variable is false. The last Variable changes fastest.
       variables: the Variables of the table, in increasing order.

    Return:
       The table.

    Raises:
       ValueError: if ``variables`` are not positive and in increasing order, or the number of
          values is wrong.
       TypeError: if a value is neither a bool nor a Bool.
       TooManyVariablesError: if there are more than `oracle.MAX_VARIABLES` Variables.
    """
    return TruthTable(
        tuple(map(variable, variables)),
        tuple(Bool.TRUE if _truth_value(value) else Bool.FALSE for value in values),
    )


# From Truth Tables to Cnfs
# =========================
def cnf_from_truth_table(table: TruthTable, *, smallest: bool = False) -> Cnf:
    """Build a Cnf that has a given truth table.

    Args:
       table: the truth table.
       smallest: ``False`` for one Clause for each row that is false, which holds a Lit for
          every Variable. That can take over a gigabyte of memory for 20 Variables. ``True``
          for as few Clauses as possible, and then as few Lits in total as possible. This
          leaves out the Variables that don't matter, and can be slow (see
          `minimization.minimal_cnf`).

    Return:
       A Cnf that is true exactly on the rows of ``table`` that are true. It is ``TRUE`` or
       ``FALSE`` if every row has that value.

    Raises:
       TooManyVariablesError: if ``smallest`` is ``True`` and the table has more than
          `minimization.MAX_VARIABLES` Variables, even if some of them don't matter.
    """
    if smallest:
        _check_limits(len(table.variables), MAX_MINIMIZED_VARIABLES, "clauses")
        # As in `truth_table`, the first row is the highest bit.
        zeros: int = int("".join("01"[v is Bool.FALSE] for v in table.values), base=2)
        return _smallest_cnf(zeros, list(reversed(table.variables)), "clauses")
    if Bool.FALSE not in table.values:
        return TRUE_CNF
    if Bool.TRUE not in table.values:
        return FALSE_CNF
    return Cnf(
        Clause(-var if cell is Bool.TRUE else var for var, cell in assignment.items())
        for assignment, value in table.rows()
        if value is Bool.FALSE
    )


if __name__ == "__main__":
    print(truth_table(cnf([[1, 2], [-1, -2]])))
