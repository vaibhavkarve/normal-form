# Using SymPy

[SymPy](https://docs.sympy.org/latest/modules/logic.html) is a Python package for algebra. It can
also write Boolean formulas, with any mix of "and", "or", "not", "implies" and so on.
[`normal_form.interop.sympy`](interop_sympy.md) converts these formulas to CNFs, and CNFs back to
formulas. It needs one extra package:

```shell
python3 -m pip install "normal-form[sympy]"
```

| To convert | Use |
| --- | --- |
| A SymPy formula to a CNF | [`from_sympy`](#from-sympy-to-a-cnf) |
| A CNF to a SymPy formula | [`to_sympy`](#from-a-cnf-to-sympy) |
| A satisfying assignment, either way | [`assignment_to_sympy` and `assignment_from_sympy`](#convert-assignments) |

## From SymPy to a CNF

SymPy names its variables, and normal-form numbers them. So
[`from_sympy`](interop_sympy.md#normal_form.interop.sympy.from_sympy) returns two things: the CNF,
and a dictionary with the SymPy symbol of each variable. This formula says "if a, then b, and
otherwise c":

```pycon
>>> from sympy import Symbol, symbols
>>> from normal_form.cnf import Cnf, Variable
>>> from normal_form.interop.sympy import from_sympy, to_sympy
>>> a: Symbol
>>> b: Symbol
>>> c: Symbol
>>> a, b, c = symbols("a b c")
>>> x: Cnf
>>> names: dict[Variable, Symbol]
>>> x, names = from_sympy((a & b) | (~a & c))
>>> print(x)
Cnf({Clause({-1, 1}), Clause({-1, 2}), Clause({1, 3}), Clause({2, 3})})
>>> names
{1: a, 2: b, 3: c}

```

The variables are numbered in alphabetical order of their symbols. The CNF is
[equivalent](theory.md#truth-assignments-and-satisfiability) to the formula, but it is not
simplified.

## From a CNF to SymPy

[`to_sympy`](interop_sympy.md#normal_form.interop.sympy.to_sympy) goes the other way. Give it the
dictionary, and the symbols get their names back. For example, find a
[smallest CNF](smallest-cnfs.md) for the formula above, and return it to SymPy:

```pycon
>>> from normal_form.minimization import minimal_cnf
>>> smallest: Cnf = minimal_cnf(x)
>>> to_sympy(smallest, names)
(a | c) & (b | ~a)

```

<figure class="fig">
<div class="plots">
<div>
<p>From SymPy</p>
--8<-- "docs/assets/figures/plot-sympy-before.svg"
</div>
<div>
<p>Smallest</p>
--8<-- "docs/assets/figures/plot-sympy-after.svg"
</div>
</div>
<figcaption><strong>Figure 1. The same formula, before and after.</strong> The first CNF has a clause that is always true, with both a and its negation, and one that follows from the others.</figcaption>
</figure>

Without a dictionary, the symbols are `x1`, `x2` and so on:

```pycon
>>> to_sympy(smallest)
(x1 | x3) & (x2 | ~x1)

```

## Convert assignments

Both packages can look for a
[satisfying assignment](theory.md#truth-assignments-and-satisfiability). SymPy writes one as a
dictionary from symbols to `True` or `False`.
[`assignment_to_sympy`](interop_sympy.md#normal_form.interop.sympy.assignment_to_sympy) makes such
a dictionary from the answer of a [solver](user-guide.md#check-satisfiability), and you can pass it
to `subs` to check the answer in SymPy:

```pycon
>>> from normal_form.interop.sympy import assignment_from_sympy, assignment_to_sympy
>>> from normal_form.sat import SatResult, cnf_bruteforce_satcheck
>>> result: SatResult = cnf_bruteforce_satcheck(x)
>>> if result:
...     values: dict[Symbol, bool] = assignment_to_sympy(result.sat_assignment, names)
...     print(values)
...     print(((a & b) | (~a & c)).subs(values))
{a: True, b: True, c: True}
True

```

[`assignment_from_sympy`](interop_sympy.md#normal_form.interop.sympy.assignment_from_sympy) goes the
other way, for example with an answer from SymPy's own `satisfiable`. That function returns `False`
if there is no satisfying assignment, so check for that first:

```pycon
>>> from sympy import satisfiable
>>> model: dict[Symbol, bool] | bool = satisfiable(a & ~b & c)
>>> if model:
...     assignment_from_sympy(model, names)
{1: <Bool.TRUE: 'T'>, 2: <Bool.FALSE: 'F'>, 3: <Bool.TRUE: 'T'>}

```

## Convert several formulas

By default, each formula gets its own numbers. In the formula $b \wedge c$, variable 1 would be b. To
use the same numbers everywhere, pass the dictionary from one call to the next. New symbols are
numbered after the ones that are already in it:

```pycon
>>> d: Symbol = Symbol("d")
>>> y: Cnf
>>> y, names = from_sympy(b & (c | d), names)
>>> print(y)
Cnf({Clause({2}), Clause({3, 4})})
>>> names
{1: a, 2: b, 3: c, 4: d}

```

Now you can combine and compare the CNFs. This checks that two formulas are equivalent:

```pycon
>>> from normal_form import oracle
>>> first: Cnf
>>> second: Cnf
>>> first, names = from_sympy(a >> b)
>>> second, names = from_sympy(~b >> ~a, names)
>>> oracle.equivalent(first, second)
True

```

## Limits

- **Size.** SymPy rewrites the formula as a CNF, and the result can be
  [exponentially larger](theory.md#combining-cnfs-and-why-it-can-blow-up). An "or" of $n$ pairs, such
  as $(a \wedge b) \vee (c \wedge d) \vee \dots$, gives $2^n$ clauses. A formula that is already a CNF
  is converted as it is, which is quick.
- **Conditions.** Each part of a formula must be a symbol, `true` or `false`. A condition on numbers,
  such as `x > 1`, raises a `ValueError`.
