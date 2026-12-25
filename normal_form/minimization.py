r"""Smallest Cnfs that are equivalent to a given one.

* `minimal_cnf` finds a smallest Cnf equivalent to a given Cnf.
* `minimal_cnfs` lists a smallest Cnf for every Boolean function of a few Variables.

`prop.neg_cnf` with ``smallest=True`` uses this module to find a smallest negation of a Cnf.

A `Cost` says what *smallest* means: the fewest Clauses, or the fewest Lits in total.

Unlike `cnf_simplify.reduce_cnf`, which is fast but can stop early, these functions are exact.
They work in two steps:

1. Find the *prime implicates*. An implicate of a Cnf is a Clause that is true whenever the
   Cnf is true. It is prime if no Clause with fewer of its Lits is an implicate too. Every
   Clause of a smallest Cnf is a prime implicate, since replacing any other Clause by a
   shorter implicate inside it would make the Cnf smaller. ``TRUE`` and ``FALSE`` are handled
   separately.
2. Choose the cheapest prime implicates that together are false wherever the Cnf is false.
   This is a set-cover problem, and [PySAT](https://pysathq.github.io/)'s MaxSAT solver RC2
   solves it exactly.

The first step is the same as in the
[Quine–McCluskey algorithm](https://en.wikipedia.org/wiki/Quine%E2%80%93McCluskey_algorithm),
but for Cnfs. It uses truth tables, stored as integers as in `normal_form.oracle`.
"""

import functools as ft
import itertools as it
from collections import defaultdict
from collections.abc import Iterable, Iterator
from typing import Final, Literal, NamedTuple, TypeAlias, get_args

from pysat.examples.rc2 import RC2Stratified
from pysat.formula import WCNF
from tqdm.auto import tqdm

from normal_form import trace
from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Clause,
    Cnf,
    Variable,
    drop_subsumed_clauses,
    tauto_reduce,
    variable,
)
from normal_form.oracle import TooManyVariablesError, _truth_table, _variable_tables
from normal_form.sat import cnf_variables

MAX_VARIABLES: Final[int] = 14
"""The most Variables that `minimal_cnf` accepts."""

MAX_LISTED_VARIABLES: Final[int] = 4
"""The most Variables that `minimal_cnfs` accepts. It lists 65,536 functions of 4 Variables,
and there are over 4 billion functions of 5."""

MAX_LISTED_VARIABLES_UP_TO_RENAMING: Final[int] = 5
"""The most Variables that `minimal_cnfs` accepts with ``up_to_renaming=True``. There are
1,228,158 classes of functions of 5 Variables, and over 400 trillion of 6."""

Cost: TypeAlias = Literal["clauses", "literals"]
"""What to make as small as possible.

``"clauses"`` is the number of Clauses, and the total number of Lits if there is a tie.
``"literals"`` is the total number of Lits, and the number of Clauses if there is a tie.
"""


class _Implicate(NamedTuple):
    """A Clause that is true whenever a Cnf is true.

    Assignments are numbered as in `oracle._variable_tables`, so bit :math:`j` of an
    assignment is the value of the Variable in position :math:`j`.

    Attributes:
       absent: the Variables that the Clause leaves out, as a number whose bit :math:`j` is
          set when the Variable in position :math:`j` is absent.
       falsified: the assignment that makes the Clause false and every absent Variable false.
    """

    absent: int
    falsified: int


def _check_limits(count: int, limit: int, cost: Cost) -> None:
    """Refuse too many Variables, or an unknown cost.

    Args:
       count: the number of Variables.
       limit: the most Variables allowed.
       cost: the cost to check.

    Raises:
       ValueError: if ``cost`` is not a `Cost`.
       TooManyVariablesError: if ``count > limit``.
    """
    if cost not in get_args(Cost):
        raise ValueError(f"cost must be one of {get_args(Cost)}, not {cost!r}.")
    if count > limit:
        raise TooManyVariablesError(
            f"Finding smallest Cnfs here is limited to {limit} Variables, not {count}."
        )


# Prime Implicates
# ================
def _prime_implicates(zeros: int, count: int) -> list[_Implicate]:
    """Find the prime implicates of a Boolean function.

    For each set of absent Variables, one integer holds all the implicates that leave out
    exactly those Variables. Its bit :math:`x` is set when the function is false on every
    assignment that agrees with :math:`x` on the other Variables. Leaving out one more
    Variable takes the bitwise AND of that integer with itself, shifted so that the two values
    of the Variable line up.

    Args:
       zeros: the assignments that make the function false, as a truth table.
       count: the number of Variables.

    Return:
       The prime implicates, in a fixed order.
    """
    full: int
    tables: list[int]
    full, tables = _variable_tables(count)
    implicates: list[int] = [zeros]
    for absent in range(1, 1 << count):
        position: int = absent.bit_length() - 1
        shift: int = 1 << position
        smaller: int = implicates[absent ^ shift]
        both: int = smaller & (smaller >> shift) & (full ^ tables[position])
        implicates.append(both | both << shift)

    primes: list[_Implicate] = []
    for absent, table in enumerate(implicates):
        for position in range(count):
            # Keep one assignment for each implicate, and only implicates that stop being
            # one when any other Variable is left out.
            table &= ~(
                tables[position]
                if absent >> position & 1
                else implicates[absent | 1 << position]
            )
        while table:
            lowest: int = table & -table
            primes.append(_Implicate(absent, lowest.bit_length() - 1))
            table ^= lowest
    return primes


def _falsifying_assignments(implicate: _Implicate) -> Iterator[int]:
    """List the assignments that make an implicate false.

    Args:
       implicate: the implicate.

    Return:
       An iterator over the numbers of the assignments, one for each way to choose the values
       of the absent Variables.
    """
    chosen: int = implicate.absent
    while chosen:
        yield implicate.falsified | chosen
        chosen = (chosen - 1) & implicate.absent
    yield implicate.falsified


def _implicate_clause(implicate: _Implicate, variables: list[Variable]) -> Clause:
    """Write an implicate as a Clause.

    Args:
       implicate: the implicate.
       variables: the Variable in each position.

    Return:
       The Clause that is false exactly on the assignments of `_falsifying_assignments`.
    """
    return Clause(
        -var if implicate.falsified >> position & 1 else var
        for position, var in enumerate(variables)
        if not implicate.absent >> position & 1
    )


# Smallest Cnfs
# =============
def _cheapest_cover(choices: Iterable[Iterable[int]], weights: list[int]) -> list[int]:
    """Choose the cheapest set of numbers that has one in each of some sets.

    Args:
       choices: the sets. Each is a nonempty collection of numbers from 1 up.
       weights: the weight of each number, starting with that of 1.

    Return:
       The chosen numbers, whose total weight is as small as possible.
    """
    # A set that contains another one needs no check of its own.
    needed: list[Clause] = drop_subsumed_clauses(set(map(Clause, choices)))
    formula: WCNF = WCNF()
    formula.extend(sorted(map(sorted, needed)))
    formula.extend([[-number] for number in range(1, len(weights) + 1)], weights=weights)
    with RC2Stratified(formula) as solver:
        return [number for number in solver.compute() if number > 0]


def _smallest_cnf(zeros: int, variables: list[Variable], cost: Cost) -> Cnf:
    """Find a smallest Cnf for a Boolean function.

    Args:
       zeros: the assignments that make the function false, as a truth table.
       variables: the Variable in each position of the truth table.
       cost: what to make as small as possible.

    Return:
       A smallest Cnf that is false exactly on the assignments in ``zeros``.
    """
    count: int = len(variables)
    if not zeros:
        return TRUE_CNF
    if zeros == _variable_tables(count)[0]:
        return FALSE_CNF
    primes: list[_Implicate] = _prime_implicates(zeros, count)
    falsified_by: defaultdict[int, list[int]] = defaultdict(list)
    for number, implicate in enumerate(primes, start=1):
        for assignment in _falsifying_assignments(implicate):
            falsified_by[assignment].append(number)
    # One unit of the main cost outweighs any total of the cost that breaks ties, which is
    # at most the number of Lits in all the prime implicates.
    unit: int = count * len(primes) + 1
    sizes: list[int] = [count - implicate.absent.bit_count() for implicate in primes]
    weights: list[int] = [
        unit + size if cost == "clauses" else unit * size + 1 for size in sizes
    ]
    return Cnf(
        _implicate_clause(primes[number - 1], variables)
        for number in _cheapest_cover(falsified_by.values(), weights)
    )


def _table_of(target: Cnf, cost: Cost) -> tuple[int, list[Variable]]:
    """Reduce a Cnf, and return its truth table.

    Args:
       target: the Cnf.
       cost: the cost to check.

    Return:
       The assignments that make the Cnf true, as a truth table, and the Variable in each
       position of the table.

    Raises:
       ValueError: if ``cost`` is not a `Cost`.
       TooManyVariablesError: if more than `MAX_VARIABLES` Variables are left after
          `cnf.tauto_reduce`.
    """
    reduced: Cnf = tauto_reduce(target)
    variables: list[Variable] = sorted(cnf_variables(reduced))
    count: int = len(variables)
    _check_limits(count, MAX_VARIABLES, cost)
    index: dict[Variable, int] = {var: position for position, var in enumerate(variables)}
    return _truth_table(reduced, index, count), variables


def minimal_cnf(target: Cnf, *, cost: Cost = "clauses") -> Cnf:
    """Find a smallest Cnf that is equivalent to a given one.

    There can be several smallest Cnfs. This returns one of them, and the same one on every
    run, but a different version of PySAT or normal-form may choose another.

    The time depends mostly on the number of prime implicates, not on the size of ``target``.
    It is a few milliseconds for up to 7 Variables, and under a second for most Cnfs with a
    few Clauses of 3 Lits up to the limit. From 8 Variables on, a Cnf that is false on most
    assignments, but not in a regular pattern, can take many seconds, or much
    longer. Use `cnf_simplify.reduce_cnf` when a small Cnf is enough and it need not be the
    smallest.

    Args:
       target: the Cnf. It may contain ``TRUE`` and ``FALSE``.
       cost: ``"clauses"`` for as few Clauses as possible, and then as few Lits in total as
          possible. ``"literals"`` for the reverse.

    Return:
       A smallest equivalent Cnf. It uses only Variables of ``target``. It is ``TRUE`` or
       ``FALSE`` if ``target`` always has that value.

    Raises:
       ValueError: if ``cost`` is neither ``"clauses"`` nor ``"literals"``.
       TooManyVariablesError: if ``target`` still has more than `MAX_VARIABLES` Variables
          after `cnf.tauto_reduce`.
    """
    ones: int
    variables: list[Variable]
    ones, variables = _table_of(target, cost)
    zeros: int = _variable_tables(len(variables))[0] ^ ones
    return _smallest_cnf(zeros, variables, cost)


def _smallest_negation(target: Cnf, log: trace.Log) -> Cnf:
    """Find a smallest Cnf that is equivalent to the negation of a given one.

    The negation is false exactly where ``target`` is true, so it is enough to read the truth
    table of ``target`` the other way round. The negation is never multiplied out.

    Args:
       target: the Cnf to negate. It may contain ``TRUE`` and ``FALSE``.
       log: where to record the steps, or ``None``.

    Return:
       A Cnf equivalent to ``¬target`` with as few Clauses as possible, and then as few Lits
       in total as possible.

    Raises:
       TooManyVariablesError: if ``target`` still has more than `MAX_VARIABLES` Variables
          after `cnf.tauto_reduce`.
    """
    zeros: int
    variables: list[Variable]
    zeros, variables = _table_of(target, "clauses")
    smallest: Cnf = _smallest_cnf(zeros, variables, "clauses")
    if log is not None:
        lines: Iterator[trace.Line] = _negation_lines(target, zeros, variables, smallest)
        log.extend(trace.derivation(lines))
    return smallest


def _negation_lines(
    target: Cnf, zeros: int, variables: list[Variable], smallest: Cnf
) -> Iterator[trace.Line]:
    """Derive a smallest negation, one line at a time.

    Args:
       target: the Cnf to negate.
       zeros: the assignments that make the negation false, as a truth table.
       variables: the Variable in each position of the truth table.
       smallest: the smallest negation.

    Return:
       The negation as one Clause for each assignment in ``zeros``, as all its prime
       implicates, and as ``smallest``. If the negation is constant, only the last of these.
    """
    yield trace.Line((target,), negated=True)
    if smallest in (TRUE_CNF, FALSE_CNF):
        yield trace.Line((smallest,), rule=trace.Rule.TRUTH_TABLE)
        return
    count: int = len(variables)
    falsified: Iterator[int] = (x for x in range(1 << count) if zeros >> x & 1)
    full_clauses: list[_Implicate] = [_Implicate(0, assignment) for assignment in falsified]
    for implicates, rule in (
        (full_clauses, trace.Rule.TRUTH_TABLE),
        (_prime_implicates(zeros, count), trace.Rule.PRIME_IMPLICATES),
    ):
        clauses: Cnf = Cnf(_implicate_clause(implicate, variables) for implicate in implicates)
        yield trace.Line((clauses,), rule=rule)
    yield trace.Line((smallest,), rule=trace.Rule.FEWEST_CLAUSES)


def minimal_cnfs(
    n_vars: int,
    *,
    cost: Cost = "clauses",
    up_to_renaming: bool = False,
    progress: bool = True,
) -> Iterator[Cnf]:
    r"""List a smallest Cnf for every Boolean function of some Variables.

    There are :math:`2^{2^n}` Boolean functions of the Variables 1 to :math:`n`. They include
    those that don't depend on all the Variables, and the two constant ones. Each function
    gives one Cnf, and no two of the Cnfs are equivalent.

    With ``up_to_renaming=True``, only one function is listed from each class of functions
    that are the same up to renaming Variables and flipping their polarities. The size of a
    smallest Cnf is the same for the whole class. This needs the optional dependency of
    `normal_form.isomorphism`. Listing all the classes for 5 Variables takes a long time, but
    the iterator gives the first ones at once.

    Args:
       n_vars: the number of Variables.
       cost: what to make as small as possible, as in `minimal_cnf`.
       up_to_renaming: ``True`` to list only one function from each class.
       progress: ``True`` to show a progress bar, ``False`` to hide it. The bar appears only
          once the search has run for a second, and is removed when the iterator is used up
          or closed.

    Return:
       An iterator over the Cnfs, in an order that is the same on every run. It starts with
       ``TRUE`` and ends with ``FALSE``.

    Raises:
       ValueError: if ``n_vars`` is less than 1, or ``cost`` is neither ``"clauses"`` nor
          ``"literals"``.
       TooManyVariablesError: if ``n_vars`` is more than `MAX_LISTED_VARIABLES`, or more than
          `MAX_LISTED_VARIABLES_UP_TO_RENAMING` with ``up_to_renaming=True``.
       ImportError: if ``up_to_renaming`` is ``True`` and canonaut is not installed.
    """
    if n_vars < 1:
        raise ValueError("n_vars must be at least 1.")
    if up_to_renaming:
        _check_limits(n_vars, MAX_LISTED_VARIABLES_UP_TO_RENAMING, cost)
        # Imported here, because canonaut is an optional dependency.
        from normal_form.isomorphism import enumerate_cnfs

        # With all the Variables in each Clause, each Clause is false on one assignment. So
        # these Cnfs are the functions, except for the one that is always true.
        functions: Iterator[Cnf] = enumerate_cnfs(n_vars, k=n_vars, progress=progress)
        return it.chain([TRUE_CNF], map(ft.partial(minimal_cnf, cost=cost), functions))
    _check_limits(n_vars, MAX_LISTED_VARIABLES, cost)
    return _every_function(n_vars, cost, progress=progress)


def _every_function(n_vars: int, cost: Cost, *, progress: bool) -> Iterator[Cnf]:
    """Do the work of `minimal_cnfs` for all the functions.

    Args:
       n_vars: the number of Variables.
       cost: what to make as small as possible.
       progress: whether to show a progress bar.

    Return:
       An iterator over the smallest Cnfs, in the order of the functions' truth tables.
    """
    variables: list[Variable] = [variable(number) for number in range(1, n_vars + 1)]
    with tqdm(
        range(1 << (1 << n_vars)),
        unit=" functions",
        delay=1,
        leave=False,
        disable=not progress,
    ) as tables:
        for zeros in tables:
            yield _smallest_cnf(zeros, variables, cost)


if __name__ == "__main__":
    print(minimal_cnf(Cnf([Clause([1]), Clause([-1, 2])])))
