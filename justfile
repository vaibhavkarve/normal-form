#!/usr/bin/env just --justfile
# We use this justfile to organize frequently-run commands and recipes
# in one place.
# To use this justfile, you must install "just" from
# [[https://github.com/casey/just]]. After that, run the "just"
# command from a terminal or command prompt to see a list of available recipes.
# Use bash to execute backticked lines.

set shell := ["bash", "-uc"]

# (Default) list all the just recipes.
list:
    @just --list

# Check that uv is installed and the lockfile is up to date.
check-py:
    uv --version
    uv lock --check
    uv run python --version

# Install the project and all dev dependencies into .venv.
install:
    uv sync
    # Consider running "just test" for testing the project.

# Update dependencies (for package devs only).
update:
    uv lock --upgrade
    uv sync

# Lint and check formatting with ruff.
lint:
    uv run ruff check .
    uv run ruff format --check .

# Auto-fix lint issues and reformat the code with ruff.
fmt:
    uv run ruff check --fix .
    uv run ruff format .

# Typecheck the code using ty.
typecheck files="":
    uv run ty check {{ files }}
    # Consider running "just lint" for linting the code.


# Run all the tests.
test flags="--cov-report term-missing --cov=normal_form -n auto":
    # Helpful command for debugging: just test "-x --ff -v -s --pdb"
    uv run pytest {{ flags }}
    # Consider running "just typecheck" for statically checking types.

# Run the "if __name__ == "__main__" block of all the scripts.
mains:
    uv run python -m normal_form.cnf
    uv run python -m normal_form.sat

# Remove cache files.
clean:
    rm -rf **/__pycache__
    rm -rf normal_form/__pycache__
    rm -rf normal_form/test/__pycache__

# Create etags for Emacs navigation.
tags:
    etags normal_form/*.py

ORG_FILES := "benchmarking.org"
TEX_FILES := "benchmarking.tex"
PY_FILES := ""

# Convert org file to tex file using emacs script `lisp_code.el`
org2tex:
    cd benchmarking && emacs -l lisp_code.el --batch {{ ORG_FILES }} -f org-latex-export-to-latex --kill

# Convert tex file to pdf file using latexmk.
tex2pdf:
    cd benchmarking && latexmk -pdflatex=lualatex -pdf -shell-escape {{ TEX_FILES }}

# Convert org file to python and compare with direct-python copy.
org2py:
    emacs --batch {{ ORG_FILES }} -f org-babel-tangle --kill
    git diff {{ ORG_FILES }} {{ PY_FILES }}

# Create website docs and serve on localhost.
docs:
    org-weave -E emacs README.org > README.md
    just _write_md
    -uv run mkdocs serve

# Create website docs and push to github-pages.
publish:
    # Run `just docs` if you need to debug this command.
    just _write_md
    uv run mkdocs gh-deploy --force

# Write the markdown files.
_write_md:
    #!/usr/bin/env bash
    for file in `ls normal_form/*.py`; do
      base=$(basename -- $file .py)
      if [ "$base" = "__init__" ]; then
        continue
      fi
      echo "## $base.py" > docs/$base".md"
      echo "::: normal_form.$base" >> docs/$base".md"
    done

# Bump package version, tag on git, and push package to PyPI.
pypi type="patch":
    # Check if pyroject.toml has already been modified.
    git diff --exit-code pyproject.toml && exit
    # Bump package version in pyproject.toml.
    uv version --bump {{ type }}
    # Commit the pyproject.toml and uv.lock files.
    git add pyproject.toml uv.lock
    git commit -m "bump package version"
    # Create lightweight git tag.
    git tag `uv version --short`
    git push origin `uv version --short`
    # Build and publish to PyPI (reads UV_PUBLISH_TOKEN).
    uv build
    uv publish

export_md:
	emacsclient -e ''

_badges:
	uv run python -m make_badges
