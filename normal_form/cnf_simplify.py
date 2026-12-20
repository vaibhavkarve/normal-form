#!/usr/bin/env python3.8
"""Functions for simplifying Cnfs, particularly (a∨b∨c) ∧ (a∨b∨¬c) to (a∨b).

This simplification is traditionally handled by the Quine–McCluskey
algorithm. But for our simple use-case, this might be over-engineered.

Instead we implement our own functions for making this simplification.

"""

import itertools as it

from normal_form import cnf


def absolute_literals_of_clause(clause: cnf.Clause) -> set[cnf.Lit]:
    """Return the set of the absolute values of all literals in a clause.

    absolute_literals_of_clause = set ∘ map(cnf.absolute_value, __)

    Raises:
       ValueError: if the clause contains ``TRUE`` or ``FALSE``.
    """
    return {cnf.absolute_value(literal) for literal in clause}


def differing_lits(clause1: cnf.Clause, clause2: cnf.Clause) -> frozenset[cnf.Lit]:
    """Give a set of literals that two clauses differ on.

    This returns a set that can give us twice the Hamming distance between
    clauses when both clauses contain the same variables.

    Quick way to compute set of distinct lits is to calculate the symmetric
    difference between them (using the ^ operator).

    ∀ c : cnf.Clause,
       differing_lits(c, c) = ∅
    ∀ c d : cnf.Clause,
       differing_lits(c, d) = differing_lits(d, c)

    """
    return clause1 ^ clause2


def equivalent_smaller_clause(clause1: cnf.Clause, clause2: cnf.Clause) -> cnf.Clause:
    """Given clauses that are distance 1 apart, return smaller equiv. clause.

    The clauses must differ only in the sign of one variable, like (a ∨ b ∨ c) and
    (a ∨ b ∨ ¬c). The smaller equivalent clause is then their intersection, (a ∨ b).
    This is computed using the `&` operator.

    Raises:
       ValueError: if the clauses do not differ only in the sign of one variable, or
          if they are (x) and (¬x), whose intersection is empty.
    """
    match tuple(differing_lits(clause1, clause2)):
        case (literal, other) if other == cnf.neg(literal):
            return cnf.clause(clause1 & clause2)
        case _:
            raise ValueError(
                f"Clauses {set(clause1)} and {set(clause2)} must differ only in the sign "
                "of one variable."
            )


def reduce_distance_one_clauses(cnf_instance: cnf.Cnf) -> cnf.Cnf:
    """Merge clauses that differ only in the sign of one variable.

    Repeatedly replace a pair of clauses like (a ∨ b ∨ c) and (a ∨ b ∨ ¬c) with (a ∨ b),
    until no such pair is left. If a pair (x) and (¬x) is found, return ``FALSE``. The Cnf
    must be tautologically reduced and must not contain ``TRUE`` or ``FALSE`` literals; apply
    `cnf.tauto_reduce` first.

    The problem this function is trying to solve is known to be NP-hard. This is an
    inefficient solution to this problem. Do not apply it to Cnfs with more than 5
    variables.

    Raises:
       ValueError: if the Cnf contains ``TRUE`` or ``FALSE`` literals.
    """
    for clause1, clause2 in it.combinations(cnf_instance, 2):
        var_set1: set[cnf.Lit] = absolute_literals_of_clause(clause1)
        var_set2: set[cnf.Lit] = absolute_literals_of_clause(clause2)
        if var_set1 == var_set2 and len(differing_lits(clause1, clause2)) == 2:
            # Hamming distance in clauses = 1
            if len(clause1) == 1:
                # (x) ∧ (¬x) merges into the empty clause, which is unsatisfiable.
                return cnf.FALSE_CNF
            reduced_cnf = cnf_instance - {clause1, clause2}
            reduced_cnf = reduced_cnf | {equivalent_smaller_clause(clause1, clause2)}
            return reduce_distance_one_clauses(cnf.cnf(reduced_cnf))
    return cnf_instance


def subclause_reduction(cnf_instance: cnf.Cnf) -> cnf.Cnf:
    """Replace the conjunction of two clauses with the smaller clause.

    If c₁ c₂ : cnf.Clause, we sat the c₁ ≪ c₂ if every literal of c₁ is in c₂.

    Replace c₁ ∧ c₂ with c₁ whenever c₁ ≪ c₂.
    Perform action recursively.
    """
    for clause1, clause2 in it.permutations(cnf_instance, 2):
        if clause1 <= clause2:
            new_cnf: cnf.Cnf = cnf.cnf(cnf_instance - {clause2})
            return subclause_reduction(new_cnf)
    return cnf_instance


def reduce_cnf(cnf_instance: cnf.Cnf) -> cnf.Cnf:
    """Reduce distance=1 as well as subclauses.

    Raises:
       ValueError: if the Cnf contains ``TRUE`` or ``FALSE`` literals.
    """
    return subclause_reduction(reduce_distance_one_clauses(cnf_instance))


if __name__ == '__main__':  # pragma: no cover
    x: cnf.Cnf = cnf.cnf([[1, 2, -3], [1, 2, 3], [-1, -2, 3], [4, 5], [4, 5, -6]])
    print(reduce_cnf(x))
