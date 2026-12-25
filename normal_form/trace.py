"""Print the steps of a transformation, to show why its result came out as it did.

These functions take a keyword argument ``steps``:

   - `prop.cnf_or_cnf` and `prop.neg_cnf` print each line of the derivation.
     With ``smallest=True``, `prop.neg_cnf` prints the truth table and the prime implicates.
   - `cnf.tauto_reduce`, `cnf_simplify.reduce_cnf` and the functions they are made of print
     an equation for each clause that is removed, shortened or merged.
   - `sat.cnf_bruteforce_satcheck` prints each assignment that it tries.

``steps=True`` prints Unicode text. ``steps="latex"`` or ``steps="LaTeX"`` prints an
``aligned`` environment, for use in LaTeX's math mode. The default, ``steps=False``, prints
nothing. The function returns the same result in every case.

Variables 1 to 26 are shown as the letters a to z, and Variable 27 onwards as x₂₇, x₂₈ and so
on. The order of the steps, and of the literals and clauses in them, depends only on the
input.

The rest of this module is what those functions use to record and print their steps.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from enum import Enum
from typing import TYPE_CHECKING, Literal, NamedTuple, TypeAlias

if TYPE_CHECKING:
    # `cnf` imports this module, so it can only be imported back for type checking.
    from normal_form.cnf import Bool, Clause, Cnf, Lit, Variable


Steps: TypeAlias = bool | Literal["latex", "LaTeX"]
"""What the ``steps`` argument accepts."""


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
    TRUTH_TABLE = "truth table"
    PRIME_IMPLICATES = "prime implicates"
    FEWEST_CLAUSES = "fewest clauses"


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


# The widest row of a formula in a notebook, counted in Unicode characters, and the most Lits
# that a notebook shows as math. MathJax takes seconds to typeset a much longer formula.
_MAX_ROW_WIDTH: int = 80
_MAX_NOTEBOOK_LITS: int = 200


def latex_clause(clause_instance: Clause) -> str:
    r"""Show a Clause as LaTeX, without parentheses or dollar signs around it.

    Args:
       clause_instance: the Clause to show.

    Return:
       The LaTeX code, such as ``a \vee \neg b``.
    """
    return _show_clause(clause_instance, _LATEX)


def latex_variable(number: int) -> str:
    """Show a Variable as LaTeX, without dollar signs around it.

    Args:
       number: the Variable.

    Return:
       The LaTeX code: a letter, or ``x`` with a subscript if the letters run out.
    """
    return _show_variable(number, _LATEX)


def notebook_latex(clauses: Iterable[Clause]) -> str | None:
    """Show a conjunction of Clauses as LaTeX for a notebook, in rows that fit the page.

    Args:
       clauses: the Clauses to show.

    Return:
       LaTeX code between dollar signs. ``None`` if there is nothing to show or the formula
       is too long to typeset, which makes a notebook show the ``repr`` instead.
    """
    shown: list[Clause] = sorted(clauses, key=clause_order)
    if not 0 < sum(map(len, shown)) <= _MAX_NOTEBOOK_LITS:
        return None
    rows: list[list[str]] = [[]]
    width: int = 0
    for clause_instance in shown:
        added: int = len(_show_clause(clause_instance, _UNICODE)) + 5
        if rows[-1] and width + added > _MAX_ROW_WIDTH:
            rows.append([])
            width = 0
        width += added
        formula: str = latex_clause(clause_instance)
        needs_parentheses: bool = len(shown) > 1 and len(clause_instance) > 1
        rows[-1].append(_parenthesise(formula) if needs_parentheses else formula)
    lines: list[str] = [_LATEX.conjunction.join(row) for row in rows]
    if len(lines) == 1:
        return f"${lines[0]}$"
    body: str = " \\wedge \\\\\n".join(f"& {line}" for line in lines)
    return f"$\\begin{{aligned}}\n{body}\n\\end{{aligned}}$"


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


Step: TypeAlias = Line | Equation | Trial
"""The record of one step."""

Log: TypeAlias = list[Step] | None
"""The steps recorded so far, or ``None`` if they were not asked for."""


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


def _latex_aligned(steps: Iterable[Step]) -> list[str]:
    """Show each step as a row of a LaTeX ``aligned`` environment, without line breaks."""
    return [
        f"& {formula} && {reason}" if reason else f"& {formula}"
        for formula, reason in (step.columns(_LATEX) for step in steps)
    ]


# Recording
# =========


def new_log(steps: Steps) -> Log:
    """Start a log, if steps were asked for.

    Args:
       steps: the ``steps`` argument that the user passed.

    Return:
       An empty list, or ``None`` if ``steps`` is ``False``.

    Raises:
       ValueError: if ``steps`` is not one of the values of `Steps`.
    """
    if steps not in (False, True, "latex", "LaTeX"):
        raise ValueError(f'steps must be True, False, "latex" or "LaTeX", got {steps!r}.')
    return [] if steps else None


def print_steps(steps: Steps, log: Log, result: Cnf | None = None) -> None:
    """Print a log, in the format that the user asked for.

    Args:
       steps: the ``steps`` argument that the user passed.
       log: the steps recorded. If it is ``None``, then nothing is printed.
       result: a Cnf to print after the steps. It is left out if the last step is a
          `Line`, since that line shows the result already.
    """
    if log is None:
        return
    notation: _Notation = _UNICODE if steps is True else _LATEX
    conclusion: str = ""
    if result is not None and not (log and isinstance(log[-1], Line)):
        shown: str = _show_clauses(sorted(result, key=clause_order), notation)
        conclusion = notation.words("Result: ") + shown
    if steps is True:
        print("\n".join(filter(None, [_aligned(log), conclusion])))
        return
    rows: list[str] = _latex_aligned(log) + ([f"& {conclusion}"] if conclusion else [])
    print("\n".join([r"\begin{aligned}", " \\\\\n".join(rows), r"\end{aligned}"]))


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
