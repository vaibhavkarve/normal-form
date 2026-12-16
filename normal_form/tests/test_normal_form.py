import importlib.metadata

from normal_form import __version__


def test_version() -> None:
    assert __version__ == importlib.metadata.version("normal-form")
