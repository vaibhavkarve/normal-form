#!/usr/bin/env python3.8
"""Functions for sat-checking Cnfs.

Satisfiability of Cnfs
======================
A Cnf is satisfiable if there exists a truth assignment for each variable in the Cnf
such that on applying the assignment, the Cnf evaluates to True.
This module implements three different sat-solvers. Each returns a satisfying
Assignment if the Cnf is satisfiable, and ``False`` otherwise. A Cnf that reduces to
TRUE is satisfied by the empty Assignment ``{}``, which is falsy, so test results with
``is False``/``is not False`` rather than by their truth value:

   1. cnf_bruteforce_satcheck: a brute-force solver.  This solver is easy to
      understand and reason about. It does not have other external
      dependencies. However, it is quite slow.

   2. cnf_pysat_satcheck: using the `pysat` library's Minisat22 solver.  This solver
      calls Minisat v2.2 via the pysat library. It is the fast solver in this list
      but has many external dependencies (because pysat has many dependencies).

   3. cnf_minisat_satcheck: using Minisat v2.2 as a subprocess.  This calls minisat.c
      directly as a subprocess. minisat.c is easy to obtain and install. However,
      creating subprocesses is not a very fast process.

TODO: Add a function for equisatisfiability of Cnfs
"""

# Imports from standard library
import itertools as it
import subprocess
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Literal, cast

# Imports from third-party modules.
from loguru import logger
from pysat.solvers import Minisat22  # type: ignore[import]

# Imports from local modules.
from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Assignment,
    Bool,
    Cnf,
    Lit,
    Variable,
    absolute_value,
    assign,
    cnf,
    int_repr,
    lit,
    lits,
    tauto_reduce,
    variable,
)

# Functions for Checking Satisfiability of Cnfs
# =============================================


def cnf_variables(cnf_instance: Cnf) -> frozenset[Variable]:
    """Return the Variables that appear in a Cnf, ignoring the TRUE/FALSE Lits.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       The set of Variables whose Lits (or their negations) occur in ``cnf_instance``.
       The Cnf is not tautologically reduced first.

    """
    lit_set: frozenset[Lit] = lits(cnf_instance) - {lit(Bool.TRUE), lit(Bool.FALSE)}
    return frozenset(variable(cast(int, absolute_value(literal).value)) for literal in lit_set)


def generate_assignments(cnf_instance: Cnf) -> Iterator[Assignment]:
    """Generate all :math:`2^n` truth-assignments for a Cnf with :math:`n` Variables.

    A Cnf's `truth-assignment` will be represented as a dictionary with keys being
    all the Variables that appear in the Cnf and values being Bools.

    Edge cases:

       * ``TRUE``/``FALSE`` Cnfs are treated as having :math:`0` Variables and
         therefore their only corresponding truth-assignment is the empty dictionary.
         In other words, the function returns ``({})``.

       * Any Cnf that can be tautologically reduced to TRUE/FALSE also returns ``({})``.

       * This function cannot distinguish between sat/unsat Cnfs.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       First, tautologically reduce the Cnf. Then, return an Iterator of
       truth-assignment dictionaries with keys being Variables and values being
       Bools.

    """
    variable_set: frozenset[Variable] = cnf_variables(tauto_reduce(cnf_instance))

    assignment_values: Iterator[tuple[Bool, ...]]
    assignment_values = it.product([Bool.TRUE, Bool.FALSE], repeat=len(variable_set))

    for boolean_tuple in assignment_values:
        yield dict(zip(variable_set, boolean_tuple, strict=True))


def model_to_assignment(model: Iterable[int], variable_set: frozenset[Variable]) -> Assignment:
    """Convert a SAT-solver model into an Assignment on the given Variables.

    Args:
       model: nonzero integers as returned by a solver, where ``v`` means Variable ``v``
          is TRUE and ``-v`` means it is FALSE.
       variable_set: the Variables to keep. Solvers report every Variable from 1 up to
          the largest one, so this drops those that do not occur in the Cnf.

    Return:
       A dict mapping each Variable of ``variable_set`` found in ``model`` to its Bool.

    """
    return {
        variable(abs(value)): Bool.TRUE if value > 0 else Bool.FALSE
        for value in model
        if abs(value) in variable_set
    }


def cnf_bruteforce_satcheck(cnf_instance: Cnf) -> Assignment | Literal[False]:
    """Use brute force to check satisfiability of Cnf.

    .. note::
       Brute-forcing is the most sub-optimal strategy possible. Do not use this function
       on large Cnfs. (Anything more than 6 Variables or 6 Clauses is large.)

    .. warning::
       A Cnf that reduces to TRUE is satisfied by the empty Assignment ``{}``, which is
       falsy. Test the result with ``is not False``, not by its truth value.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       First, tautologically reduce the Cnf. Then, if the Cnf is satisfiable return the
       first satisfying Assignment found, else return ``False``. The Assignment covers
       the Variables of the reduced Cnf; any Variable it leaves out can take either value.

    """
    cnf_reduced: Cnf = tauto_reduce(cnf_instance)

    if cnf_reduced == TRUE_CNF:
        return {}
    if cnf_reduced == FALSE_CNF:
        return False

    def assigns_cnf_to_true(assignment: Assignment) -> bool:
        return assign(cnf_reduced, assignment) == TRUE_CNF

    satisfying_assignments: Iterator[Assignment]
    satisfying_assignments = filter(assigns_cnf_to_true, generate_assignments(cnf_reduced))

    return next(satisfying_assignments, False)


def cnf_pysat_satcheck(cnf_instance: Cnf) -> Assignment | Literal[False]:
    """Use the `pysat` library's Minisat22 solver to sat-check a Cnf.

    .. warning::
       A Cnf that reduces to TRUE is satisfied by the empty Assignment ``{}``, which is
       falsy. Test the result with ``is not False``, not by its truth value.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       First, tautologically reduce the Cnf. Then, if the Cnf is satisfiable return the
       satisfying Assignment that Minisat22 found, else return ``False``. The Assignment
       covers the Variables of the reduced Cnf; any Variable it leaves out can take
       either value.

    """
    cnf_reduced: Cnf = tauto_reduce(cnf_instance)

    if cnf_reduced == TRUE_CNF:
        return {}
    if cnf_reduced == FALSE_CNF:
        return False

    with Minisat22(bootstrap_with=int_repr(cnf_reduced)) as solver:
        if not solver.solve():
            return False
        model: list[int] = solver.get_model()
    return model_to_assignment(model, cnf_variables(cnf_reduced))


def cnf_to_dimacs(cnf_instance: Cnf) -> str:
    """Convert a Cnf to DIMACS format.

    The Cnf is tautologically reduced first so as to not contain TRUE or FALSE lits.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       A string which consists of lines. Each line is a Clause of the Cnf ending with
       zero. Each lit in the Clause is written with a space delimiter.

       After tautological reduction, if the Cnf reduced to TRUE or FALSE then return a
       string that will be correctly interpreted as such.

    """
    cnf_reduced: Cnf
    cnf_reduced = tauto_reduce(cnf_instance)

    if cnf_reduced == TRUE_CNF:
        return ''  # A Clause that is always satisfied
    if cnf_reduced == FALSE_CNF:
        return '0'  # A Clause that can never be satisfied

    clause_strs: map[map[str]]
    clause_strs = map(lambda clause: map(str, clause), int_repr(cnf_reduced))

    clause_strs_with_tails: map[str]
    clause_strs_with_tails = map(lambda clause_str: ' '.join(clause_str) + ' 0', clause_strs)

    return '\n'.join(clause_strs_with_tails)


def cnf_minisat_satcheck(cnf_instance: Cnf) -> Assignment | Literal[False]:
    """Use the `subprocess` library to call minisat.c solver to sat-check a Cnf.

    minisat.c should be correctly installed for this to work.

    .. warning::
       A Cnf that reduces to TRUE is satisfied by the empty Assignment ``{}``, which is
       falsy. Test the result with ``is not False``, not by its truth value.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       If the Cnf is satisfiable return the satisfying Assignment that minisat wrote
       to its result file, else return ``False``. The Assignment covers the Variables
       of the tautologically-reduced Cnf; any Variable it leaves out can take either
       value.

    """
    cnf_reduced: Cnf = tauto_reduce(cnf_instance)

    with tempfile.TemporaryDirectory() as tmp_dir:
        input_path: Path = Path(tmp_dir) / 'input.cnf'
        result_path: Path = Path(tmp_dir) / 'result.txt'
        input_path.write_text(cnf_to_dimacs(cnf_reduced))
        output: str = subprocess.run(
            ['minisat', '-rnd-init', '-verb=0', str(input_path), str(result_path)],
            text=True,
            capture_output=True,
            check=False,
        ).stdout
        assert output, "Empty output. Check if minisat is installed on your system."
        result_lines: list[str] = result_path.read_text().split('\n')

    if result_lines[0] == 'UNSAT':
        return False
    if result_lines[0] == 'SAT':
        model: map[int] = map(int, result_lines[1].split())
        return model_to_assignment(model, cnf_variables(cnf_reduced))
    raise RuntimeError('Unexpected result from minisat.', result_lines)  # pragma: no cover


if __name__ == '__main__':  # pragma: no cover
    logger.info('We have several different sat-solvers implemented here.')
    logger.info(">>> cnf_bruteforce_satcheck(cnf([[1, 2], [-1, 2], [1, -2]]))")
    logger.success(cnf_bruteforce_satcheck(cnf([[1, 2], [-1, 2], [1, -2]])))
    logger.info('\n')
    logger.info('An example which is unsatisfiable:')
    logger.info(">>> cnf_pysat_satcheck(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]]))")
    logger.success(cnf_pysat_satcheck(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]])))
