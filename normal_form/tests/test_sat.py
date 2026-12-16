#! /usr/bin/env python3.8


import pytest

from normal_form.cnf import Bool, cnf
from normal_form.sat import (
    cnf_bruteforce_satcheck,
    cnf_minisat_satcheck,
    cnf_pysat_satcheck,
    cnf_to_dimacs,
    generate_assignments,
)


def test_generate_assignments() -> None:
    assert {1: Bool.TRUE} in list(generate_assignments(cnf([[1]])))
    assert {1: Bool.FALSE} in list(generate_assignments(cnf([[1]])))
    assert {1: Bool.TRUE} in list(generate_assignments(cnf([[-1]])))
    assert {1: Bool.FALSE} in list(generate_assignments(cnf([[-1]])))
    assert list(generate_assignments(cnf([[Bool.TRUE]]))) == [{}]
    assert list(generate_assignments(cnf([[Bool.FALSE]]))) == [{}]
    assert {1: Bool.TRUE, 2: Bool.TRUE} in list(generate_assignments(cnf([[1, -2]])))
    assert {1: Bool.TRUE, 2: Bool.FALSE} in list(generate_assignments(cnf([[1, -2]])))
    assert {1: Bool.FALSE, 2: Bool.TRUE} in list(generate_assignments(cnf([[1, -2]])))
    assert {1: Bool.FALSE, 2: Bool.FALSE} in list(generate_assignments(cnf([[1, -2]])))
    assert list(generate_assignments(cnf([[1, -1]]))) == [{}]
    assert list(generate_assignments(cnf([[1, -1]]))) == [{}]
    with pytest.raises(ValueError):
        list(generate_assignments(cnf([[]])))


def test_cnf_bruteforce_satcheck() -> None:
    satchecker = cnf_bruteforce_satcheck
    assert satchecker(cnf([[Bool.TRUE]]))
    assert not satchecker(cnf([[Bool.FALSE]]))
    assert satchecker(cnf([[1]]))
    assert satchecker(cnf([[-1]]))
    assert satchecker(cnf([[1], [Bool.TRUE]]))
    assert not satchecker(cnf([[1], [Bool.FALSE]]))
    assert satchecker(cnf([[1, Bool.FALSE]]))
    assert not satchecker(cnf([[1], [-1]]))
    assert not satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]]))
    assert not satchecker(cnf([[1, 2], [-1, 2], [-2, 3], [-2, -3]]))
    assert not satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, 3], [-2, -3]]))


def test_cnf_pysat_satcheck() -> None:
    satchecker = cnf_pysat_satcheck
    assert satchecker(cnf([[Bool.TRUE]]))
    assert not satchecker(cnf([[Bool.FALSE]]))
    assert satchecker(cnf([[1]]))
    assert satchecker(cnf([[-1]]))
    assert satchecker(cnf([[1], [Bool.TRUE]]))
    assert not satchecker(cnf([[1], [Bool.FALSE]]))
    assert satchecker(cnf([[1, Bool.FALSE]]))
    assert not satchecker(cnf([[1], [-1]]))
    assert not satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]]))
    assert not satchecker(cnf([[1, 2], [-1, 2], [-2, 3], [-2, -3]]))
    assert not satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, 3], [-2, -3]]))


def test_cnf_minisat_satcheck() -> None:
    satchecker = cnf_minisat_satcheck
    assert satchecker(cnf([[Bool.TRUE]]))
    assert not satchecker(cnf([[Bool.FALSE]]))
    assert satchecker(cnf([[1]]))
    assert satchecker(cnf([[-1]]))
    assert satchecker(cnf([[1], [Bool.TRUE]]))
    assert not satchecker(cnf([[1], [Bool.FALSE]]))
    assert satchecker(cnf([[1, Bool.FALSE]]))
    assert not satchecker(cnf([[1], [-1]]))
    assert not satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, -2]]))
    assert not satchecker(cnf([[1, 2], [-1, 2], [-2, 3], [-2, -3]]))
    assert not satchecker(cnf([[1, 2], [1, -2], [-1, 2], [-1, 3], [-2, -3]]))


def test_cnf_to_dimacs() -> None:
    # Each clause is one line of space-separated literals ending in 0.
    assert sorted(cnf_to_dimacs(cnf([[1, -2]])).split()) == ["-2", "0", "1"]
    lines = cnf_to_dimacs(cnf([[1, 2], [-3]])).split("\n")
    assert sorted(sorted(line.split()) for line in lines) == [["-3", "0"], ["0", "1", "2"]]
    # Bool literals are reduced away first.
    assert cnf_to_dimacs(cnf([[1, Bool.FALSE]])) == "1 0"
    # A Cnf that reduces to TRUE is empty; one that reduces to FALSE is the empty clause.
    assert cnf_to_dimacs(cnf([[Bool.TRUE]])) == ""
    assert cnf_to_dimacs(cnf([[1, -1]])) == ""
    assert cnf_to_dimacs(cnf([[Bool.FALSE]])) == "0"
    assert cnf_to_dimacs(cnf([[1], [Bool.FALSE]])) == "0"
