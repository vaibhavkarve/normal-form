<!-- Written by catalogue/build.py. Run `just catalogue` to change it. -->

# Catalogue of minimally unsatisfiable CNFs

A CNF is [minimally unsatisfiable](theory.md#terms-that-are-not-standard-everywhere)
if it is unsatisfiable, but removing any clause makes it satisfiable. Every
unsatisfiable CNF contains one. This page lists them up to renaming and flipping
variables: one CNF stands for all those that differ only in this way.

The list is complete for up to 3 variables. [Counting CNFs](counting.md#minimally-unsatisfiable-cnfs)
plots some of them.

## Download

[`minimally-unsatisfiable.jsonl`](https://github.com/vaibhavkarve/normal-form/blob/main/catalogue/minimally-unsatisfiable.jsonl)
has one CNF per line, in [JSON Lines](https://jsonlines.org/):

```json
{"id": "mu-2-3-1", "n": 2, "m": 3, "clauses": [[-2], [-1], [1, 2]], "automorphisms": 2}
```

| Field | Meaning |
| --- | --- |
| `id` | A name that stays the same when the catalogue is built again |
| `n` | The number of variables |
| `m` | The number of clauses |
| `clauses` | The clauses. A negative number is a negated variable |
| `automorphisms` | How many renamings and flips leave the CNF unchanged |

## Build a larger one

In a copy of the repository, this command adds the classes with 4 variables, and
writes each CNF as a [DIMACS](dimacs.md) file too:

```shell
uv run python catalogue/build.py --max-n 4 --out build --dimacs build/dimacs
```

## How many there are

| Variables | Classes | By number of clauses |
| --- | --- | --- |
| 1 | 1 | 2 clauses: 1 |
| 2 | 3 | 3 clauses: 2, 4 clauses: 1 |
| 3 | 39 | 4 clauses: 10, 5 clauses: 12, 6 clauses: 13, 7 clauses: 3, 8 clauses: 1 |

## 1 variable

| ID | CNF | Symmetries |
| --- | --- | --- |
| `mu-1-2-1` | $(\neg 1) \wedge (1)$ | 2 |

## 2 variables

| ID | CNF | Symmetries |
| --- | --- | --- |
| `mu-2-3-1` | $(\neg 2) \wedge (\neg 1) \wedge (1 \vee 2)$ | 2 |
| `mu-2-3-2` | $(\neg 2) \wedge (\neg 1 \vee 2) \wedge (1 \vee 2)$ | 2 |
| `mu-2-4-1` | $(\neg 1 \vee \neg 2) \wedge (1 \vee \neg 2) \wedge (\neg 1 \vee 2) \wedge (1 \vee 2)$ | 8 |

## 3 variables

| ID | CNF | Symmetries |
| --- | --- | --- |
| `mu-3-4-1` | $(\neg 3) \wedge (\neg 2) \wedge (\neg 1) \wedge (1 \vee 2 \vee 3)$ | 6 |
| `mu-3-4-2` | $(\neg 3) \wedge (\neg 2) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 4 |
| `mu-3-4-3` | $(\neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (1 \vee 3) \wedge (2 \vee 3)$ | 2 |
| `mu-3-4-4` | $(\neg 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1) \wedge (2 \vee 3)$ | 1 |
| `mu-3-4-5` | $(\neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-4-6` | $(\neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-4-7` | $(\neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee 3) \wedge (1 \vee 3)$ | 8 |
| `mu-3-4-8` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee 3) \wedge (1 \vee 3) \wedge (2)$ | 2 |
| `mu-3-4-9` | $(\neg 1 \vee \neg 3) \wedge (\neg 2 \vee 3) \wedge (1) \wedge (2)$ | 2 |
| `mu-3-4-10` | $(2 \vee \neg 3) \wedge (\neg 2) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 3)$ | 1 |
| `mu-3-5-1` | $(\neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-5-2` | $(\neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 8 |
| `mu-3-5-3` | $(\neg 2 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1) \wedge (2 \vee 3)$ | 4 |
| `mu-3-5-4` | $(\neg 2 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-5-5` | $(\neg 2 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 2) \wedge (1 \vee 3)$ | 1 |
| `mu-3-5-6` | $(\neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee 3) \wedge (2 \vee 3)$ | 1 |
| `mu-3-5-7` | $(\neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-5-8` | $(\neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 4 |
| `mu-3-5-9` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee 2) \wedge (\neg 1 \vee 3) \wedge (1 \vee 2) \wedge (1 \vee 3)$ | 4 |
| `mu-3-5-10` | $(1 \vee \neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1) \wedge (2 \vee 3)$ | 2 |
| `mu-3-5-11` | $(\neg 1 \vee 2 \vee \neg 3) \wedge (1 \vee \neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (1 \vee \neg 2 \vee 3) \wedge (2 \vee 3)$ | 6 |
| `mu-3-5-12` | $(1 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (\neg 2 \vee 3) \wedge (2 \vee 3)$ | 2 |
| `mu-3-6-1` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee 2) \wedge (1 \vee 3) \wedge (2 \vee 3)$ | 2 |
| `mu-3-6-2` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee 2 \vee \neg 3) \wedge (1 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee 3) \wedge (2 \vee 3)$ | 2 |
| `mu-3-6-3` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (1 \vee 2) \wedge (2 \vee 3)$ | 1 |
| `mu-3-6-4` | $(\neg 2 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2) \wedge (\neg 1 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-6-5` | $(\neg 2 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2) \wedge (\neg 1 \vee 3) \wedge (2 \vee 3)$ | 2 |
| `mu-3-6-6` | $(\neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 1 |
| `mu-3-6-7` | $(\neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 4 |
| `mu-3-6-8` | $(\neg 1 \vee \neg 2 \vee \neg 3) \wedge (1 \vee \neg 2 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 8 |
| `mu-3-6-9` | $(\neg 1 \vee \neg 2 \vee \neg 3) \wedge (1 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee 3) \wedge (2 \vee 3)$ | 4 |
| `mu-3-6-10` | $(1 \vee \neg 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 3)$ | 4 |
| `mu-3-6-11` | $(\neg 1 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee \neg 2) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-6-12` | $(1 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-6-13` | $(1 \vee \neg 3) \wedge (2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (\neg 2 \vee 3) \wedge (\neg 1 \vee 3) \wedge (1 \vee 2)$ | 12 |
| `mu-3-7-1` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 6 |
| `mu-3-7-2` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 2 |
| `mu-3-7-3` | $(\neg 2 \vee \neg 3) \wedge (\neg 1 \vee 2 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 4 |
| `mu-3-8-1` | $(\neg 1 \vee \neg 2 \vee \neg 3) \wedge (1 \vee \neg 2 \vee \neg 3) \wedge (\neg 1 \vee 2 \vee \neg 3) \wedge (1 \vee 2 \vee \neg 3) \wedge (\neg 1 \vee \neg 2 \vee 3) \wedge (1 \vee \neg 2 \vee 3) \wedge (\neg 1 \vee 2 \vee 3) \wedge (1 \vee 2 \vee 3)$ | 48 |
