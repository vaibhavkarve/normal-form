import importlib
import itertools as it
import sys
from collections.abc import Callable

import pytest
import sympy
from hypothesis import given
from hypothesis import strategies as st
from sympy.logic.boolalg import Boolean

from normal_form import oracle
from normal_form.cnf import (
    FALSE_CNF,
    TRUE_CNF,
    Assignment,
    Bool,
    Cnf,
    Variable,
    cnf,
    variable,
)
from normal_form.interop.sympy import (
    assignment_from_sympy,
    assignment_to_sympy,
    default_symbols,
    from_sympy,
    to_sympy,
)
from normal_form.prop import neg_cnf_equisat
from normal_form.sat import SatResult, cnf_bruteforce_satcheck, cnf_pysat_satcheck
from normal_form.tests.conftest import cnfs, lits_up_to

a: sympy.Symbol = sympy.Symbol("a")
b: sympy.Symbol = sympy.Symbol("b")
c: sympy.Symbol = sympy.Symbol("c")
NAMES: dict[int, sympy.Symbol] = {1: a, 2: b, 3: c}

small_cnfs: st.SearchStrategy[Cnf] = cnfs(lits_up_to(3), max_clause_size=3, max_clauses=6)


def unevaluated(function: Callable[..., Boolean], *parts: Boolean) -> Boolean:
    """Join some expressions without letting SymPy simplify the result."""
    with sympy.evaluate(False):
        return function(*parts)


def larger_exprs(parts: st.SearchStrategy[Boolean]) -> st.SearchStrategy[Boolean]:
    """Expressions that join a few smaller ones, both evaluated by SymPy and left as is."""
    functions: list[Callable[..., Boolean]] = [
        sympy.And,
        sympy.Or,
        sympy.Xor,
        sympy.Implies,
        sympy.Equivalent,
        sympy.Nand,
        sympy.Nor,
        lambda x, y: unevaluated(sympy.And, x, y),
        lambda x, y: unevaluated(sympy.Or, x, y),
    ]
    return st.one_of(
        parts.map(sympy.Not),
        parts.map(lambda part: unevaluated(sympy.Not, part)),
        st.builds(lambda join, x, y: join(x, y), st.sampled_from(functions), parts, parts),
        st.builds(sympy.ITE, parts, parts, parts),
    )


exprs: st.SearchStrategy[Boolean] = st.recursive(
    st.sampled_from([a, b, c, sympy.true, sympy.false]), larger_exprs, max_leaves=6
)


def assignments(symbols: dict[Variable, sympy.Symbol]) -> list[Assignment]:
    """Every assignment to the Variables of ``symbols``."""
    return [
        dict(zip(symbols, values, strict=True))
        for values in it.product(Bool, repeat=len(symbols))
    ]


# Formulas
# ========
@given(exprs)
def test_from_sympy_keeps_every_truth_value(expr: Boolean) -> None:
    x: Cnf
    symbols: dict[Variable, sympy.Symbol]
    x, symbols = from_sympy(expr)
    assert set(symbols.values()) == expr.atoms(sympy.Symbol)
    for assignment in assignments(symbols):
        value: Boolean = expr.subs({**assignment_to_sympy(assignment, symbols)})
        # `doit` evaluates the parts that SymPy was told to leave as is.
        assert bool(value.doit()) == oracle.is_model(x, assignment)


@given(small_cnfs)
def test_round_trip_is_equivalent(x: Cnf) -> None:
    back: Cnf
    symbols: dict[Variable, sympy.Symbol]
    back, symbols = from_sympy(to_sympy(x, NAMES), NAMES)
    assert symbols == NAMES
    assert oracle.equivalent(x, back)


@given(cnfs(lits_up_to(12, bools=False), max_clause_size=5, max_clauses=6))
def test_round_trip_is_exact_without_constants(x: Cnf) -> None:
    symbols: dict[Variable, sympy.Symbol] = default_symbols(x)
    assert from_sympy(to_sympy(x), symbols) == (x, symbols)


def test_to_sympy_names_variables() -> None:
    x: Cnf = cnf([[1, -20], [3]])
    x1: sympy.Symbol
    x3: sympy.Symbol
    x20: sympy.Symbol
    x1, x3, x20 = sympy.symbols("x1 x3 x20")
    assert to_sympy(x) == (x1 | ~x20) & x3
    assert list(default_symbols(x).items()) == [(1, x1), (3, x3), (20, x20)]
    assert to_sympy(x, {20: a, 3: b, 1: c, 7: x1}) == (c | ~a) & b


def test_constants() -> None:
    assert to_sympy(TRUE_CNF) is sympy.true
    assert to_sympy(FALSE_CNF) is sympy.false
    assert from_sympy(sympy.true) == (TRUE_CNF, {})
    assert from_sympy(sympy.false) == (FALSE_CNF, {})
    assert to_sympy(cnf([[1, Bool.FALSE], [2, Bool.TRUE]]), NAMES) == a


def test_new_symbols_are_numbered_in_alphabetical_order_after_the_known_ones() -> None:
    assert from_sympy(c >> (b & a)) == (cnf([[-3, 1], [-3, 2]]), {1: a, 2: b, 3: c})
    assert from_sympy(a | b | c, {4: b}) == (cnf([[4, 5, 6]]), {4: b, 5: a, 6: c})


def test_symbols_with_the_same_name_are_told_apart() -> None:
    positive: sympy.Symbol = sympy.Symbol("a", positive=True)
    assert from_sympy(a & ~positive)[0] == cnf([[1], [-2]])
    assert from_sympy(a & ~positive)[1] == {1: a, 2: positive}


@pytest.mark.parametrize(
    "expr", [a > 1, a | (b > 1), ~sympy.Q.positive(a), sympy.Contains(a, sympy.S.Integers)]
)
def test_from_sympy_refuses_conditions(expr: Boolean) -> None:
    with pytest.raises(ValueError, match="Only Symbols"):
        from_sympy(expr)


@pytest.mark.parametrize("expr", [a + 1, True, "a & b", sympy.Integer(1)])
def test_from_sympy_refuses_what_is_not_boolean(expr: object) -> None:
    with pytest.raises(TypeError, match="Boolean expression"):
        from_sympy(expr)


# Symbols
# =======
CONVERSIONS: list[Callable[[object], object]] = [
    lambda symbols: to_sympy(cnf([[1]]), symbols),
    lambda symbols: from_sympy(a, symbols),
    lambda symbols: assignment_to_sympy({variable(1): Bool.TRUE}, symbols),
    lambda symbols: assignment_from_sympy({a: True}, symbols),
]


@pytest.mark.parametrize("convert", CONVERSIONS)
def test_bad_symbols_are_refused(convert: Callable[[object], object]) -> None:
    with pytest.raises(ValueError, match="same Symbol a"):
        convert({1: a, 2: a})
    with pytest.raises(ValueError, match="positive"):
        convert({-1: a})
    with pytest.raises(TypeError, match="Symbol for Variable 1"):
        convert({1: "a"})


def test_variables_without_a_symbol_are_refused() -> None:
    with pytest.raises(ValueError, match=r"no Symbol: \[4, 5\]"):
        to_sympy(cnf([[1, 5], [-4]]), NAMES)


# Assignments
# ===========
@given(small_cnfs)
def test_sympy_and_the_solvers_agree(x: Cnf) -> None:
    expr: Boolean = to_sympy(x, NAMES)
    model: dict[sympy.Symbol, bool] | bool = sympy.satisfiable(expr)
    # An assignment can leave out a Variable only if its value doesn't matter.
    for solve in (cnf_bruteforce_satcheck, cnf_pysat_satcheck):
        result: SatResult = solve(x)
        assert bool(result) == bool(model)
        if result:
            values: dict[sympy.Symbol, bool] = assignment_to_sympy(
                result.sat_assignment, NAMES
            )
            assert expr.subs({**dict.fromkeys(NAMES.values(), True), **values}) == sympy.true
    if model:
        assignment: dict[Variable, Bool] = assignment_from_sympy(model, NAMES)
        others: dict[Variable, Bool] = dict.fromkeys(map(variable, NAMES), Bool.TRUE)
        assert oracle.is_model(x, others | assignment)


@given(st.dictionaries(st.sampled_from([1, 2, 3]).map(variable), st.sampled_from(Bool)))
def test_assignment_round_trip(assignment: dict[Variable, Bool]) -> None:
    model: dict[sympy.Symbol, bool] = assignment_to_sympy(assignment, NAMES)
    assert assignment_from_sympy(model, NAMES) == assignment


def test_assignment_values_have_the_types_of_each_package() -> None:
    model: dict[sympy.Symbol, bool] = assignment_to_sympy(
        {variable(1): Bool.TRUE, variable(2): Bool.FALSE}, NAMES
    )
    assert model == {a: True, b: False}
    assert set(map(type, model.values())) == {bool}
    assert assignment_from_sympy({a: sympy.true, b: sympy.false}, NAMES) == {
        1: Bool.TRUE,
        2: Bool.FALSE,
    }


def test_helper_variables_are_left_out() -> None:
    x: Cnf
    symbols: dict[Variable, sympy.Symbol]
    x, symbols = from_sympy(a & (b | c))
    result: SatResult = cnf_pysat_satcheck(neg_cnf_equisat(x))
    assert result
    assert len(result.sat_assignment) > 3
    values: dict[sympy.Symbol, bool] = assignment_to_sympy(result.sat_assignment, symbols)
    assert (a & (b | c)).subs(values) == sympy.false


def test_model_of_a_true_expression_is_empty() -> None:
    assert assignment_from_sympy(sympy.satisfiable(sympy.true), {}) == {}


def test_unknown_symbols_are_refused() -> None:
    with pytest.raises(ValueError, match="no Variable: b, c"):
        assignment_from_sympy({c: True, a: True, b: False}, {1: a})


def test_import_without_sympy_says_how_to_install(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "sympy", None)
    monkeypatch.delitem(sys.modules, "normal_form.interop.sympy")
    with pytest.raises(ImportError, match=r"normal-form\[sympy\]"):
        importlib.import_module("normal_form.interop.sympy")
