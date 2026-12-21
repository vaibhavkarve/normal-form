"""Functions for working with s-expressions.

s-expressions are inspired from Lisp.

Deprecated: this module has moved to graphsat, its only user, as
`graphsat.sxpr`. Importing `normal_form.sxpr` raises a `DeprecationWarning`,
and the module will be removed in a future release.
"""

# Imports from standard library.
import functools as ft
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

# Imports from third-party modules.
from loguru import logger

warnings.warn(
    'normal_form.sxpr is deprecated and will be removed in a future release; '
    'use graphsat.sxpr instead.',
    DeprecationWarning,
    stacklevel=2,
)

# Type variables and aliases
Src = TypeVar('Src', covariant=True)
Trgt = TypeVar('Trgt', covariant=True)


@dataclass
class Sxpr(Generic[Src, Trgt]):
    """Define generic S-expression."""

    op: Callable[[Trgt, Src], Trgt]
    terms: tuple[Src, ...]
    init: Trgt

    def reduce(self) -> Trgt:
        """Use ft.reduce to evaluate the s-expression.

        Example:
           (+, (1 2 3 4), 0) will evaluate to ((((0 + 1) + 2) + 3) + 4).
        """
        return ft.reduce(self.op, self.terms, self.init)


class SatSxpr(Sxpr[Src, bool]):
    """A subclass of Sxpr[--, bool].

    Args:
       op: This can only be one of two options --
          either `sat_and` or `sat_or`.
       terms: a tuple of terms.

    The `init` value is computed from `op`, and then the `__init__` method of `Sxpr` is
    called.
    """

    def __init__(self, op: Callable[[bool, Src], bool], terms: tuple[Src, ...]):
        """Set ``init`` from ``op``: ``True`` for and, ``False`` for or."""
        init: bool
        op_name: str = getattr(op, '__name__', '')
        if op_name in ('sat_and', 'and_'):
            init = True
        elif op_name in ('sat_or', 'or_'):
            init = False
        else:
            raise ValueError(f'Unknown operation {op_name = } encountered')
        super().__init__(op, terms, init)

    def __repr__(self) -> str:
        """Use for pretty-printing an S-expression.

        Example:
           `SatSxpr(op.and_, (True, False))` prints as `[True ∧ False]`.
        """
        op_name: str = getattr(self.op, '__name__', '')
        symb: str = ' ∧ ' if op_name in ('sat_and', 'and_') else ' ∨ '
        return '[' + symb.join(map(repr, self.terms or (self.init,))) + ']'


AtomicSxpr = SatSxpr[bool]


if __name__ == "__main__":  # pragma: no cover
    from time import time

    # conf.logger.remove()
    with logger.catch(message="Something unexpected happened ..."):
        time0 = time()
