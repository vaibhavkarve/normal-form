"""Hypothesis strategies that generate Cnfs with a known answer, for testing SAT code.

Code that solves, encodes or relies on SAT needs random inputs whose answer is known
in advance. These [Hypothesis](https://hypothesis.readthedocs.io) strategies give them:

* `satisfiable_cnfs` plants a random truth-assignment first, then builds Clauses that
  it satisfies, so the Cnf is satisfiable by construction. Shrinking keeps it so.
* `unsatisfiable_cnfs` draws from small families of Cnfs known to be unsatisfiable,
  renames and flips their Variables at random, and pads them with random Clauses.
  Adding Clauses keeps a Cnf unsatisfiable.
* `cnfs` draws plain random k-CNFs, with no known answer, for differential testing
  of two solvers, or of a solver against `normal_form.oracle`.

Each strategy draws a `Formula`, which holds the `Cnf` together with its Clauses as
plain integers in the DIMACS style that most solvers take, and what is known about it.

```python
from hypothesis import given
from normal_form import oracle, strategies as nfst

@given(nfst.satisfiable_cnfs(max_vars=12, max_clauses=40))
def test_my_solver_finds_a_model(f: nfst.Formula) -> None:
    model = my_solver.solve(f.clauses)
    assert oracle.is_model(f.cnf, model)

@given(nfst.unsatisfiable_cnfs(max_vars=8))
def test_my_solver_says_unsat(f: nfst.Formula) -> None:
    assert my_solver.solve(f.clauses) is None
```

The planted-solution idea, and the push to ship it as a library, come from David
MacIver's post on
[testing SAT solvers](https://drmaciver.com/2026/06/do-you-wanna-test-a-sat-solver-it-doesnt-have-to-be-a-sat-solver/#fnref-9).

Hypothesis is an optional dependency: install it with
``pip install "normal-form[hypothesis]"``.
"""

import itertools as it
from collections.abc import Callable, Collection, Sequence
from typing import Final, Literal, NamedTuple, TypeAlias

try:
    from hypothesis import strategies as st
    from hypothesis.errors import InvalidArgument
except ImportError as error:
    raise ImportError(
        'normal_form.strategies needs Hypothesis: pip install "normal-form[hypothesis]"'
    ) from error

from normal_form.cnf import Bool, Cnf, cnf, int_repr

DimacsClauses: TypeAlias = tuple[tuple[int, ...], ...]
"""Clauses as tuples of nonzero integers: ``v`` for Variable ``v``, ``-v`` for its negation."""

UnsatFamily: TypeAlias = Literal["complementary_units", "pigeonhole", "full_tree"]
"""The families of unsatisfiable Cnfs that `unsatisfiable_cnfs` draws from.

* ``"complementary_units"``: the two Clauses :math:`(v) \\wedge (\\neg v)`.
* ``"pigeonhole"``: the pigeonhole principle PHP(:math:`m+1`, :math:`m`), which says
  that :math:`m+1` pigeons fit in :math:`m` holes with no two in the same hole. It has
  :math:`m(m+1)` Variables, for :math:`m` from 1 to 3.
* ``"full_tree"``: all :math:`2^k` Clauses that hold each of :math:`k` Variables once,
  for :math:`k` from 1 to 5. Each assignment falsifies exactly one of them, and their
  resolution refutation is a full binary tree.
"""

UNSAT_FAMILIES: Final[tuple[UnsatFamily, ...]] = (
    "complementary_units",
    "pigeonhole",
    "full_tree",
)
"""Every `UnsatFamily`, the default of `unsatisfiable_cnfs`."""

MAX_HOLES: Final[int] = 3
"""The most holes in a pigeonhole Cnf (PHP(4, 3) has 12 Variables and 22 Clauses)."""

MAX_FULL_TREE_VARIABLES: Final[int] = 5
"""The most Variables in a ``"full_tree"`` Cnf (which then has 32 Clauses)."""


class Formula(NamedTuple):
    """A generated Cnf and what is known about it.

    Attributes:
       cnf: the Cnf.
       clauses: the Cnf's Clauses as DIMACS-style integers, in the fixed order of
          `cnf.int_repr`. They never hold the TRUE or FALSE Lits.
       num_vars: every Variable of the Cnf is between 1 and ``num_vars``.
       satisfiable: ``True`` or ``False`` if the answer is known, otherwise ``None``.
       model: for a Cnf from `satisfiable_cnfs`, the planted truth-assignment, which
          satisfies it: one integer per Variable from 1 to ``num_vars``, ``v`` if it is
          TRUE and ``-v`` if it is FALSE. Otherwise ``None``.
    """

    cnf: Cnf
    clauses: DimacsClauses
    num_vars: int
    satisfiable: bool | None
    model: tuple[int, ...] | None = None


def dimacs_clauses(cnf_instance: Cnf) -> DimacsClauses:
    """Return a Cnf's Clauses as tuples of integers, for passing to a solver.

    Args:
       cnf_instance: a Cnf with no TRUE or FALSE Lits.

    Return:
       The Clauses in the fixed order of `cnf.int_repr`: each Clause's integers sorted,
       and the Clauses sorted.

    Raises:
       ValueError: if the Cnf holds TRUE or FALSE, which DIMACS can't express.
    """
    rows: list[tuple[int, ...]] = []
    for row in int_repr(cnf_instance):
        ints: list[int] = []
        for literal in row:
            if isinstance(literal, Bool):
                raise ValueError(
                    "DIMACS Clauses can't hold TRUE or FALSE; tauto_reduce first."
                )
            ints.append(literal)
        rows.append(tuple(ints))
    return tuple(rows)


def _formula(
    clauses: Collection[Sequence[int]],
    num_vars: int,
    *,
    satisfiable: bool | None,
    model: tuple[int, ...] | None = None,
) -> Formula:
    """Build a Formula from integer Clauses.

    Args:
       clauses: the Clauses, as sequences of nonzero integers.
       num_vars: the largest Variable the Clauses may hold.
       satisfiable: what is known about the answer.
       model: the planted model, if there is one.

    Return:
       The Formula.
    """
    cnf_instance: Cnf = cnf(clauses)
    return Formula(cnf_instance, dimacs_clauses(cnf_instance), num_vars, satisfiable, model)


# Checking Arguments
# ==================
def _check_range(name: str, low: int, high: int, floor: int) -> None:
    """Check that ``floor <= low <= high``.

    Args:
       name: the name of the bounds, for the error message (``"vars"`` for
          ``min_vars`` and ``max_vars``).
       low: the lower bound.
       high: the upper bound.
       floor: the smallest allowed lower bound.

    Raises:
       InvalidArgument: if the bounds are out of order or ``low < floor``.
    """
    if low < floor:
        raise InvalidArgument(f"min_{name}={low} must be at least {floor}.")
    if high < low:
        raise InvalidArgument(f"max_{name}={high} must be at least min_{name}={low}.")


def _check_sizes(
    min_vars: int,
    max_vars: int,
    min_clauses: int,
    max_clauses: int,
    min_clause_size: int,
    max_clause_size: int,
) -> None:
    """Check the size arguments of `cnfs` and `satisfiable_cnfs`.

    Args:
       min_vars: the fewest Variables.
       max_vars: the most Variables.
       min_clauses: the fewest Clauses.
       max_clauses: the most Clauses.
       min_clause_size: the fewest Lits in a Clause.
       max_clause_size: the most Lits in a Clause.

    Raises:
       InvalidArgument: if any bounds are out of order, or a Clause of
          ``min_clause_size`` distinct Variables can't fit in ``max_vars`` Variables.
    """
    _check_range("vars", min_vars, max_vars, 1)
    _check_range("clauses", min_clauses, max_clauses, 1)
    _check_range("clause_size", min_clause_size, max_clause_size, 1)
    if max_vars < min_clause_size:
        raise InvalidArgument(
            f"max_vars={max_vars} is too few for a Clause of min_clause_size="
            f"{min_clause_size} distinct Variables."
        )


# Random Clauses
# ==============
def _clause_strategy(
    num_vars: int, min_size: int, max_size: int, polarity: Callable[[int], int]
) -> st.SearchStrategy[tuple[int, ...]]:
    """Clauses of distinct Variables from 1 to ``num_vars``.

    Args:
       num_vars: the largest Variable.
       min_size: the fewest Lits in a Clause.
       max_size: the most Lits in a Clause (capped at ``num_vars``).
       polarity: given a drawn Lit, the Lit to use instead, with the same Variable.
          `satisfiable_cnfs` uses it to make one Lit agree with its planted model.

    Return:
       A strategy for one Clause, as a tuple of nonzero integers.
    """

    @st.composite
    def clauses(draw: st.DrawFn) -> tuple[int, ...]:
        variables: list[int] = draw(
            st.lists(
                st.integers(1, num_vars),
                min_size=min_size,
                max_size=min(max_size, num_vars),
                unique=True,
            )
        )
        signs: list[bool] = draw(
            st.lists(st.booleans(), min_size=len(variables), max_size=len(variables))
        )
        witness: int = draw(st.integers(0, len(variables) - 1))
        lits: list[int] = [
            var if sign else -var for var, sign in zip(variables, signs, strict=True)
        ]
        lits[witness] = polarity(lits[witness])
        return tuple(lits)

    return clauses()


def _keep_sign(literal: int) -> int:
    """Keep a drawn Lit as it is.

    Args:
       literal: the drawn Lit.

    Return:
       ``literal``.
    """
    return literal


def _clause_lists(
    clause: st.SearchStrategy[tuple[int, ...]], min_clauses: int, max_clauses: int
) -> st.SearchStrategy[list[tuple[int, ...]]]:
    """Lists of distinct Clauses.

    Args:
       clause: the strategy for one Clause.
       min_clauses: the fewest Clauses.
       max_clauses: the most Clauses.

    Return:
       A strategy for lists of Clauses, no two with the same Lits.
    """
    return st.lists(clause, min_size=min_clauses, max_size=max_clauses, unique_by=frozenset)


# Public Strategies
# =================
def cnfs(
    *,
    min_vars: int = 1,
    max_vars: int = 10,
    min_clauses: int = 1,
    max_clauses: int = 20,
    min_clause_size: int = 1,
    max_clause_size: int = 3,
) -> st.SearchStrategy[Formula]:
    """Random Cnfs, with no known answer, for differential testing.

    Each Clause holds distinct Variables, so it is never a tautology, and no two
    Clauses have the same Lits.

    Args:
       min_vars: the fewest Variables that the Clauses are drawn over.
       max_vars: the most Variables that the Clauses are drawn over.
       min_clauses: the fewest Clauses. There must be enough Variables for this many
          distinct Clauses.
       max_clauses: the most Clauses.
       min_clause_size: the fewest Lits in a Clause.
       max_clause_size: the most Lits in a Clause (``3`` gives 3-CNFs).

    Return:
       A strategy for Formulas with ``satisfiable=None``.

    Raises:
       InvalidArgument: if the bounds are out of order, below 1, or
          ``max_vars < min_clause_size``.
    """
    _check_sizes(
        min_vars, max_vars, min_clauses, max_clauses, min_clause_size, max_clause_size
    )

    @st.composite
    def formulas(draw: st.DrawFn) -> Formula:
        num_vars: int = draw(st.integers(max(min_vars, min_clause_size), max_vars))
        clause: st.SearchStrategy[tuple[int, ...]] = _clause_strategy(
            num_vars, min_clause_size, max_clause_size, _keep_sign
        )
        rows: list[tuple[int, ...]] = draw(_clause_lists(clause, min_clauses, max_clauses))
        return _formula(rows, num_vars, satisfiable=None)

    return formulas()


def satisfiable_cnfs(
    *,
    min_vars: int = 1,
    max_vars: int = 10,
    min_clauses: int = 1,
    max_clauses: int = 20,
    min_clause_size: int = 1,
    max_clause_size: int = 3,
) -> st.SearchStrategy[Formula]:
    """Random Cnfs that are satisfiable by construction.

    First draw a truth-assignment of Variables 1 to ``num_vars`` (the planted model).
    Then draw each Clause as `cnfs` does, and set the sign of one of its Lits to agree
    with the planted model, so the model satisfies every Clause. Shrinking only changes
    the drawn choices, so a shrunk Cnf is satisfiable too.

    Args:
       min_vars: the fewest Variables that the Clauses are drawn over.
       max_vars: the most Variables that the Clauses are drawn over.
       min_clauses: the fewest Clauses. There must be enough Variables for this many
          distinct Clauses.
       max_clauses: the most Clauses.
       min_clause_size: the fewest Lits in a Clause.
       max_clause_size: the most Lits in a Clause.

    Return:
       A strategy for Formulas with ``satisfiable=True`` and the planted ``model``.

    Raises:
       InvalidArgument: if the bounds are out of order, below 1, or
          ``max_vars < min_clause_size``.
    """
    _check_sizes(
        min_vars, max_vars, min_clauses, max_clauses, min_clause_size, max_clause_size
    )

    @st.composite
    def formulas(draw: st.DrawFn) -> Formula:
        num_vars: int = draw(st.integers(max(min_vars, min_clause_size), max_vars))
        planted: list[bool] = draw(
            st.lists(st.booleans(), min_size=num_vars, max_size=num_vars)
        )

        def agree(literal: int) -> int:
            return abs(literal) if planted[abs(literal) - 1] else -abs(literal)

        clause: st.SearchStrategy[tuple[int, ...]] = _clause_strategy(
            num_vars, min_clause_size, max_clause_size, agree
        )
        rows: list[tuple[int, ...]] = draw(_clause_lists(clause, min_clauses, max_clauses))
        model: tuple[int, ...] = tuple(
            var if value else -var for var, value in enumerate(planted, start=1)
        )
        return _formula(rows, num_vars, satisfiable=True, model=model)

    return formulas()


# Unsatisfiable Families
# ======================
def complementary_units() -> list[list[int]]:
    r"""Return the unsatisfiable Cnf :math:`(1) \wedge (\neg 1)` as integer Clauses.

    Return:
       ``[[1], [-1]]``.
    """
    return [[1], [-1]]


def pigeonhole(holes: int) -> list[list[int]]:
    r"""Return the pigeonhole principle PHP(``holes + 1``, ``holes``) as integer Clauses.

    Variable :math:`p \cdot h + j + 1` says that pigeon :math:`p` sits in hole
    :math:`j`. Each pigeon sits in some hole, and no two pigeons share a hole, which is
    impossible with more pigeons than holes.

    Args:
       holes: the number of holes, at least 1.

    Return:
       The Clauses, over Variables 1 to ``holes * (holes + 1)``.
    """

    def sits(pigeon: int, hole: int) -> int:
        return pigeon * holes + hole + 1

    pigeons: range = range(holes + 1)
    somewhere: list[list[int]] = [[sits(p, j) for j in range(holes)] for p in pigeons]
    apart: list[list[int]] = [
        [-sits(p, j), -sits(q, j)]
        for j in range(holes)
        for p in pigeons
        for q in pigeons
        if p < q
    ]
    return somewhere + apart


def full_tree(count: int) -> list[list[int]]:
    """Return all :math:`2^k` Clauses that hold each of Variables 1 to ``count`` once.

    Args:
       count: the number of Variables :math:`k`, at least 1.

    Return:
       The Clauses. Each truth-assignment falsifies exactly one.
    """
    signs: list[list[int]] = [[1, -1]] * count
    return [
        [sign * var for var, sign in enumerate(choice, start=1)]
        for choice in it.product(*signs)
    ]


_FAMILY_SIZES: Final[dict[UnsatFamily, Callable[[int], list[int]]]] = {
    "complementary_units": lambda _max_vars: [1],
    "pigeonhole": lambda max_vars: [
        holes for holes in range(1, MAX_HOLES + 1) if holes * (holes + 1) <= max_vars
    ],
    "full_tree": lambda max_vars: list(range(1, min(max_vars, MAX_FULL_TREE_VARIABLES) + 1)),
}
"""For each family, the sizes of its Cnfs (holes, or Variables) that fit in ``max_vars``."""

_FAMILY_CLAUSES: Final[dict[UnsatFamily, Callable[[int], list[list[int]]]]] = {
    "complementary_units": lambda _size: complementary_units(),
    "pigeonhole": pigeonhole,
    "full_tree": full_tree,
}
"""For each family, its Cnf of a given size, as integer Clauses."""


def unsatisfiable_cnfs(
    *,
    max_vars: int = 8,
    families: Collection[UnsatFamily] = UNSAT_FAMILIES,
    max_extra_clauses: int = 5,
    max_clause_size: int = 3,
) -> st.SearchStrategy[Formula]:
    """Cnfs that are unsatisfiable by construction.

    Draw a Cnf from one of ``families`` that fits in ``max_vars`` Variables. Then give
    its Variables new names from 1 to ``max_vars``, negate the Lits of some Variables,
    and add up to ``max_extra_clauses`` random Clauses. None of these changes make an
    unsatisfiable Cnf satisfiable.

    Args:
       max_vars: the largest Variable.
       families: the families to draw from (see `UnsatFamily`).
       max_extra_clauses: the most random Clauses to add.
       max_clause_size: the most Lits in each added Clause.

    Return:
       A strategy for Formulas with ``satisfiable=False`` and ``num_vars=max_vars``.

    Raises:
       InvalidArgument: if ``max_vars``, ``max_clause_size`` or the number of
          ``families`` is below 1, ``max_extra_clauses`` is negative, a family is
          unknown, or no family has a Cnf that fits in ``max_vars`` Variables (only
          ``"pigeonhole"`` needs more than one Variable).
    """
    _check_range("vars", 1, max_vars, 1)
    _check_range("clause_size", 1, max_clause_size, 1)
    if max_extra_clauses < 0:
        raise InvalidArgument(f"max_extra_clauses={max_extra_clauses} must be at least 0.")
    unknown: set[UnsatFamily] = set(families) - set(UNSAT_FAMILIES)
    if unknown:
        raise InvalidArgument(f"Unknown families {sorted(unknown)}; use {UNSAT_FAMILIES}.")
    choices: list[tuple[UnsatFamily, int]] = [
        (family, size)
        for family in UNSAT_FAMILIES
        if family in families
        for size in _FAMILY_SIZES[family](max_vars)
    ]
    if not choices:
        raise InvalidArgument(
            f"No Cnf of the families {sorted(families)} fits in {max_vars} Variables."
        )

    @st.composite
    def formulas(draw: st.DrawFn) -> Formula:
        family: UnsatFamily
        size: int
        family, size = draw(st.sampled_from(choices))
        names: list[int] = draw(st.permutations(range(1, max_vars + 1)))
        flips: list[bool] = draw(st.lists(st.booleans(), min_size=max_vars, max_size=max_vars))

        def rename(literal: int) -> int:
            var: int = names[abs(literal) - 1]
            return -var if (literal < 0) != flips[var - 1] else var

        base: list[list[int]] = [
            list(map(rename, row)) for row in _FAMILY_CLAUSES[family](size)
        ]
        clause: st.SearchStrategy[tuple[int, ...]] = _clause_strategy(
            max_vars, 1, max_clause_size, _keep_sign
        )
        extra: list[tuple[int, ...]] = draw(st.lists(clause, max_size=max_extra_clauses))
        return _formula([*base, *extra], max_vars, satisfiable=False)

    return formulas()
