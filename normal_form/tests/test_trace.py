"""Tests of the ``steps`` argument.

The property tests read the printed steps back, and check that each one is true and that
together they lead to the result.
"""

import io
import itertools as it
import re
from collections.abc import Callable, Iterator
from contextlib import redirect_stdout
from functools import partial

import pytest
from hypothesis import given
from hypothesis import strategies as st

from normal_form.cnf import (
    TRUE_CLAUSE,
    TRUE_CNF,
    Bool,
    Clause,
    Cnf,
    Lit,
    clause,
    cnf,
    tauto_reduce,
    tautologically_reduce_clause,
)
from normal_form.cnf_simplify import (
    reduce_cnf,
    reduce_distance_one_clauses,
    subclause_reduction,
)
from normal_form.prop import cnf_or_cnf, neg_cnf
from normal_form.sat import SatCnf, UnsatCnf, cnf_bruteforce_satcheck, generate_assignments
from normal_form.tests.conftest import cnfs, lits_up_to

T: Bool = Bool.TRUE
F: Bool = Bool.FALSE
LETTERS: str = "abcd"
LITERALS: dict[str, Lit] = {
    "⊤": T,
    "⊥": F,
    **{letter: number for number, letter in enumerate(LETTERS, start=1)},
    **{f"¬{letter}": -number for number, letter in enumerate(LETTERS, start=1)},
}

# Few Variables, so that clauses often interact and truth tables stay small.
small_cnfs: st.SearchStrategy[Cnf] = cnfs(
    lits_up_to(len(LETTERS)), max_clause_size=4, max_clauses=4
)
small_int_cnfs: st.SearchStrategy[Cnf] = cnfs(
    lits_up_to(len(LETTERS), bools=False), max_clause_size=4, max_clauses=8
)


def run(
    function: Callable[..., object], *args: object, steps: object = True
) -> tuple[object, list[str]]:
    """Call a function with ``steps``. Return its result and the lines it printed."""
    output: io.StringIO = io.StringIO()
    with redirect_stdout(output):
        result: object = function(*args, steps=steps)
    assert result == function(*args)
    return result, output.getvalue().splitlines()


def parse(formula: str) -> Cnf:
    """Read a conjunction of clauses that was printed with Unicode symbols."""
    return cnf(
        [LITERALS[literal] for literal in part.strip("()").split(" ∨ ")]
        for part in formula.split(" ∧ ")
    )


def truth_table(formula: str) -> list[bool]:
    """The values of any printed formula, under every assignment of the letters."""
    source: str = formula
    for symbol, word in {
        "¬": " not ",
        "∧": "and",
        "∨": "or",
        "⊤": "True",
        "⊥": "False",
    }.items():
        source = source.replace(symbol, word)
    return [
        eval(source.strip(), dict(zip(LETTERS, values, strict=True)))
        for values in it.product([True, False], repeat=len(LETTERS))
    ]


def split_reason(line: str) -> tuple[str, str]:
    """Split a printed line into its formula and its reason."""
    formula: str
    reason: str
    formula, _, reason = line.partition("  ")
    return formula, reason.strip()


def assert_derives(lines: list[str], result: object) -> None:
    """Every line means the same, no line repeats, and the last one is the result."""
    formulas: list[str] = [split_reason(line)[0].removeprefix("= ") for line in lines]
    reasons: list[str] = [split_reason(line)[1] for line in lines]
    assert not reasons[0]
    assert all(reasons[1:])
    assert all(line.startswith("= ") for line in lines[1:])
    assert all(truth_table(formula) == truth_table(formulas[0]) for formula in formulas)
    assert all(before != after for before, after in it.pairwise(formulas))
    assert parse(formulas[-1]) == result


def equations(lines: list[str]) -> Iterator[tuple[Cnf, Clause]]:
    """The two sides of each printed equation, after checking that they are equivalent."""
    for line in lines:
        before: str
        after: str
        before, after = split_reason(line)[0].split(" = ")
        assert truth_table(before) == truth_table(after)
        yield parse(before), next(iter(parse(after)))


def assert_replays(start: Cnf, lines: list[str], result: object) -> None:
    """Carry out the printed steps by hand, and check that they give the result."""
    clauses: set[Clause] = set(start)
    for before, after in equations(lines[:-1]):
        assert before <= clauses
        clauses = clauses.difference(before) | {after}
        clauses.discard(TRUE_CLAUSE)
    assert (Cnf(clauses - {TRUE_CLAUSE}) or TRUE_CNF) == result
    assert parse(lines[-1].removeprefix("Result: ")) == result


@given(small_cnfs, small_cnfs)
def test_cnf_or_cnf_steps_derive_the_result(cnf1: Cnf, cnf2: Cnf) -> None:
    result: object
    lines: list[str]
    result, lines = run(cnf_or_cnf, cnf1, cnf2)
    assert_derives(lines, result)


@given(small_cnfs)
def test_neg_cnf_steps_derive_the_result(cnf1: Cnf) -> None:
    result: object
    lines: list[str]
    result, lines = run(neg_cnf, cnf1)
    assert_derives(lines, result)


@given(small_cnfs)
def test_smallest_negation_steps_derive_the_result(cnf1: Cnf) -> None:
    result: object
    lines: list[str]
    result, lines = run(partial(neg_cnf, smallest=True), cnf1)
    assert_derives(lines, result)


@given(small_cnfs)
def test_multiplying_out_gives_the_prime_implicates(cnf1: Cnf) -> None:
    lines: list[str] = run(partial(neg_cnf, smallest=True), cnf1)[1]
    # A clause that is always true would leave clauses that are longer than they need to be.
    multiplied_out: Cnf = tauto_reduce(neg_cnf(tauto_reduce(cnf1)))
    for line in lines:
        formula: str
        reason: str
        formula, reason = split_reason(line)
        if reason == "prime implicates":
            assert parse(formula.removeprefix("= ")) == multiplied_out


@given(small_cnfs)
def test_replaying_tauto_reduce_steps_gives_the_result(cnf1: Cnf) -> None:
    result: object
    lines: list[str]
    result, lines = run(tauto_reduce, cnf1)
    assert_replays(cnf1, lines, result)


@pytest.mark.parametrize(
    "function", [reduce_cnf, reduce_distance_one_clauses, subclause_reduction]
)
@given(cnf1=small_int_cnfs)
def test_replaying_simplifier_steps_gives_the_result(
    function: Callable[..., object], cnf1: Cnf
) -> None:
    result: object
    lines: list[str]
    result, lines = run(function, cnf1)
    assert_replays(cnf1, lines, result)


@given(small_int_cnfs)
def test_bruteforce_steps_are_the_assignments_tried(cnf1: Cnf) -> None:
    result: object
    lines: list[str]
    result, lines = run(cnf_bruteforce_satcheck, cnf1)
    assert isinstance(result, SatCnf | UnsatCnf)
    if not result or tauto_reduce(cnf1) == TRUE_CNF:
        assert lines.pop() == ("Result: ⊤" if result else "Result: ⊥")
    trials: list[tuple[str, str]] = [
        split_reason(line) for line in lines if re.search("falsifies|satisfies", line)
    ]
    reduced: Cnf = tauto_reduce(cnf1)
    if not trials:
        assert reduced == cnf([[T if result else F]])
        return
    tried: list[dict[Lit, Lit]] = [
        {
            LITERALS[name]: LITERALS[value]
            for name, value in (pair.split(" = ") for pair in values.split(", "))
        }
        for values, _ in trials
    ]
    every: list[object] = list(generate_assignments(cnf1))
    assert tried == every[: len(tried)]
    if not result:
        assert len(tried) == len(every)
    else:
        assert tried[-1] == result.sat_assignment
        assert trials.pop()[1] == "satisfies every clause"
    for (_, outcome), assignment in zip(trials, tried, strict=False):
        falsified: Clause = next(iter(parse(outcome.removeprefix("falsifies "))))
        assert falsified in reduced
        true_lits: set[Lit] = {
            variable if value is T else -variable
            for variable, value in assignment.items()
            if isinstance(variable, int)
        }
        assert true_lits.isdisjoint(falsified)


@pytest.mark.parametrize(
    "function, args, expected",
    [
        (neg_cnf, [cnf([[1, 2]])], ["¬(a ∨ b)", "= ¬a ∧ ¬b  De Morgan"]),
        (neg_cnf, [cnf([[T]])], ["¬⊤", "= ⊥  negate literals"]),
        (
            neg_cnf,
            [cnf([[-26], [27]])],
            ["¬(¬z ∧ x₂₇)", "= ¬¬z ∨ ¬x₂₇  De Morgan", "= z ∨ ¬x₂₇    negate literals"],
        ),
        (
            partial(neg_cnf, smallest=True),
            [cnf([[1, 2], [-1, 3]])],
            [
                "¬((a ∨ b) ∧ (¬a ∨ c))",
                "= (a ∨ ¬b ∨ c) ∧ (a ∨ ¬b ∨ ¬c) ∧ (¬a ∨ b ∨ ¬c) ∧ (¬a ∨ ¬b ∨ ¬c)  truth table",
                "= (a ∨ ¬b) ∧ (¬a ∨ ¬c) ∧ (¬b ∨ ¬c)  prime implicates",
                "= (a ∨ ¬b) ∧ (¬a ∨ ¬c)              fewest clauses",
            ],
        ),
        (partial(neg_cnf, smallest=True), [cnf([[-1]])], ["¬¬a", "= a  truth table"]),
        (partial(neg_cnf, smallest=True), [TRUE_CNF], ["¬⊤", "= ⊥  truth table"]),
        (cnf_or_cnf, [cnf([[1]]), cnf([[2]])], ["a ∨ b"]),
        (
            cnf_or_cnf,
            [cnf([[1, 2]]), cnf([[2]])],
            ["a ∨ b ∨ b", "= a ∨ b    combine literals"],
        ),
        (
            tauto_reduce,
            [cnf([[F, 1], [T, 2], [3, -3], [1, 4]])],
            [
                "⊥ ∨ a = a        drop false literal",
                "⊤ ∨ b = ⊤        always true",
                "c ∨ ¬c = ⊤       always true",
                "a ∧ (a ∨ d) = a  subsumption",
                "Result: a",
            ],
        ),
        (tauto_reduce, [cnf([[1, 2], [3]])], ["Result: (a ∨ b) ∧ c"]),
        (tauto_reduce, [clause([1, 2])], ["Result: a ∨ b"]),
        (
            tautologically_reduce_clause,
            [clause([F, 1])],
            ["⊥ ∨ a = a  drop false literal", "Result: a"],
        ),
        (
            reduce_cnf,
            [cnf([[1], [-1], [2, 3]])],
            ["a ∧ ¬a = ⊥       merge", "⊥ ∧ (b ∨ c) = ⊥  false clause", "Result: ⊥"],
        ),
        (
            cnf_bruteforce_satcheck,
            [cnf([[1], [-2]])],
            ["a = ⊤, b = ⊤  falsifies ¬b", "a = ⊤, b = ⊥  satisfies every clause"],
        ),
        (
            cnf_bruteforce_satcheck,
            [cnf([[1], [-1]])],
            ["a = ⊤  falsifies ¬a", "a = ⊥  falsifies a", "Result: ⊥"],
        ),
        (cnf_bruteforce_satcheck, [TRUE_CNF], ["Result: ⊤"]),
    ],
)
def test_printed_text(
    function: Callable[..., object], args: list[object], expected: list[str]
) -> None:
    assert run(function, *args)[1] == expected


def test_wide_formula_does_not_push_other_reasons_right() -> None:
    wide: Cnf = cnf([range(1, 26), range(1, 27), [30, -30]])
    lines: list[str] = run(tauto_reduce, wide)[1]
    assert lines[0] == "x₃₀ ∨ ¬x₃₀ = ⊤  always true"
    assert lines[1].endswith("y  subsumption")


@pytest.mark.parametrize("steps", ["latex", "LaTeX"])
@pytest.mark.parametrize(
    "function, args, expected",
    [
        (
            neg_cnf,
            [cnf([[1, 2]])],
            [
                r"& \neg (a \vee b) \\",
                r"& = \neg a \wedge \neg b && \text{De Morgan}",
            ],
        ),
        (
            tauto_reduce,
            [cnf([[F, 27], [T, -1]])],
            [
                r"& \bot \vee x_{27} = x_{27} && \text{drop false literal} \\",
                r"& \top \vee \neg a = \top && \text{always true} \\",
                r"& \text{Result: }x_{27}",
            ],
        ),
        (
            cnf_bruteforce_satcheck,
            [cnf([[1], [-2]])],
            [
                r"& a = \top,\ b = \top && \text{falsifies }\neg b \\",
                r"& a = \top,\ b = \bot && \text{satisfies every clause}",
            ],
        ),
    ],
)
def test_printed_latex(
    function: Callable[..., object], args: list[object], expected: list[str], steps: str
) -> None:
    lines: list[str] = run(function, *args, steps=steps)[1]
    assert lines == [r"\begin{aligned}", *expected, r"\end{aligned}"]


FUNCTIONS: list[tuple[Callable[..., object], list[object]]] = [
    (neg_cnf, [cnf([[1]])]),
    (partial(neg_cnf, smallest=True), [cnf([[1]])]),
    (cnf_or_cnf, [cnf([[1]]), cnf([[2]])]),
    (tauto_reduce, [cnf([[1]])]),
    (tauto_reduce, [clause([1])]),
    (tautologically_reduce_clause, [clause([1])]),
    (reduce_distance_one_clauses, [cnf([[1]])]),
    (subclause_reduction, [cnf([[1]])]),
    (reduce_cnf, [cnf([[1]])]),
    (cnf_bruteforce_satcheck, [cnf([[1]])]),
]


@pytest.mark.parametrize("function, args", FUNCTIONS)
def test_nothing_is_printed_by_default(
    function: Callable[..., object], args: list[object], capsys: pytest.CaptureFixture[str]
) -> None:
    function(*args)
    function(*args, steps=False)
    assert not capsys.readouterr().out


@pytest.mark.parametrize("function, args", FUNCTIONS)
def test_unknown_steps_value_is_rejected(
    function: Callable[..., object], args: list[object]
) -> None:
    with pytest.raises(ValueError, match="steps must be"):
        function(*args, steps="html")


@pytest.mark.parametrize("function, args", FUNCTIONS)
def test_steps_is_keyword_only(function: Callable[..., object], args: list[object]) -> None:
    with pytest.raises(TypeError, match="positional argument"):
        function(*args, True)


# Notebooks
# =========
def test_notebooks_show_formulas_as_latex() -> None:
    assert clause([2, -1])._repr_latex_() == r"$\neg a \vee b$"
    assert cnf([[1, -2]])._repr_latex_() == r"$a \vee \neg b$"
    assert cnf([[3], [1, -2]])._repr_latex_() == r"$(a \vee \neg b) \wedge c$"


def test_notebooks_break_long_formulas_into_rows() -> None:
    formula: str | None = cnf([[v, v + 1, v + 2] for v in range(1, 11)])._repr_latex_()
    assert formula is not None
    assert formula.startswith("$\\begin{aligned}\n& (a")
    assert formula.count(r"\wedge \\") == 1
    assert formula.count(r"\wedge") == 9
    # A row holds as many Clauses as fit in its width: five of these.
    assert [row.count("(") for row in formula.split(r"\\")] == [5, 5]


def test_notebooks_show_very_long_formulas_as_text() -> None:
    assert cnf([[v] for v in range(1, 202)])._repr_latex_() is None
    assert clause(range(1, 202))._repr_latex_() is None


def test_distributing_over_several_clauses_is_named_distribution() -> None:
    lines: list[str] = run(cnf_or_cnf, cnf([[1], [2]]), cnf([[3]]))[1]
    assert lines[-1].endswith(" distribute")
