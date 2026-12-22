import itertools as it
from collections.abc import Callable, Iterator

import pytest
from hypothesis import given
from hypothesis import strategies as st

from normal_form import trace
from normal_form.cnf import (
    FALSE_CLAUSE,
    FALSE_CNF,
    TRUE_CLAUSE,
    TRUE_CNF,
    Bool,
    Clause,
    Cnf,
    Lit,
    clause,
    cnf,
    neg,
    tauto_reduce,
    tautologically_reduce_cnf,
)
from normal_form.cnf_simplify import reduce_cnf, subclause_reduction
from normal_form.prop import cnf_and_cnf, cnf_or_cnf, neg_cnf
from normal_form.sat import cnf_bruteforce_satcheck, generate_assignments
from normal_form.tests.conftest import cnfs, lits_up_to

T: Bool = Bool.TRUE
F: Bool = Bool.FALSE
MAX_VARIABLE: int = 4

# Few Variables, so that clauses often interact and truth tables stay small.
small_cnfs: st.SearchStrategy[Cnf] = cnfs(
    lits_up_to(MAX_VARIABLE), max_clause_size=4, max_clauses=5
)
small_int_cnfs: st.SearchStrategy[Cnf] = cnfs(
    lits_up_to(MAX_VARIABLE, bools=False), max_clause_size=4, max_clauses=8
)


def true_lits() -> Iterator[set[Lit]]:
    """The Lits that are true, for every assignment of the small Variables."""
    for signs in it.product((1, -1), repeat=MAX_VARIABLE):
        yield {T, *(sign * variable for variable, sign in enumerate(signs, start=1))}


def holds(cnf_instance: Cnf, true: set[Lit]) -> bool:
    return not any(map(true.isdisjoint, cnf_instance))


def line_table(line: trace.Line) -> list[bool]:
    return [
        any(holds(term, true) != line.negated for term in line.terms) for true in true_lits()
    ]


def cnf_table(cnf_instance: Cnf) -> list[bool]:
    return [holds(cnf_instance, true) for true in true_lits()]


def lines_of(explanation: trace.Explanation[Cnf]) -> list[trace.Line]:
    lines: list[trace.Line] = [s for s in explanation.steps if isinstance(s, trace.Line)]
    assert len(lines) == len(explanation.steps)
    return lines


def assert_derives(explanation: trace.Explanation[Cnf]) -> None:
    """Every line means the same as the result, looks new, and the last is the result."""
    lines: list[trace.Line] = lines_of(explanation)
    assert lines[0].rule is None
    assert all(line.rule for line in lines[1:])
    for line in lines:
        assert line_table(line) == cnf_table(explanation.result)
    for before, after in it.pairwise(lines):
        assert before.formula() != after.formula()
    # Combining unit clauses changes the Cnf but not how it is written, so compare that.
    assert lines[-1].formula() == trace.Line((explanation.result,)).formula()


def replay(cnf_instance: Cnf, explanation: trace.Explanation[Cnf]) -> Cnf:
    """Carry out the steps by hand, checking that each one is allowed."""
    clauses: set[Clause] = set(cnf_instance)
    for step in explanation.steps:
        assert isinstance(step, trace.Equation)
        assert cnf_table(cnf(step.before)) == cnf_table(cnf([step.after]))
        assert clauses.issuperset(step.before)
        clauses = clauses.difference(step.before) | {step.after}
        clauses.discard(TRUE_CLAUSE)
    return Cnf(clauses - {TRUE_CLAUSE}) or TRUE_CNF


@given(small_cnfs, small_cnfs)
def test_cnf_or_cnf_steps_derive_the_result(cnf1: Cnf, cnf2: Cnf) -> None:
    explanation: trace.Explanation[Cnf] = trace.explain(cnf_or_cnf, cnf1, cnf2)
    assert explanation.result == cnf_or_cnf(cnf1, cnf2)
    assert_derives(explanation)


@given(cnfs(lits_up_to(MAX_VARIABLE), max_clause_size=3, max_clauses=4))
def test_neg_cnf_steps_derive_the_result(cnf1: Cnf) -> None:
    explanation: trace.Explanation[Cnf] = trace.explain(neg_cnf, cnf1)
    assert explanation.result == neg_cnf(cnf1)
    assert_derives(explanation)


@given(small_cnfs)
def test_replaying_tauto_reduce_steps_gives_the_result(cnf1: Cnf) -> None:
    explanation: trace.Explanation[Cnf] = trace.explain(tautologically_reduce_cnf, cnf1)
    assert explanation.result == tauto_reduce(cnf1)
    assert replay(cnf1, explanation) == explanation.result


@pytest.mark.parametrize("function", [reduce_cnf, subclause_reduction])
@given(cnf1=small_int_cnfs)
def test_replaying_simplifier_steps_gives_the_result(
    function: Callable[[Cnf], Cnf], cnf1: Cnf
) -> None:
    explanation: trace.Explanation[Cnf] = trace.explain(function, cnf1)
    assert explanation.result == function(cnf1)
    assert replay(cnf1, explanation) == explanation.result


@given(small_int_cnfs)
def test_bruteforce_steps_are_the_assignments_tried(cnf1: Cnf) -> None:
    explanation: trace.Explanation[object] = trace.explain(cnf_bruteforce_satcheck, cnf1)
    assert explanation.result == cnf_bruteforce_satcheck(cnf1)
    trials: list[trace.Trial] = [s for s in explanation.steps if isinstance(s, trace.Trial)]
    reduced: Cnf = tauto_reduce(cnf1)
    if reduced in (TRUE_CNF, FALSE_CNF):
        assert not trials
        return
    tried: list[object] = [trial.assignment for trial in trials]
    assert tried == list(it.islice(generate_assignments(cnf1), len(trials)))
    if explanation.result is False:
        assert len(trials) == len(list(generate_assignments(cnf1)))
        failures: list[trace.Trial] = trials
    else:
        assert trials[-1] == trace.Trial(explanation.result, None)
        failures = trials[:-1]
    for assignment, falsified in failures:
        assert falsified is not None and falsified in reduced
        for literal in falsified:
            value: Bool = assignment[abs(literal)]
            assert (value if literal > 0 else neg(value)) is F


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
        (cnf_bruteforce_satcheck, [TRUE_CNF], []),
        (cnf_and_cnf, [cnf([[1]]), cnf([[2]])], ["Result: a ∧ b"]),
    ],
)
def test_explanation_text(
    function: Callable[..., object], args: list[Cnf], expected: list[str]
) -> None:
    assert str(trace.explain(function, *args)).splitlines() == expected


def test_wide_formula_does_not_push_other_reasons_right() -> None:
    wide: Cnf = cnf([range(1, 26), range(1, 27)])
    rows: list[str] = str(trace.explain(tauto_reduce, cnf([*wide, [30, -30]]))).splitlines()
    assert rows[0] == "x₃₀ ∨ ¬x₃₀ = ⊤  always true"
    assert rows[1].endswith("y  subsumption")


def test_latex() -> None:
    explanation: trace.Explanation[Cnf] = trace.explain(
        tautologically_reduce_cnf, cnf([[F, 27], [T, -1]])
    )
    assert explanation.latex.splitlines() == [
        r"\begin{aligned}",
        r"& \bot \vee x_{27} = x_{27} && \text{drop false literal} \\",
        r"& \top \vee \neg a = \top && \text{always true} \\",
        r"& \text{Result: } x_{27}",
        r"\end{aligned}",
    ]
    assert explanation._repr_latex_() == f"$$\n{explanation.latex}\n$$"


def test_one_step_as_text_and_latex() -> None:
    first: trace.Line = trace.Line((cnf([[1], [2]]),), negated=True)
    last: trace.Line = trace.Line((cnf([[-1, -2]]),), rule=trace.Rule.DE_MORGAN)
    equation: trace.Equation = trace.Equation(
        (clause([-1, 1]),), TRUE_CLAUSE, trace.Rule.MERGE
    )
    trial: trace.Trial = trace.Trial({1: T}, clause([-1]))
    assert list(map(str, [first, last, equation, trial])) == [
        "¬(a ∧ b)",
        "= ¬a ∨ ¬b  De Morgan",
        "a ∨ ¬a = ⊤  merge",
        "a = ⊤  falsifies ¬a",
    ]
    assert [step.latex for step in (first, last, equation, trial)] == [
        r"\neg (a \wedge b)",
        r"= \neg a \vee \neg b \quad \text{De Morgan}",
        r"a \vee \neg a = \top \quad \text{merge}",
        r"a = \top \quad \text{falsifies }\neg a",
    ]


def test_nothing_is_recorded_outside_explain() -> None:
    assert trace.current_log() is None
    explanation: trace.Explanation[Cnf] = trace.explain(neg_cnf, cnf([[1, 2]]))
    neg_cnf(cnf([[3, 4]]))
    assert len(explanation.steps) == 2
    assert trace.current_log() is None


def test_nested_explanations_are_separate() -> None:
    def outer() -> trace.Explanation[Cnf]:
        inner: trace.Explanation[Cnf] = trace.explain(neg_cnf, cnf([[1, 2]]))
        tauto_reduce(cnf([[1, -1]]))
        return inner

    explanation: trace.Explanation[trace.Explanation[Cnf]] = trace.explain(outer)
    assert len(explanation.result.steps) == 2
    assert explanation.steps == (
        trace.Equation((clause([1, -1]),), TRUE_CLAUSE, trace.Rule.ALWAYS_TRUE),
    )


def test_an_error_stops_the_recording() -> None:
    with pytest.raises(ValueError):
        trace.explain(reduce_cnf, cnf([FALSE_CLAUSE]))
    assert trace.current_log() is None


def test_keyword_arguments_are_passed_on() -> None:
    explanation: trace.Explanation[Cnf] = trace.explain(
        cnf_or_cnf, cnf1=cnf([[1]]), cnf2=cnf([[2]])
    )
    assert explanation.result == cnf([[1, 2]])
