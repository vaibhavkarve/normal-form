"""Deterministic Cnf instances for the benchmarks.

Every instance comes from a seeded random generator, so the base branch and the
pull request are timed on exactly the same input.
"""

import random

from normal_form.cnf import Cnf, cnf

# The satisfiability phase transition of random 3-SAT: instances with about this
# many clauses per variable are the hardest on average.
PHASE_TRANSITION_RATIO: float = 4.26


def random_ksat_ints(
    num_variables: int, num_clauses: int, k: int = 3, seed: int = 0
) -> list[list[int]]:
    """Return a random k-SAT instance as a list of integer clauses.

    Args:
       num_variables: the instance uses Variables ``1`` to ``num_variables``.
       num_clauses: how many clauses to make.
       k: the number of distinct Variables in each clause.
       seed: the seed of the random generator.

    Return:
       ``num_clauses`` lists of ``k`` nonzero integers, each negated with probability 1/2.

    """
    rng: random.Random = random.Random(seed)
    return [
        [v if rng.random() < 0.5 else -v for v in rng.sample(range(1, num_variables + 1), k)]
        for _ in range(num_clauses)
    ]


def random_3sat(num_variables: int, seed: int = 0) -> Cnf:
    """Return a random 3-SAT Cnf at the phase transition.

    Args:
       num_variables: the number of Variables.
       seed: the seed of the random generator.

    Return:
       A Cnf with about ``4.26 * num_variables`` clauses of 3 Lits each.

    """
    num_clauses: int = round(PHASE_TRANSITION_RATIO * num_variables)
    return cnf(random_ksat_ints(num_variables, num_clauses, seed=seed))
