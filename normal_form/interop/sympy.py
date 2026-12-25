"""Conversions between Cnfs and SymPy's Boolean expressions.

* `from_sympy` turns any Boolean expression made of Symbols into an equivalent Cnf.
* `to_sympy` turns a Cnf into a SymPy expression.
* `assignment_to_sympy` and `assignment_from_sympy` do the same for satisfying assignments.

SymPy names its variables with Symbols, and normal-form numbers them. A dictionary from
Variables to Symbols connects the two. `from_sympy` returns this dictionary, and every
function here accepts it, so that results get their original names back.

SymPy is an optional dependency: install it with ``pip install "normal-form[sympy]"``.
"""

from collections.abc import Iterable, Mapping
from typing import TypeAlias

try:
    from sympy import And, Not, Or, Symbol, false, srepr, true
    from sympy.logic.boolalg import Boolean, BooleanFalse, BooleanTrue, is_cnf, to_cnf
except ImportError as error:
    raise ImportError(
        'normal_form.interop.sympy needs SymPy: pip install "normal-form[sympy]"'
    ) from error

from normal_form.cnf import (
    FALSE_LIT,
    TRUE_LIT,
    Assignment,
    Bool,
    Clause,
    Cnf,
    Lit,
    Variable,
    clause,
    cnf,
    neg,
    variable,
)
from normal_form.sat import cnf_variables

Symbols: TypeAlias = Mapping[Variable, Symbol] | Mapping[int, Symbol]
"""The Symbol of each Variable. No two Variables can have the same Symbol."""

SympyModel: TypeAlias = Mapping[Symbol, bool] | Mapping[Symbol, BooleanTrue | BooleanFalse]
"""A truth assignment in SymPy's form, as ``sympy.satisfiable`` returns it."""


# Symbols
# =======
def default_symbols(cnf_instance: Cnf) -> dict[Variable, Symbol]:
    """Name each Variable of a Cnf: ``x1`` for 1, ``x2`` for 2, and so on.

    Args:
       cnf_instance: the Cnf.

    Return:
       The Symbol of each Variable of the Cnf, in increasing order of the Variables.
    """
    return {var: Symbol(f"x{var}") for var in sorted(cnf_variables(cnf_instance))}


def _variables_of(symbols: Symbols) -> dict[Symbol, Variable]:
    """Turn a dictionary of Symbols around, and check it.

    Args:
       symbols: the Symbol of each Variable.

    Return:
       The Variable of each Symbol.

    Raises:
       ValueError: if a key is not positive, or if two Variables have the same Symbol.
       TypeError: if a value is not a Symbol.
    """
    variables: dict[Symbol, Variable] = {}
    for number, symbol in symbols.items():
        if not isinstance(symbol, Symbol):
            raise TypeError(f"Expected a SymPy Symbol for Variable {number}, got {symbol!r}.")
        if symbol in variables:
            raise ValueError(
                f"Variables {variables[symbol]} and {number} have the same Symbol {symbol}."
            )
        variables[symbol] = variable(number)
    return variables


def _number_symbols(new: Iterable[Symbol], symbols: Symbols) -> dict[Symbol, Variable]:
    """Give a Variable to each Symbol that has none yet.

    Args:
       new: the Symbols to number. Those in ``symbols`` keep their Variable.
       symbols: the Symbols that already have a Variable.

    Return:
       The Variable of every Symbol. New ones are numbered in alphabetical order, from one
       more than the largest Variable in ``symbols``.
    """
    variables: dict[Symbol, Variable] = _variables_of(symbols)
    # Two different Symbols can share a name, if SymPy assumes different things about them.
    # `srepr` shows the assumptions, so the order doesn't depend on hashes.
    unnumbered: list[Symbol] = sorted(
        (symbol for symbol in new if symbol not in variables),
        key=lambda symbol: (symbol.name, srepr(symbol)),
    )
    first: int = 1 + max(variables.values(), default=0)
    return variables | {
        symbol: variable(number) for number, symbol in enumerate(unnumbered, first)
    }


# Formulas
# ========
def to_sympy(cnf_instance: Cnf, symbols: Symbols | None = None) -> Boolean:
    """Convert a Cnf to a SymPy expression.

    Each Clause becomes an "or", and the Cnf is their "and". SymPy simplifies ``TRUE`` and
    ``FALSE`` as it builds the expression, so they are only left if they are all of it.

    Args:
       cnf_instance: the Cnf.
       symbols: the Symbol of each Variable, such as the dictionary that `from_sympy`
          returns. It can have more Variables than the Cnf. If it is ``None``, the Symbols
          are those of `default_symbols`.

    Return:
       An expression equivalent to the Cnf. If the Cnf has no ``TRUE`` or ``FALSE``, then
       `from_sympy` turns the expression back into the same Cnf, given the same Symbols.

    Raises:
       ValueError: if a Variable of the Cnf has no Symbol, if two Variables have the same
          Symbol, or if a key of ``symbols`` is not positive.
       TypeError: if a value of ``symbols`` is not a Symbol.
    """
    names: dict[Variable, Symbol] = (
        default_symbols(cnf_instance)
        if symbols is None
        else {var: symbol for symbol, var in _variables_of(symbols).items()}
    )
    unnamed: list[Variable] = sorted(cnf_variables(cnf_instance) - names.keys())
    if unnamed:
        raise ValueError(f"These Variables have no Symbol: {unnamed}.")

    def literal_to_sympy(literal: Lit) -> Boolean:
        if isinstance(literal, Bool):
            return true if literal is TRUE_LIT else false
        symbol: Symbol = names[variable(abs(literal))]
        return symbol if literal > 0 else Not(symbol)

    return And(*(Or(*map(literal_to_sympy, each)) for each in cnf_instance))


def from_sympy(
    expr: Boolean, symbols: Symbols | None = None
) -> tuple[Cnf, dict[Variable, Symbol]]:
    """Convert a SymPy expression to an equivalent Cnf.

    The expression can use any of SymPy's Boolean functions, such as ``Implies``, ``Xor`` and
    ``ITE``. SymPy's own ``to_cnf`` rewrites it as a CNF, without simplifying it. If the
    expression is already a CNF, that is quick. Otherwise it can take long, and the result can
    be exponentially larger than the expression.

    To convert several expressions that share Symbols, pass the dictionary from each call to
    the next one. Then a Symbol is the same Variable in all of them.

    Args:
       expr: the expression. Its parts must be Symbols, ``true`` or ``false``, and not
          conditions such as ``x > 1``.
       symbols: the Symbols that already have a Variable. The other Symbols of ``expr`` are
          numbered after these, in alphabetical order. If it is ``None``, the numbers start
          from 1.

    Return:
       The Cnf, and the Symbol of each Variable. The dictionary holds everything in
       ``symbols`` and every Symbol of ``expr``, even one that is not in the Cnf.

    Raises:
       TypeError: if ``expr`` is not a SymPy Boolean expression, or if a value of ``symbols``
          is not a Symbol.
       ValueError: if ``expr`` has a part that is not a Symbol, ``true`` or ``false``, if two
          Variables have the same Symbol, or if a key of ``symbols`` is not positive.
    """
    if not isinstance(expr, Boolean):
        raise TypeError(f"Expected a SymPy Boolean expression, got {expr!r}.")
    variables: dict[Symbol, Variable] = _number_symbols(
        expr.atoms(Symbol), {} if symbols is None else symbols
    )

    def literal_from_sympy(part: object) -> Lit:
        if isinstance(part, Not):
            return neg(literal_from_sympy(part.args[0]))
        if isinstance(part, Symbol):
            return variables[part]
        if part is true or part is false:
            return TRUE_LIT if part is true else FALSE_LIT
        raise ValueError(f"Only Symbols can be converted to Variables, not {part}.")

    def clause_from_sympy(part: Boolean) -> Clause:
        return clause(map(literal_from_sympy, Or.make_args(part)))

    # `to_cnf` fails on some expressions that were built with `evaluate=False`, such as a
    # double negation. `doit` evaluates them.
    converted: Boolean = expr if is_cnf(expr) else to_cnf(expr.doit())
    cnf_instance: Cnf = cnf(map(clause_from_sympy, And.make_args(converted)))
    return cnf_instance, {var: symbol for symbol, var in variables.items()}


# Assignments
# ===========
def assignment_to_sympy(assignment: Assignment, symbols: Symbols) -> dict[Symbol, bool]:
    """Convert an Assignment to the form that SymPy uses.

    Args:
       assignment: the Assignment, such as the ``sat_assignment`` of a `sat.SatCnf`.
       symbols: the Symbol of each Variable.

    Return:
       The value of each Symbol, as ``sympy.satisfiable`` returns it. Pass it to an
       expression's ``subs`` to evaluate the expression. Variables that have no Symbol are
       left out. For example, `prop.neg_cnf_equisat` adds such Variables.

    Raises:
       ValueError: if two Variables have the same Symbol, or if a key of ``symbols`` is not
          positive.
       TypeError: if a value of ``symbols`` is not a Symbol.
    """
    return {
        symbol: assignment[var] is Bool.TRUE
        for symbol, var in _variables_of(symbols).items()
        if var in assignment
    }


def assignment_from_sympy(model: SympyModel, symbols: Symbols) -> dict[Variable, Bool]:
    """Convert a truth assignment from SymPy to an Assignment.

    Args:
       model: the value of each Symbol, such as a dictionary from ``sympy.satisfiable``. That
          function returns ``False`` if there is no such dictionary, so check for that first.
       symbols: the Symbol of each Variable.

    Return:
       The Assignment. It is empty for ``{true: True}``, which ``sympy.satisfiable`` returns
       for an expression that is always true.

    Raises:
       ValueError: if a Symbol in ``model`` has no Variable, if two Variables have the same
          Symbol, or if a key of ``symbols`` is not positive.
       TypeError: if a value of ``symbols`` is not a Symbol.
    """
    variables: dict[Symbol, Variable] = _variables_of(symbols)
    values: dict[object, bool] = {
        symbol: bool(value) for symbol, value in model.items() if symbol is not true
    }
    unknown: list[str] = sorted(str(symbol) for symbol in values if symbol not in variables)
    if unknown:
        raise ValueError(f"These Symbols have no Variable: {', '.join(unknown)}.")
    return {
        var: Bool.TRUE if values[symbol] else Bool.FALSE
        for symbol, var in variables.items()
        if symbol in values
    }
