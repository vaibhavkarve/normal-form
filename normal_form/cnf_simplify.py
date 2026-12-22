"""Functions for simplifying Cnfs, particularly (a∨b∨c) ∧ (a∨b∨¬c) to (a∨b).

This simplification is traditionally handled by the Quine–McCluskey
algorithm. But for our simple use-case, this might be over-engineered.

Instead we implement our own functions for making this simplification.

"""

import heapq
import itertools as it
from collections import defaultdict
from collections.abc import Iterable, Iterator
from typing import TypeAlias

from normal_form import cnf, trace


def group_clauses_by_variables(
    clauses: Iterable[cnf.Clause],
) -> defaultdict[frozenset[cnf.Lit], set[cnf.Clause]]:
    """Group clauses by the set of variables they contain.

    Only clauses over the same variables can be distance 1 apart, so each group can be
    reduced on its own. A clause that holds a literal and its negation is always true, so
    it is left out.

    Args:
       clauses: clauses without ``TRUE`` or ``FALSE`` literals.

    Return:
       A defaultdict from each set of absolute literals to the clauses over exactly those
          variables, without the clauses that are always true.

    Raises:
       ValueError: if a clause contains ``TRUE`` or ``FALSE``.
    """
    groups: dict[frozenset[cnf.Lit], set[cnf.Clause]] = defaultdict(set)
    for clause in clauses:
        variables: frozenset[cnf.Lit] = frozenset(map(cnf.absolute_value, clause))
        # Fewer variables than literals means that some literal's negation is there too.
        if len(variables) == len(clause):
            groups[variables].add(clause)
    return groups


def flip_lit(clause: cnf.Clause, literal: cnf.Lit) -> cnf.Clause:
    """Return the clause with ``literal`` replaced by its negation.

    Args:
       clause: a clause containing ``literal``.
       literal: the literal to negate.

    Return:
       The clause that is distance 1 from ``clause`` on the variable of ``literal``.
    """
    return cnf.Clause(clause - {literal} | {cnf.neg(literal)})


def distance_one_partner(
    clause: cnf.Clause, group: set[cnf.Clause]
) -> tuple[cnf.Lit, cnf.Clause] | None:
    """Find a clause in ``group`` that differs from ``clause`` in the sign of one variable.

    If there are several, pick the one that differs on the highest variable, so that the
    choice does not depend on the iteration order of ``clause`` or ``group``.

    Args:
       clause: the clause to find a partner for.
       group: clauses over the same variables as ``clause``.

    Return:
       A pair of the literal of ``clause`` whose sign differs and the partner clause, or
          ``None`` if ``group`` holds no such clause.
    """
    if len(group) <= len(clause):
        # A small group is cheaper to scan than building every one-sign flip of a long
        # clause. Clauses over the same variables are distance 1 apart iff their symmetric
        # difference has two literals.
        partners: list[tuple[cnf.Lit, cnf.Clause]] = [
            (next(iter(clause - other)), other) for other in group if len(clause ^ other) == 2
        ]
        return max(partners, key=lambda pair: cnf.absolute_value(pair[0]), default=None)
    candidates: Iterator[tuple[cnf.Lit, cnf.Clause]] = (
        (literal, flip_lit(clause, literal))
        for literal in sorted(clause, key=cnf.absolute_value, reverse=True)
    )
    return next(((lit, other) for lit, other in candidates if other in group), None)


_MergeOrder: TypeAlias = tuple[int, tuple[cnf.Lit, ...]]


def _merge_order(clause: cnf.Clause) -> _MergeOrder:
    """Sort key for the queue: longest clauses first, then by sorted Lit values.

    Sorting the values rather than the Lits themselves is several times faster.
    """
    return -len(clause), tuple(sorted(clause))


def _merge_step(clause: cnf.Clause, partner: cnf.Clause) -> trace.Equation:
    """Record that two clauses, distance 1 apart, merge into the literals they share."""
    first: cnf.Clause
    second: cnf.Clause
    first, second = sorted((clause, partner), key=trace.clause_order)
    shared: cnf.Clause = cnf.Clause(clause & partner) or cnf.FALSE_CLAUSE
    return trace.Equation((first, second), shared, trace.Rule.MERGE)


def reduce_distance_one_clauses(
    cnf_instance: cnf.Cnf, *, steps: trace.Steps = False
) -> cnf.Cnf:
    """Merge clauses that differ only in the sign of one variable.

    Repeatedly replace a pair of clauses like (a ∨ b ∨ c) and (a ∨ b ∨ ¬c) with (a ∨ b),
    until no such pair is left. If a pair (x) and (¬x) is found, return ``FALSE``.

    Clauses that hold a literal and its negation are always true, so they are dropped before
    merging. If no other clause is left, return ``TRUE``. The Cnf must not contain ``TRUE``
    or ``FALSE`` literals; apply `cnf.tauto_reduce` first if it might.

    Clauses are grouped by their variables (`group_clauses_by_variables`), since only
    clauses in the same group can merge. A priority queue holds the clauses that may still
    have a partner. Each merged clause goes into the group for its own, smaller set of
    variables and back onto the queue. Finding a partner looks up each one-sign flip of a
    clause in its group, so each step costs time proportional to the clause's length (or to
    the size of the group, when that is smaller), not to the number of clauses.

    Which merges happen can change the result, so the order is fixed, and the result
    depends only on the Cnf, not on how its sets happen to iterate:

    - Longer clauses are merged first, and clauses of equal length in order of their
      sorted Lit values. So every clause of one length is in place before any clause of
      that length looks for a partner.
    - A clause with partners on several variables merges on the highest variable.

    Together these eliminate variables from the highest down, so for example all 2ⁿ
    clauses over n variables collapse to ``FALSE``. Every result is logically equivalent
    to the input and has no pair of clauses left to merge, but it need not be the smallest
    such Cnf.

    Args:
       cnf_instance: the Cnf to reduce.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.

    Raises:
       ValueError: if the Cnf contains ``TRUE`` or ``FALSE`` literals.
    """
    log: trace.Log = trace.new_log(steps)
    reduced: cnf.Cnf = _merge_clauses(cnf_instance, log)
    trace.print_steps(steps, log, reduced)
    return reduced


def _merge_clauses(cnf_instance: cnf.Cnf, log: trace.Log) -> cnf.Cnf:
    """Do the work of `reduce_distance_one_clauses`, and record the steps.

    Args:
       cnf_instance: the Cnf to reduce.
       log: the log to add the steps to, or ``None`` to record nothing.

    Return:
       The reduced Cnf.
    """
    groups: defaultdict[frozenset[cnf.Lit], set[cnf.Clause]] = group_clauses_by_variables(
        cnf_instance
    )
    if log is not None:
        log.extend(
            trace.Equation((dropped,), cnf.TRUE_CLAUSE, trace.Rule.ALWAYS_TRUE)
            for dropped in sorted(
                cnf_instance.difference(*groups.values()), key=trace.clause_order
            )
        )
    if not groups:
        return cnf.TRUE_CNF
    # Each entry holds the clause's merge order, the clause, and its variables (the key of
    # its group). The merge order is unique to the clause, so ties never compare clauses.
    queue: list[tuple[_MergeOrder, cnf.Clause, frozenset[cnf.Lit]]] = [
        (_merge_order(clause), clause, variables)
        for variables, group in groups.items()
        for clause in group
    ]
    heapq.heapify(queue)
    clause: cnf.Clause
    variables: frozenset[cnf.Lit]
    literal: cnf.Lit
    partner: cnf.Clause
    while queue:
        _, clause, variables = heapq.heappop(queue)
        group: set[cnf.Clause] = groups[variables]
        if clause not in group or (found := distance_one_partner(clause, group)) is None:
            continue
        literal, partner = found
        group -= {clause, partner}
        if log is not None:
            log.append(_merge_step(clause, partner))
        if len(clause) == 1:
            # (x) ∧ (¬x) merges into the empty clause, which is unsatisfiable.
            if log is not None:
                others: Iterator[cnf.Clause] = it.chain.from_iterable(groups.values())
                log.extend(trace.false_clause_steps(cnf.FALSE_CLAUSE, others))
            return cnf.FALSE_CNF
        merged: cnf.Clause = cnf.Clause(clause - {literal})
        merged_variables: frozenset[cnf.Lit] = variables - {cnf.absolute_value(literal)}
        groups[merged_variables].add(merged)
        heapq.heappush(queue, (_merge_order(merged), merged, merged_variables))
    return cnf.Cnf(it.chain.from_iterable(groups.values()))


def subclause_reduction(cnf_instance: cnf.Cnf, *, steps: trace.Steps = False) -> cnf.Cnf:
    """Replace the conjunction of two clauses with the smaller clause.

    If c₁ c₂ : cnf.Clause, we sat the c₁ ≪ c₂ if every literal of c₁ is in c₂.

    Replace c₁ ∧ c₂ with c₁ whenever c₁ ≪ c₂.
    Perform action recursively.

    Args:
       cnf_instance: the Cnf to reduce.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.
    """
    log: trace.Log = trace.new_log(steps)
    reduced: cnf.Cnf = _drop_subsumed(cnf_instance, log)
    trace.print_steps(steps, log, reduced)
    return reduced


def _drop_subsumed(cnf_instance: cnf.Cnf, log: trace.Log) -> cnf.Cnf:
    """Do the work of `subclause_reduction`, and record the steps.

    Args:
       cnf_instance: the Cnf to reduce.
       log: the log to add the steps to, or ``None`` to record nothing.

    Return:
       The reduced Cnf.
    """
    kept: list[cnf.Clause] = cnf.drop_subsumed_clauses(cnf_instance)
    if log is not None:
        log.extend(trace.subsumption_steps(cnf_instance, kept))
    return cnf.Cnf(kept)


def reduce_cnf(cnf_instance: cnf.Cnf, *, steps: trace.Steps = False) -> cnf.Cnf:
    """Reduce distance=1 as well as subclauses.

    The result is logically equivalent to the input. Clauses that hold a literal and its
    negation are always true, so they are dropped; if no other clause is left, the result
    is ``TRUE``.

    Args:
       cnf_instance: the Cnf to reduce.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.

    Raises:
       ValueError: if the Cnf contains ``TRUE`` or ``FALSE`` literals.
    """
    log: trace.Log = trace.new_log(steps)
    reduced: cnf.Cnf = _drop_subsumed(_merge_clauses(cnf_instance, log), log)
    trace.print_steps(steps, log, reduced)
    return reduced


if __name__ == '__main__':  # pragma: no cover
    x: cnf.Cnf = cnf.cnf([[1, 2, -3], [1, 2, 3], [-1, -2, 3], [4, 5], [4, 5, -6]])
    print(reduce_cnf(x))
