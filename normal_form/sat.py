"""Functions for sat-checking Cnfs.

Satisfiability of Cnfs
======================
A Cnf is satisfiable if there exists a truth assignment for each variable in the Cnf
such that on applying the assignment, the Cnf evaluates to True.
This module implements four different sat-solvers. Each one first tautologically
reduces the Cnf, then returns ``True`` if and only if it reduced to TRUE, ``False`` if it
is unsatisfiable, and a satisfying (nonempty) Assignment otherwise. So the truth value of
the result always says whether the Cnf is satisfiable:

   1. cnf_bruteforce_satcheck: a brute-force solver.  This solver is easy to
      understand and reason about. It does not have other external
      dependencies. However, it takes time exponential in the number of
      Variables.

   2. cnf_pysat_satcheck: using a solver from the `pysat` library.  This defaults to
      Minisat v2.2 but takes the name of any other PySAT solver, such as
      ``"cadical195"`` or ``"glucose4"``. It is the fast solver in this list but has
      many external dependencies (because pysat has many dependencies).

   3. cnf_minisat_satcheck: using Minisat v2.2 as a subprocess.  This calls minisat.c
      directly as a subprocess. minisat.c is easy to obtain and install. However,
      creating subprocesses is not a very fast process.

   4. cnf_z3_satcheck: using the [z3](https://github.com/Z3Prover/z3) SMT solver.
      This is an independent solver for cross-checking the others. It is optional:
      install it with ``pip install "normal-form[z3]"``.

TODO: Add a function for equisatisfiability of Cnfs
"""

# Imports from standard library
import itertools as it
import shutil
import subprocess
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import cast

# Imports from third-party modules.
from loguru import logger
from pysat.solvers import Solver

# Imports from local modules.
from normal_form import trace
from normal_form.cnf import (
    FALSE_CLAUSE,
    FALSE_CNF,
    TRUE_CNF,
    Assignment,
    Bool,
    Cnf,
    Variable,
    clause,
    cnf,
    int_repr,
    lits,
    reduce_and_log,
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
    return frozenset(
        Variable(abs(literal)) for literal in lits(cnf_instance) if isinstance(literal, int)
    )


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
       Bools. The order is fixed: Variables in increasing order, and assignments in
       the order of ``it.product([TRUE, FALSE], ...)`` over them.

    """
    variables: list[Variable] = sorted(cnf_variables(tauto_reduce(cnf_instance)))

    assignment_values: Iterator[tuple[Bool, ...]]
    assignment_values = it.product([Bool.TRUE, Bool.FALSE], repeat=len(variables))

    for boolean_tuple in assignment_values:
        yield dict(zip(variables, boolean_tuple, strict=True))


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


def _reduce_or_decide(cnf_instance: Cnf, log: trace.Log = None) -> Cnf | bool:
    """Tautologically reduce a Cnf, as every solver does first.

    Args:
       cnf_instance: the Cnf to work on.
       log: the log to add the steps to, or ``None`` to record nothing.

    Return:
       ``True`` if the Cnf reduced to TRUE, ``False`` if it reduced to FALSE, and
       otherwise the reduced Cnf, which then holds only integer Lits.

    """
    cnf_reduced: Cnf = reduce_and_log(cnf_instance, log)
    if cnf_reduced == TRUE_CNF:
        return True
    if cnf_reduced == FALSE_CNF:
        return False
    return cnf_reduced


def cnf_bruteforce_satcheck(
    cnf_instance: Cnf, *, steps: trace.Steps = False
) -> Assignment | bool:
    """Use brute force to check satisfiability of Cnf.

    The reduced Cnf is converted once into Clauses of ``(index, polarity)`` pairs,
    one index per Variable. Each of the :math:`2^n` truth-assignments is then a
    tuple of Python bools, and is checked against the Clauses with short-circuiting
    ``all``/``any``. The search stops at the first satisfying assignment.

    .. note::
       Brute-forcing is the most sub-optimal strategy possible. Its running time
       doubles with each Variable, so keep to Cnfs with about 20 Variables or fewer.

    Args:
       cnf_instance: the Cnf to work on.
       steps: ``True`` to print each step, or ``"latex"`` to print them as LaTeX. See
          `trace`.

    Return:
       First, tautologically reduce the Cnf. Return ``True`` if it reduced to TRUE,
       ``False`` if it is unsatisfiable, and otherwise the first satisfying Assignment
       found. The Assignment covers the Variables of the reduced Cnf; any Variable it
       leaves out can take either value.

    """
    log: trace.Log = trace.new_log(steps)
    result: Assignment | bool = _bruteforce(cnf_instance, log)
    decided: Cnf | None = None
    if isinstance(result, bool):
        decided = TRUE_CNF if result else FALSE_CNF
    trace.print_steps(steps, log, decided)
    return result


def _bruteforce(cnf_instance: Cnf, log: trace.Log) -> Assignment | bool:
    """Do the work of `cnf_bruteforce_satcheck`, and record the steps.

    Args:
       cnf_instance: the Cnf to work on.
       log: the log to add the steps to, or ``None`` to record nothing.

    Return:
       What `cnf_bruteforce_satcheck` returns.
    """
    cnf_reduced: Cnf | bool = _reduce_or_decide(cnf_instance, log)
    if isinstance(cnf_reduced, bool):
        return cnf_reduced

    variables: list[Variable] = sorted(cnf_variables(cnf_reduced))
    index: dict[int, int] = {var: position for position, var in enumerate(variables)}
    # A reduced Cnf other than TRUE/FALSE has only integer Lits. `it.product` changes
    # the last Variable fastest, so a new assignment most often breaks a Clause over the
    # highest Variables. Checking those Clauses first rejects assignments sooner. Ties
    # are broken by the Lits, so that the steps depend only on the Cnf.
    sorted_clauses: list[frozenset[int]] = sorted(
        cast(frozenset[frozenset[int]], cnf_reduced),
        key=lambda clause_instance: (
            sorted(map(abs, clause_instance), reverse=True),
            sorted(clause_instance),
        ),
        reverse=True,
    )
    clauses: tuple[tuple[tuple[int, bool], ...], ...] = tuple(
        tuple((index[abs(value)], value > 0) for value in clause_instance)
        for clause_instance in sorted_clauses
    )

    def satisfies(values: tuple[bool, ...]) -> bool:
        return all(
            any(values[position] is polarity for position, polarity in clause_pairs)
            for clause_pairs in clauses
        )

    satisfying: Iterator[tuple[bool, ...]]
    satisfying = filter(satisfies, it.product((True, False), repeat=len(variables)))
    values: tuple[bool, ...] | None = next(satisfying, None)
    if log is not None:
        log.extend(_trials(variables, sorted_clauses, values))
    if values is None:
        return False
    return {
        var: Bool.TRUE if value else Bool.FALSE
        for var, value in zip(variables, values, strict=True)
    }


def _trials(
    variables: list[Variable],
    clauses: list[frozenset[int]],
    satisfying: tuple[bool, ...] | None,
) -> Iterator[trace.Trial]:
    """Explain a brute-force search, one assignment at a time.

    Args:
       variables: the Variables of the Cnf, in increasing order.
       clauses: the Clauses of the Cnf, in the order that the search checks them.
       satisfying: the values that the search stopped at, or ``None`` if it found none.

    Return:
       One step for each assignment tried, with the first Clause that it falsifies.
    """
    for values in it.product((True, False), repeat=len(variables)):
        true_lits: set[int] = {
            var if value else -var for var, value in zip(variables, values, strict=True)
        }
        falsified: frozenset[int] | None = next(filter(true_lits.isdisjoint, clauses), None)
        yield trace.Trial(
            {
                var: Bool.TRUE if value else Bool.FALSE
                for var, value in zip(variables, values, strict=True)
            },
            None if falsified is None else clause(falsified),
        )
        if values == satisfying:
            return


def cnf_pysat_satcheck(cnf_instance: Cnf, solver: str = "minisat22") -> Assignment | bool:
    """Use a solver from the `pysat` library to sat-check a Cnf.

    The solver is created in a ``with`` block, so its memory is freed on return.

    Args:
       cnf_instance: the Cnf to work on.
       solver: the name of the PySAT solver to use, such as ``"minisat22"`` (the
          default), ``"cadical195"`` or ``"glucose4"``. See
          ``pysat.solvers.SolverNames`` for every name.

    Return:
       First, tautologically reduce the Cnf. Return ``True`` if it reduced to TRUE,
       ``False`` if it is unsatisfiable, and otherwise the satisfying Assignment that
       the solver found. The Assignment covers the Variables of the reduced Cnf; any
       Variable it leaves out can take either value.

    Raises:
       pysat.solvers.NoSuchSolverError: if ``solver`` is not the name of a PySAT
          solver and the Cnf does not reduce to TRUE or FALSE.

    """
    cnf_reduced: Cnf | bool = _reduce_or_decide(cnf_instance)
    if isinstance(cnf_reduced, bool):
        return cnf_reduced

    with Solver(name=solver, bootstrap_with=int_repr(cnf_reduced)) as sat_solver:
        if not sat_solver.solve():
            return False
        model: list[int] = sat_solver.get_model()
    return model_to_assignment(model, cnf_variables(cnf_reduced))


def cnf_to_dimacs(cnf_instance: Cnf) -> str:
    """Convert a Cnf to DIMACS format.

    The Cnf is tautologically reduced first so as to not contain TRUE or FALSE lits.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       A string which consists of lines. The first line is the header
       ``p cnf <num_vars> <num_clauses>``, where ``num_vars`` is the largest Variable
       in the reduced Cnf. Each following line is a Clause of the Cnf ending with zero.
       Each lit in the Clause is written with a space delimiter.

       After tautological reduction, if the Cnf reduced to TRUE then return just the
       header ``p cnf 0 0`` (no Clauses), and if it reduced to FALSE then return the
       header ``p cnf 0 1`` followed by the empty Clause ``0``.

    """
    return _reduced_cnf_to_dimacs(tauto_reduce(cnf_instance))


def _reduced_cnf_to_dimacs(cnf_reduced: Cnf) -> str:
    """Convert a Cnf that is already tautologically reduced to DIMACS format.

    The solvers reduce their Cnf before anything else, so they call this to skip the
    second reduction that `cnf_to_dimacs` would do.

    Args:
       cnf_reduced: a Cnf for which ``tauto_reduce(cnf_reduced) == cnf_reduced``.

    Return:
       The same text as ``cnf_to_dimacs(cnf_reduced)``.

    """
    if cnf_reduced == TRUE_CNF:
        return 'p cnf 0 0'  # No Clauses, so always satisfied
    if cnf_reduced == FALSE_CNF:
        return 'p cnf 0 1\n0'  # The empty Clause, which can never be satisfied

    # A reduced Cnf other than TRUE/FALSE has only integer Lits.
    clause_values_list: tuple[tuple[int, ...], ...]
    clause_values_list = cast(tuple[tuple[int, ...], ...], int_repr(cnf_reduced))
    num_vars: int = max(abs(value) for values in clause_values_list for value in values)
    header: str = f'p cnf {num_vars} {len(clause_values_list)}'
    clause_lines: list[str] = [
        ' '.join(map(str, clause_values)) + ' 0' for clause_values in clause_values_list
    ]
    return '\n'.join([header, *clause_lines])


def parse_dimacs_header(header: str) -> tuple[int, int]:
    """Parse the ``p cnf <num_vars> <num_clauses>`` header line of a DIMACS file.

    Args:
       header: the header line, with surrounding whitespace stripped.

    Return:
       The pair ``(num_vars, num_clauses)``.

    Raises:
       ValueError: if the line is not of the form ``p cnf <int> <int>`` with both
          integers nonnegative.

    """
    fields: list[str] = header.split()
    if len(fields) != 4 or fields[:2] != ['p', 'cnf']:
        raise ValueError(
            f'Expected a header line "p cnf <num_vars> <num_clauses>", got {header!r}.'
        )
    num_vars: int
    num_clauses: int
    try:
        num_vars, num_clauses = int(fields[2]), int(fields[3])
    except ValueError as error:
        raise ValueError(f'Header counts must be integers, got {header!r}.') from error
    if num_vars < 0 or num_clauses < 0:
        raise ValueError(f'Header counts must be nonnegative, got {header!r}.')
    return num_vars, num_clauses


def cnf_from_dimacs(text: str) -> Cnf:
    """Read a Cnf from a string in DIMACS format.

    The input starts with an optional block of comment lines (starting with ``c``),
    then the header ``p cnf <num_vars> <num_clauses>``, then the Clauses. Each Clause
    is a list of nonzero integers ending with ``0``; Clauses may span several lines or
    share one line. Comment lines and blank lines are skipped anywhere. A line holding
    just ``%`` ends the input, as in the SATLIB benchmark files.

    The Cnf is not tautologically reduced. A file with no Clauses gives TRUE, and the
    empty Clause (a lone ``0``) gives the FALSE Clause, so that
    ``cnf_from_dimacs(cnf_to_dimacs(x)) == tauto_reduce(x)``.

    Args:
       text: the DIMACS text.

    Return:
       The Cnf that the text describes.

    Raises:
       ValueError: if the header is missing, repeated or malformed, if a token is not
          an integer, if the last Clause does not end with ``0``, if a Variable exceeds
          ``num_vars``, or if the number of Clauses differs from ``num_clauses``.

    """
    stripped: Iterator[str] = (line.strip() for line in text.splitlines())
    lines: list[str] = [
        line
        for line in it.takewhile(lambda line: line != '%', stripped)
        if line and not line.startswith('c')
    ]
    if not lines or not lines[0].startswith('p'):
        raise ValueError('Expected a header line "p cnf <num_vars> <num_clauses>" first.')
    header: str
    body: list[str]
    header, *body = lines
    num_vars: int
    num_clauses: int
    num_vars, num_clauses = parse_dimacs_header(header)

    if any(line.startswith('p') for line in body):
        raise ValueError('Found more than one header line.')
    tokens: list[str] = [token for line in body for token in line.split()]
    try:
        values: list[int] = list(map(int, tokens))
    except ValueError as error:
        raise ValueError(f'Clauses must hold only integers: {error}') from error
    if values and values[-1] != 0:
        raise ValueError('The last Clause does not end with 0.')

    too_large: list[int] = [value for value in values if abs(value) > num_vars]
    if too_large:
        raise ValueError(f'Variable {abs(too_large[0])} exceeds num_vars = {num_vars}.')

    # Splitting at each 0 leaves an empty list after the final 0, which we drop.
    ends: list[int] = [position for position, value in enumerate(values) if value == 0]
    clause_lists: list[list[int]] = [
        values[start + 1 : end] for start, end in zip([-1, *ends], ends, strict=False)
    ]
    if len(clause_lists) != num_clauses:
        raise ValueError(f'Header says {num_clauses} Clauses but found {len(clause_lists)}.')

    if not clause_lists:
        return TRUE_CNF
    return cnf(clause(ints) if ints else FALSE_CLAUSE for ints in clause_lists)


def cnf_from_dimacs_file(path: str | Path) -> Cnf:
    """Read a Cnf from a DIMACS file, such as a SATLIB benchmark.

    Args:
       path: the path to the file.

    Return:
       The Cnf that the file describes. See ``cnf_from_dimacs`` for the format.

    Raises:
       ValueError: if the file is not valid DIMACS.

    """
    return cnf_from_dimacs(Path(path).read_text())


MINISAT_SAT_EXIT_CODE: int = 10
"""The exit code with which minisat reports a satisfiable Cnf."""

MINISAT_UNSAT_EXIT_CODE: int = 20
"""The exit code with which minisat reports an unsatisfiable Cnf."""


def minisat_executable() -> str:
    """Find the minisat executable on the PATH.

    Return:
       The path to the minisat executable.

    Raises:
       FileNotFoundError: if there is no minisat executable on the PATH. The message
          says how to install it.

    """
    executable: str | None = shutil.which('minisat')
    if executable is None:
        raise FileNotFoundError(
            'Could not find the minisat executable on the PATH. Install it with '
            '`sudo apt-get install minisat` (Debian/Ubuntu) or `brew install minisat` '
            '(macOS), or build it from https://github.com/niklasso/minisat.'
        )
    return executable


def cnf_minisat_satcheck(cnf_instance: Cnf) -> Assignment | bool:
    """Use the `subprocess` library to call minisat.c solver to sat-check a Cnf.

    minisat.c should be correctly installed for this to work.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       First, tautologically reduce the Cnf. Return ``True`` if it reduced to TRUE,
       ``False`` if it is unsatisfiable, and otherwise the satisfying Assignment that
       minisat wrote to its result file. The Assignment covers the Variables of the
       reduced Cnf; any Variable it leaves out can take either value. minisat is only
       called when the reduced Cnf is neither TRUE nor FALSE. Its exit code says whether
       the Cnf is satisfiable.

    Raises:
       FileNotFoundError: if minisat is needed but is not on the PATH.
       RuntimeError: if minisat exits with a code other than 10 (SAT) or 20 (UNSAT).

    """
    cnf_reduced: Cnf | bool = _reduce_or_decide(cnf_instance)
    if isinstance(cnf_reduced, bool):
        return cnf_reduced

    executable: str = minisat_executable()
    with tempfile.TemporaryDirectory() as tmp_dir:
        input_path: Path = Path(tmp_dir) / 'input.cnf'
        result_path: Path = Path(tmp_dir) / 'result.txt'
        input_path.write_text(_reduced_cnf_to_dimacs(cnf_reduced))
        completed: subprocess.CompletedProcess[str] = subprocess.run(
            [executable, '-rnd-init', '-verb=0', str(input_path), str(result_path)],
            text=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=False,
        )
        if completed.returncode == MINISAT_UNSAT_EXIT_CODE:
            return False
        if completed.returncode != MINISAT_SAT_EXIT_CODE:
            raise RuntimeError(
                f'minisat exited with code {completed.returncode}, expected '
                f'{MINISAT_SAT_EXIT_CODE} (SAT) or {MINISAT_UNSAT_EXIT_CODE} (UNSAT). '
                f'stderr: {completed.stderr.strip()}'
            )
        # The result file holds 'SAT' on the first line and the model on the second.
        model_line: str = result_path.read_text().split('\n')[1]

    model: map[int] = map(int, model_line.split())
    return model_to_assignment(model, cnf_variables(cnf_reduced))


Z3_MISSING_MESSAGE: str = (
    'cnf_z3_satcheck needs the z3 solver, which is optional. Install it with '
    '`pip install "normal-form[z3]"` (or `pip install z3-solver`).'
)
"""The error message when the optional z3 dependency is not installed."""


def cnf_z3_satcheck(cnf_instance: Cnf) -> Assignment | bool:
    """Use the z3 SMT solver to sat-check a Cnf.

    The reduced Cnf is passed to a fresh ``z3.Solver`` as DIMACS text, which z3 parses
    natively. z3 is imported only when it is needed, so the rest of the module works
    without it.

    Args:
       cnf_instance: the Cnf to work on.

    Return:
       First, tautologically reduce the Cnf. Return ``True`` if it reduced to TRUE,
       ``False`` if it is unsatisfiable, and otherwise the satisfying Assignment that z3
       found. The Assignment covers the Variables of the reduced Cnf; any Variable it
       leaves out can take either value. z3 is only called
       when the reduced Cnf is neither TRUE nor FALSE.

    Raises:
       ImportError: if z3 is needed but is not installed. The message says how to
          install it.
       RuntimeError: if z3 answers ``unknown`` instead of ``sat`` or ``unsat``.

    """
    cnf_reduced: Cnf | bool = _reduce_or_decide(cnf_instance)
    if isinstance(cnf_reduced, bool):
        return cnf_reduced

    try:
        import z3
    except ImportError as error:
        raise ImportError(Z3_MISSING_MESSAGE) from error

    solver: z3.Solver = z3.Solver()
    # z3 parses DIMACS in C++, which is much faster than building each Clause as a
    # Python z3 expression. Its parser names Variable ``v`` ``k!v`` in the model.
    solver.from_string(_reduced_cnf_to_dimacs(cnf_reduced))
    result: z3.CheckSatResult = solver.check()
    if result == z3.unsat:
        return False
    if result != z3.sat:
        raise RuntimeError(f'z3 could not decide the Cnf: {solver.reason_unknown()}')
    model: z3.ModelRef = solver.model()
    # z3 leaves out Variables whose value does not matter, so they are left out here too.
    values: dict[int, bool] = {
        int(decl.name().removeprefix('k!')): z3.is_true(model[decl]) for decl in model.decls()
    }
    return {variable(var): Bool.TRUE if values[var] else Bool.FALSE for var in sorted(values)}


if __name__ == '__main__':  # pragma: no cover
    logger.info('We have several different sat-solvers implemented here.')
    logger.info(">>> cnf_bruteforce_satcheck(cnf([[1, 2], [-1, 2], [1, -2]]))")
    logger.success(cnf_bruteforce_satcheck(cnf([[1, 2], [-1, 2], [1, -2]])))
    logger.info('\n')
    logger.info('An example which is unsatisfiable:')
    logger.info(">>> cnf_pysat_satcheck(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]]))")
    logger.success(cnf_pysat_satcheck(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]])))
