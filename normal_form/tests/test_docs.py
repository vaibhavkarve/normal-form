"""Run the Python examples of the docs' guide pages, so they can't drift from the code."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest

DOCS: Path = Path(__file__).resolve().parents[2] / "docs"
GUIDES: list[str] = ["testing-sat-code.md"]
PYTHON_BLOCK: re.Pattern[str] = re.compile(r"^```python\n(.*?)^```$", re.DOTALL | re.MULTILINE)


@pytest.mark.parametrize("page", GUIDES)
def test_guide_examples_run(page: str) -> None:
    blocks: list[str] = PYTHON_BLOCK.findall((DOCS / page).read_text())
    assert blocks
    namespace: dict[str, object] = {"__name__": f"docs.{page}"}
    for number, block in enumerate(blocks, start=1):
        # A pseudo-filename: the block's line numbers don't match the page's, so tools
        # that read source (Hypothesis does) must not look in the page itself.
        exec(compile(block, f"<{page}, example {number}>", "exec"), namespace)
    tests: list[Callable[[], object]] = [
        value
        for name, value in namespace.items()
        if name.startswith("test_") and callable(value)
    ]
    assert tests
    for test in tests:
        test()
