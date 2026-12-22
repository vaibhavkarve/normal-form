"""Explain a transformation step by step, to show why its result came out as it did.

``explain(function, *args)`` calls ``function(*args)`` and returns its result together with
the steps that led to it. Print the `Explanation` to read them, or evaluate it in a Jupyter
notebook to see them as typeset mathematics.

These functions have steps to show:

   - `prop.cnf_or_cnf` and `prop.neg_cnf` give a `Line` for each line of the derivation.
   - `cnf.tautologically_reduce_cnf` and `cnf_simplify.reduce_cnf` (and the functions that
     it is made of) give an `Equation` for each clause removed, shortened or merged.
   - `sat.cnf_bruteforce_satcheck` gives a `Trial` for each assignment it tries.

A function that calls one of these shows its steps too. For example, every sat-check
starts with a tautological reduction, so its explanation starts with those steps.

Variables 1 to 26 are shown as the letters a to z, and Variable 27 onwards as x₂₇, x₂₈ and so
on. The order of the steps, and of the literals and clauses in them, depends only on the
input. Nothing is recorded outside of `explain`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from contextvars import ContextVar, Token
from enum import Enum
from typing import TYPE_CHECKING, Generic, NamedTuple, ParamSpec, TypeAlias, TypeVar

if TYPE_CHECKING:
    # `cnf` imports this module, so it can only be imported back for type checking.
    from normal_form.cnf import Bool, Clause, Cnf, Lit, Variable


class Rule(Enum):
    """The reasons that a step can give. Each value is the text shown next to the step."""

    DE_MORGAN = "De Morgan"
    NEGATE_LITERALS = "negate literals"
    DISTRIBUTE = "distribute"
    COMBINE_LITERALS = "combine literals"
    ALWAYS_TRUE = "always true"
    DROP_FALSE_LITERAL = "drop false literal"
    FALSE_CLAUSE = "false clause"
    SUBSUMPTION = "subsumption"
    MERGE = "merge"


# Notation
# ========


class _Notation(NamedTuple):
    """The symbols to write formulas with."""

    conjunction: str
    disjunction: str
    negation: str
    true: str
    false: str
    separator: str
    subscript: Callable[[int], str]
    words: Callable[[str], str]


_SUBSCRIPT_DIGITS: dict[int, int] = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")

_UNICODE: _Notation = _Notation(
    conjunction=" ∧ ",
    disjunction=" ∨ ",
    negation="¬",
    true="⊤",
    false="⊥",
    separator=", ",
    subscript=lambda number: str(number).translate(_SUBSCRIPT_DIGITS),
    words=str,
)
_LATEX: _Notation = _Notation(
    conjunction=r" \wedge ",
    disjunction=r" \vee ",
    negation=r"\neg ",
    true=r"\top",
    false=r"\bot",
    separator=r",\ ",
    subscript=lambda number: f"_{{{number}}}",
    words=lambda text: rf"\text{{{text}}}",
)

# Reasons are lined up in a column, unless the formulas are longer than this.
_MAX_FORMULA_WIDTH: int = 60


def _show_variable(number: int, notation: _Notation) -> str:
    """Show a Variable as a letter, or as x with a subscript if the letters run out."""
    return (
        "abcdefghijklmnopqrstuvwxyz"[number - 1]
        if number <= 26
        else (f"x{notation.subscript(number)}")
    )


def _show_literal(literal: Lit, notation: _Notation) -> str:
    """Show a Lit: a Variable, its negation, or a constant."""
    if not isinstance(literal, int):
        return _show_bool(literal, notation)
    sign: str = notation.negation if literal < 0 else ""
    return sign + _show_variable(abs(literal), notation)


def _show_bool(boolean: Bool, notation: _Notation) -> str:
    """Show a Bool as a constant."""
    return notation.true if boolean.name == "TRUE" else notation.false


def _literal_order(literal: Lit) -> tuple[int, bool]:
    """Sort key for Lits: constants first, then by Variable, with ``a`` before ``¬a``."""
    if isinstance(literal, int):
        return abs(literal), literal < 0
    return 0, literal.name == "TRUE"


def clause_order(clause_instance: Clause) -> list[tuple[int, bool]]:
    """Sort key for the order in which traces show Clauses.

    Unlike `cnf.sorted_values`, it puts a Variable next to its negation, as people do.

    Args:
       clause_instance: the Clause to sort by.

    Return:
       The Variable and sign of each Lit, sorted.
    """
    return sorted(map(_literal_order, clause_instance))


def _show_clause(clause_instance: Clause, notation: _Notation) -> str:
    """Show a Clause as a disjunction, without parentheses around it."""
    return notation.disjunction.join(
        _show_literal(literal, notation)
        for literal in sorted(clause_instance, key=_literal_order)
    )


def _show_clauses(clauses: Iterable[Clause], notation: _Notation) -> str:
    """Show a conjunction of Clauses in the given order, without parentheses around it."""
    shown: list[Clause] = list(clauses)
    return notation.conjunction.join(
        _parenthesise(_show_clause(clause_instance, notation))
        if len(shown) > 1 and len(clause_instance) > 1
        else _show_clause(clause_instance, notation)
        for clause_instance in shown
    )


def _parenthesise(formula: str) -> str:
    """Put parentheses around a formula."""
    return f"({formula})"


# Records
# =======


class Line(NamedTuple):
    """One line of a derivation: a disjunction of Cnfs, or of negated Cnfs.

    Each line is logically equivalent to the line before it.

    Attributes:
       terms: the Cnfs that the line joins with "or".
       negated: whether every one of the ``terms`` is negated.
       rule: why the line follows from the one before, or ``None`` for the first line.
    """

    terms: tuple[Cnf, ...]
    negated: bool = False
    rule: Rule | None = None

    def formula(self, notation: _Notation = _UNICODE) -> str:
        """Show the formula on this line, without the rule."""
        return notation.disjunction.join(
            self._show_term(term, notation) for term in self.terms
        )

    def _show_term(self, term: Cnf, notation: _Notation) -> str:
        """Show one term, with parentheses if the formula would be ambiguous without."""
        shown: str = _show_clauses(sorted(term, key=clause_order), notation)
        if self.negated:
            compound: bool = len(term) > 1 or any(len(clause) > 1 for clause in term)
            return notation.negation + (_parenthesise(shown) if compound else shown)
        return _parenthesise(shown) if len(term) > 1 and len(self.terms) > 1 else shown

    def columns(self, notation: _Notation = _UNICODE) -> tuple[str, str]:
        """The formula, and the rule that gives it (empty for the first line)."""
        if self.rule is None:
            return self.formula(notation), ""
        return f"= {self.formula(notation)}", notation.words(self.rule.value)

    def __str__(self) -> str:
        """Show the line with Unicode symbols."""
        return _aligned([self])

    @property
    def latex(self) -> str:
        """The line as LaTeX, for math mode."""
        return _latex_row(self)


class Equation(NamedTuple):
    """Some clauses of a Cnf, and the equivalent clauses that replace them.

    Attributes:
       before: the clauses that are replaced, joined with "and".
       after: the clause that replaces them. If it is ``TRUE``, then nothing is left of
          them, since ``TRUE`` adds nothing to a Cnf.
       rule: why the two sides are equivalent.
    """

    before: tuple[Clause, ...]
    after: Clause
    rule: Rule

    def columns(self, notation: _Notation = _UNICODE) -> tuple[str, str]:
        """The equation, and the rule that it follows from."""
        before: str = _show_clauses(self.before, notation)
        return (
            f"{before} = {_show_clause(self.after, notation)}",
            notation.words(self.rule.value),
        )

    def __str__(self) -> str:
        """Show the equation with Unicode symbols."""
        return _aligned([self])

    @property
    def latex(self) -> str:
        """The equation as LaTeX, for math mode."""
        return _latex_row(self)


class Trial(NamedTuple):
    """One assignment that a brute-force search tried.

    Attributes:
       assignment: the value of each Variable.
       falsified: the first clause found to be false, or ``None`` if the assignment
          satisfies every clause.
    """

    assignment: Mapping[Variable, Bool]
    falsified: Clause | None

    def columns(self, notation: _Notation = _UNICODE) -> tuple[str, str]:
        """The assignment, and what it does to the clauses."""
        values: str = notation.separator.join(
            f"{_show_variable(variable, notation)} = {_show_bool(boolean, notation)}"
            for variable, boolean in self.assignment.items()
        )
        if self.falsified is None:
            return values, notation.words("satisfies every clause")
        return values, notation.words("falsifies ") + _show_clause(self.falsified, notation)

    def __str__(self) -> str:
        """Show the trial with Unicode symbols."""
        return _aligned([self])

    @property
    def latex(self) -> str:
        """The trial as LaTeX, for math mode."""
        return _latex_row(self)


Step: TypeAlias = Line | Equation | Trial
"""The record of one step."""


def _aligned(steps: Iterable[Step]) -> str:
    """Show steps one per line, with the reasons lined up in a column.

    Args:
       steps: the steps to show.

    Return:
       The lines, joined. A formula that is too wide pushes only its own reason to the right.
    """
    rows: list[tuple[str, str]] = [step.columns() for step in steps]
    width: int = max(
        (len(formula) for formula, _ in rows if len(formula) <= _MAX_FORMULA_WIDTH), default=0
    )
    return "\n".join(f"{formula:<{width}}  {reason}".rstrip() for formula, reason in rows)


def _latex_row(step: Step) -> str:
    """Show one step as LaTeX, with its reason after a space."""
    formula: str
    reason: str
    formula, reason = step.columns(_LATEX)
    return rf"{formula} \quad {reason}" if reason else formula


# Explaining
# ==========

_P = ParamSpec("_P")
_R = TypeVar("_R")

# The list that `explain` is collecting steps in, or None outside of `explain`.
_LOG: ContextVar[list[Step] | None] = ContextVar("normal_form_trace", default=None)


class Explanation(NamedTuple, Generic[_R]):
    """The result of a function call, and the steps that led to it.

    Attributes:
       result: what the function returned.
       steps: the steps, in order. Empty if there was nothing to do, or if the function
          has no steps to show.
    """

    result: _R
    steps: tuple[Step, ...]

    def _conclusion(self, notation: _Notation) -> str:
        """Show the result, if it is a Cnf that the last step doesn't show already."""
        from normal_form.cnf import Cnf  # Imported here because `cnf` imports this module.

        if not isinstance(self.result, Cnf):
            return ""
        if self.steps and isinstance(self.steps[-1], Line):
            return ""
        return _show_clauses(sorted(self.result, key=clause_order), notation)

    def __str__(self) -> str:
        """Show each step on a line of its own, then the result if it is another Cnf."""
        conclusion: str = self._conclusion(_UNICODE)
        shown: list[str] = [_aligned(self.steps)] if self.steps else []
        return "\n".join([*shown, f"Result: {conclusion}"] if conclusion else shown)

    @property
    def latex(self) -> str:
        """The explanation as a LaTeX ``aligned`` environment, for math mode."""
        rows: list[str] = [
            f"& {formula} && {reason}".rstrip(" &")
            for formula, reason in (step.columns(_LATEX) for step in self.steps)
        ]
        conclusion: str = self._conclusion(_LATEX)
        if conclusion:
            rows.append(rf"& \text{{Result: }} {conclusion}")
        return "\n".join([r"\begin{aligned}", " \\\\\n".join(rows), r"\end{aligned}"])

    def _repr_latex_(self) -> str:
        """Let Jupyter typeset the explanation."""
        return f"$$\n{self.latex}\n$$"


def explain(
    function: Callable[_P, _R], /, *args: _P.args, **kwargs: _P.kwargs
) -> Explanation[_R]:
    """Call a function, and keep the steps it takes as well as its result.

    Args:
       function: the function to call, such as `prop.neg_cnf`. It can be a function of
          your own that calls the functions listed at the top of this module.
       *args: the arguments to call it with.
       **kwargs: the keyword arguments to call it with.

    Return:
       The result of ``function(*args, **kwargs)`` and the steps that led to it.
    """
    log: list[Step] = []
    token: Token[list[Step] | None] = _LOG.set(log)
    try:
        result: _R = function(*args, **kwargs)
    finally:
        _LOG.reset(token)
    return Explanation(result, tuple(log))


# Recording
# =========


def current_log() -> list[Step] | None:
    """Return the list that `explain` is collecting steps in.

    The functions that have steps to show call this, and add their steps to the list.

    Return:
       The list, or ``None`` outside of `explain`.
    """
    return _LOG.get()


def derivation(lines: Iterable[Line]) -> Iterator[Line]:
    """Drop each line that would look the same as the line before it.

    For example, distributing in ``a ∨ b`` turns two unit clauses into one clause, but it
    is still written ``a ∨ b``.

    Args:
       lines: the lines of a derivation, in order.

    Return:
       The lines whose formula differs from that of the line before.
    """
    previous: str = ""
    for line in lines:
        formula: str = line.formula()
        if formula != previous:
            yield line
        previous = formula


def subsumption_steps(clauses: Iterable[Clause], kept: Iterable[Clause]) -> Iterator[Equation]:
    """Explain why each Clause that was not kept is redundant.

    Args:
       clauses: the Clauses before the subsumed ones were dropped.
       kept: the Clauses that are left. Each dropped Clause has a subset among them.

    Return:
       One step for each dropped Clause, with the first kept Clause that subsumes it.
    """
    kept_in_order: list[Clause] = sorted(kept, key=clause_order)
    for dropped in sorted(set(clauses).difference(kept_in_order), key=clause_order):
        subsumer: Clause = next(clause for clause in kept_in_order if clause <= dropped)
        yield Equation((subsumer, dropped), subsumer, Rule.SUBSUMPTION)


def false_clause_steps(false_clause: Clause, others: Iterable[Clause]) -> Iterator[Equation]:
    """Explain why a ``FALSE`` Clause makes the whole Cnf ``FALSE``.

    Args:
       false_clause: the ``FALSE`` Clause.
       others: the other Clauses of the Cnf.

    Return:
       One step that drops all the ``others``, or none if there are no others.
    """
    dropped: list[Clause] = sorted(others, key=clause_order)
    if dropped:
        yield Equation((false_clause, *dropped), false_clause, Rule.FALSE_CLAUSE)
