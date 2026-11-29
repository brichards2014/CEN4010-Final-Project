# Contributing

## Setup
Follow the Setup section in the README.

## Workflow
- Create a branch from `main`.
- Keep each commit to one change with a clear message.
- Add or update tests for every behavior change.
- Run `python -m pytest -q` before opening a pull request.

## Rules that must not change without a design review
- The software proposes. People decide. Do not add an endpoint that sets a mapping or an outcome without a human action.
- Every state change writes an audit row.
- Items that fail the Citation Check stay hidden from reviewers.
- No real student data, credentials or keys in the repository.

## Style
Python 3.11, type hints on public functions, short functions, plain names.
