"""Run the Python examples of the docs' guide pages, so they can't drift from the code.

A ``python`` block is executed. A ``pycon`` block is run as a doctest, so its output is
checked too. The blocks of one page share a namespace and run in order.
"""

import doctest
import re
import runpy
from collections.abc import Callable
from pathlib import Path

import pytest

from normal_form.tests.test_variable_annotations import unannotated_variables

DOCS: Path = Path(__file__).resolve().parents[2] / "docs"
GUIDES: list[str] = [
    "dimacs.md",
    "examples.md",
    "testing-sat-code.md",
    "theory.md",
    "user-guide.md",
    "why.md",
]
CODE_BLOCK: re.Pattern[str] = re.compile(
    r"^```(python|pycon)\n(.*?)^```$", re.DOTALL | re.MULTILINE
)


def code_blocks(page: str) -> list[tuple[str, str]]:
    """The ``(language, source)`` of each Python block of a page, in order."""
    return CODE_BLOCK.findall((DOCS / page).read_text())


def run_doctest(source: str, namespace: dict[str, object], name: str) -> None:
    """Run a ``pycon`` block in ``namespace``, and fail if its output differs."""
    test: doctest.DocTest = doctest.DocTestParser().get_doctest(
        source, namespace, name, None, None
    )
    report: list[str] = []
    result: doctest.TestResults = doctest.DocTestRunner(verbose=False).run(
        test, out=report.append, clear_globs=False
    )
    assert result.attempted, f"{name} has no >>> lines"
    assert not result.failed, "".join(report)
    namespace.update(test.globs)  # `get_doctest` runs in a copy of the namespace.


@pytest.mark.parametrize("page", GUIDES)
def test_guide_examples_run(page: str) -> None:
    blocks: list[tuple[str, str]] = code_blocks(page)
    assert blocks
    namespace: dict[str, object] = {"__name__": f"docs.{page}"}
    for number, (language, block) in enumerate(blocks, start=1):
        # A pseudo-filename: the block's line numbers don't match the page's, so tools
        # that read source (Hypothesis does) must not look in the page itself.
        name: str = f"<{page}, example {number}>"
        if language == "pycon":
            run_doctest(block, namespace, name)
        else:
            exec(compile(block, name, "exec"), namespace)
    tests: list[Callable[[], object]] = [
        value
        for name, value in namespace.items()
        if name.startswith("test_") and callable(value)
    ]
    assert tests or page != "testing-sat-code.md"
    for test in tests:
        test()


@pytest.mark.parametrize("page", GUIDES)
def test_guide_variables_are_annotated(page: str) -> None:
    # One module per page, since a name needs its annotation only once.
    parser: doctest.DocTestParser = doctest.DocTestParser()
    source: str = "\n".join(
        block
        if language == "python"
        else "".join(example.source for example in parser.get_examples(block))
        for language, block in code_blocks(page)
    )
    assert not unannotated_variables(source)


def test_figures_are_up_to_date() -> None:
    folder: Path = DOCS / "assets" / "figures"
    figures: dict[str, Callable[[], str]] = runpy.run_path(str(folder / "generate.py"))[
        "FIGURES"
    ]
    assert {path.stem for path in folder.glob("*.svg")} == set(figures)
    for name, draw in figures.items():
        assert (folder / f"{name}.svg").read_text() == draw(), "run `just figures`"


def test_doctest_failures_are_reported() -> None:
    with pytest.raises(AssertionError, match="Expected"):
        run_doctest(">>> 1 + 1\n3\n", {}, "<wrong output>")
