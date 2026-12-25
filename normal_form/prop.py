"""Functions for propositional calculus -- conjunction, disjunction and negation."""

import functools as ft
import itertools as it
from collections.abc import Iterator

from loguru import logger

from normal_form import trace
from normal_form.cnf import Clause, Cnf, Lit, clause, cnf, neg, tauto_reduce
from normal_form.minimization import _smallest_negation

# Conjunction
# ===========


def literal_and_literal(literal1: Lit, literal2: Lit) -> Cnf:
    """Conjunction of a literal and a literal.

    Args:
       literal1: the first literal.
       literal2: the second literal.

    Return:
       The Cnf ``literal1 ∧ literal2``, with one unit clause per literal.
    """
    return cnf([[literal1], [literal2]])


def clause_and_literal(clause_: Clause, literal: Lit) -> Cnf:
    """Conjunction of a clause and a literal.

    Args:
       clause_: a clause.
       literal: a literal.

    Return:
       The Cnf ``clause_ ∧ literal``, with ``clause_`` and the unit clause of ``literal``.
    """
    return cnf([clause_, [literal]])


def clause_and_clause(clause1: Clause, clause2: Clause) -> Cnf:
    """Conjunction of a clause and a clause.

    Args:
       clause1: the first clause.
       clause2: the second clause.

    Return:
       The Cnf ``clause1 ∧ clause2``, with the two clauses.
    """
    return cnf([clause1, clause2])


def cnf_and_literal(cnf1: Cnf, literal: Lit) -> Cnf:
    """Conjunction of a Cnf and a literal.

    Args:
       cnf1: a Cnf.
       literal: a literal.

    Return:
       The Cnf ``cnf1 ∧ literal``: the clauses of ``cnf1`` and the unit clause of ``literal``.
    """
    return cnf(cnf1 | {(literal,)})


def cnf_and_clause(cnf1: Cnf, clause_: Clause) -> Cnf:
    """Conjunction of a Cnf and a clause.

    Args:
       cnf1: a Cnf.
       clause_: a clause.

    Return:
       The Cnf ``cnf1 ∧ clause_``: the clauses of ``cnf1`` and ``clause_``.
    """
    return cnf(cnf1 | {clause_})


def cnf_and_cnf(cnf1: Cnf, cnf2: Cnf) -> Cnf:
    """Conjunction of a Cnf and a Cnf.

    Args:
       cnf1: the first Cnf.
       cnf2: the second Cnf.

    Return:
       The Cnf ``cnf1 ∧ cnf2``: the union of their clauses.
    """
    return cnf(cnf1 | cnf2)


# Disjunction
# ===========


def literal_or_literal(literal1: Lit, literal2: Lit) -> Clause:
    """Disjunction of a literal and a literal.

    Args:
       literal1: the first literal.
       literal2: the second literal.

    Return:
       The Clause ``literal1 ∨ literal2``.
    """
    return clause([literal1, literal2])


def clause_or_literal(clause_: Clause, literal: Lit) -> Clause:
    """Disjunction of a clause and a literal.

    Args:
       clause_: a clause.
       literal: a literal.

    Return:
       The Clause ``clause_ ∨ literal``: the literals of ``clause_`` and ``literal``.
    """
    return clause(clause_ | {literal})


def clause_or_clause(clause1: Clause, clause2: Clause) -> Clause:
    """Disjunction of a clause and a clause.

    Args:
       clause1: the first clause.
       clause2: the second clause.

    Return:
       The Clause ``clause1 ∨ clause2``: the union of their literals.
    """
    return clause(clause1 | clause2)


def cnf_or_literal(cnf1: Cnf, literal: Lit) -> Cnf:
    """Disjunction of a Cnf and a literal.

    Args:
       cnf1: a Cnf.
       literal: a literal.

    Return:
       The Cnf ``cnf1 ∨ literal``, made by adding ``literal`` to every clause of ``cnf1``.
    """
    return cnf([clause_or_literal(clause, literal) for clause in cnf1])


def cnf_or_clause(cnf1: Cnf, clause_: Clause) -> Cnf:
    """Disjunction of a Cnf and a clause.

    Args:
       cnf1: a Cnf.
       clause_: a clause.

    Return:
       The Cnf ``cnf1 ∨ clause_``, made by adding the literals of ``clause_`` to every
          clause of ``cnf1``.
    """
    return cnf([clause_or_clause(clause1, clause_) for clause1 in cnf1])


def _distribute(cnf1: Cnf, cnf2: Cnf) -> Cnf:
    """Join every clause of ``cnf1`` with every clause of ``cnf2``, without steps."""
    return cnf(clause1 | clause2 for clause1 in cnf1 for clause2 in cnf2)


def _distribution_lines(terms: list[Cnf]) -> Iterator[trace.Line]:
    """Turn a disjunction of Cnfs into one Cnf, by distributing over two terms at a time.

    Args:
       terms: at least one Cnf.

    Return:
       One line for each distribution. The one term of the last line is the result.
    """
    products: Iterator[Cnf] = it.accumulate(terms, _distribute)
    for position, (left, product) in enumerate(it.pairwise(products), start=1):
        one_clause_each: bool = len(left) == len(terms[position]) == 1
        rule: trace.Rule = (
            trace.Rule.COMBINE_LITERALS if one_clause_each else trace.Rule.DISTRIBUTE
        )
        yield trace.Line((product, *terms[position + 1 :]), rule=rule)


def cnf_or_cnf(cnf1: Cnf, cnf2: Cnf, *, steps: trace.Steps = False) -> Cnf:
    """Disjunction of a Cnf and a Cnf.

    Args:
       cnf1: the first Cnf.
       cnf2: the second Cnf.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.

    Return:
       The Cnf ``cnf1 ∨ cnf2``, made by distributing: one clause ``c₁ ∨ c₂`` for every
          clause ``c₁`` of ``cnf1`` and every clause ``c₂`` of ``cnf2``.
    """
    log: trace.Log = trace.new_log(steps)
    if log is not None:
        lines: Iterator[trace.Line] = it.chain(
            [trace.Line((cnf1, cnf2))], _distribution_lines([cnf1, cnf2])
        )
        log.extend(trace.derivation(lines))
    trace.print_steps(steps, log)
    return _distribute(cnf1, cnf2)


# Negation
# ========


def neg_clause(clause1: Clause) -> Cnf:
    """Negate a Clause by distributing negation across literals and returning resulting Cnf.

    Example:
        negation of (a ∨ b ∨ ¬ c) = ¬(a ∨ b ∨ ¬ c) = (¬ a ∧ ¬ b ∧ c) : Cnf.

    This function is an almost-involution in the sense that two negations return us back to
    the original clause, but we pass through an intermediate Cnf-instance.
    """
    return cnf(clause([neg(literal)]) for literal in clause1)


def neg_cnf(cnf1: Cnf, *, smallest: bool = False, steps: trace.Steps = False) -> Cnf:
    """Negate a Cnf by distributing negation across clauses and returning resulting Cnf.

    Example:
        negation of (c₁ ∧ c₂) = ¬(c₁ ∧ c₂) = ¬c₁ ∨ ¬c₂ : Cnf.

    Negating twice gives back a logically equivalent Cnf, but not always the same Cnf: the
    result can contain extra, subsumed clauses that `tauto_reduce` may remove.

    With ``smallest=True``, the result comes from the truth table of ``cnf1`` instead, and has
    as few clauses as possible. It is as small as
    ``minimization.minimal_cnf(neg_cnf(cnf1))``, but the large negation in between is never
    built. Use ``minimal_cnf`` yourself to get the fewest literals instead of the fewest
    clauses. The guide on smallest CNFs compares the two in more detail.

    Args:
       cnf1: the Cnf to negate.
       smallest: ``True`` to return a negation with as few clauses as possible, and then as
          few literals in total as possible. There can be several, and this returns one of
          them. It can be much slower for a Cnf with many Variables, as in
          `minimization.minimal_cnf`.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`. With ``smallest=True``, the steps show the truth table and the prime
          implicates, and not how the clauses are multiplied out.

    Return:
       A Cnf equivalent to ``¬cnf1``.

    Raises:
       TooManyVariablesError: if ``smallest`` is ``True`` and ``cnf1`` still has more than
          `minimization.MAX_VARIABLES` Variables after `tauto_reduce`.
    """
    log: trace.Log = trace.new_log(steps)
    if smallest:
        smallest_negation: Cnf = _smallest_negation(cnf1, log)
        trace.print_steps(steps, log)
        return smallest_negation
    if log is not None:
        log.extend(trace.derivation(_negation_lines(cnf1)))
    trace.print_steps(steps, log)
    return ft.reduce(_distribute, map(neg_clause, cnf1))


def _negation_lines(cnf1: Cnf) -> Iterator[trace.Line]:
    """Derive the negation of a Cnf, one line at a time.

    Args:
       cnf1: the Cnf to negate.

    Return:
       The lines from ``¬cnf1`` to the Cnf that `neg_cnf` returns.
    """
    clauses: list[Clause] = sorted(cnf1, key=trace.clause_order)
    only_literals: bool = all(len(clause_) == 1 for clause_ in clauses)
    negated_clauses: list[Cnf] = list(map(neg_clause, clauses))
    yield trace.Line((cnf1,), negated=True)
    yield trace.Line(
        tuple(cnf([clause_]) for clause_ in clauses),
        negated=True,
        rule=trace.Rule.DE_MORGAN,
    )
    yield trace.Line(
        tuple(negated_clauses),
        rule=trace.Rule.NEGATE_LITERALS if only_literals else trace.Rule.DE_MORGAN,
    )
    yield from _distribution_lines(negated_clauses)


if __name__ == '__main__':  # pragma: no cover
    logger.info('Conjunction between two Cnfs:')
    logger.info('>>> cnf_and_cnf(cnf([[1, 2], [3, 4]]), cnf([[-1, 5], [6]]))')
    logger.info(cnf_and_cnf(cnf([[1, 2], [3, 4]]), cnf([[-1, 5], [6]])))
    logger.info('\n')
    logger.info('Disjunction between two Cnfs:')
    logger.info('>>> cnf_or_cnf(cnf([[1, 2], [3, 4]]), cnf([[-1, 5], [6]]))')
    logger.info(cnf_or_cnf(cnf([[1, 2], [3, 4]]), cnf([[-1, 5], [6]])))
    logger.info('>>> tauto_reduce(_)')
    logger.info(tauto_reduce(cnf_or_cnf(cnf([[1, 2], [3, 4]]), cnf([[-1, 5], [6]]))))
    logger.info('\n')
    logger.info('Negation of a Cnf:')
    logger.info('>>> neg_cnf(cnf([[1, -2], [2, -3]]))')
    logger.info(neg_cnf(cnf([[1, -2], [2, -3]])))
    logger.info('>>> tauto_reduce(_)')
    logger.info(tauto_reduce(neg_cnf(cnf([[1, -2], [2, -3]]))))
