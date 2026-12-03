# Contributing to shopifyql

Thanks for your interest in contributing! We welcome issues and pull requests to make this library better for everyone.

By participating in this project, you agree to abide by our [Code of Conduct](./CODE_OF_CONDUCT.md).

## How to contribute

- Open an issue describing the bug fix or feature you’d like to work on.
- For small fixes, feel free to open a pull request directly and reference the issue if one exists.

## Development setup

This project targets Python 3.11+.

Using uv (the `test` and `lint` dependency groups hold pytest, ruff and pyright; uv also installs the default `dev` group):

```bash
uv venv
uv sync --group test --group lint
```

Using pip (pip 25.1 or later, for `--group`):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e . --group test --group lint
```

## Testing

```bash
uv run pytest -q  # or `pytest -q` in the activated virtualenv
```

## Linting & type checking

```bash
uv run ruff check .  # or `ruff check .` in the activated virtualenv
uv run pyright  # or `pyright` in the activated virtualenv
```

## Release process

- We follow semantic versioning.
- A release changes the version in `pyproject.toml` and adds its entry to `CHANGELOG.md`.
- A maintainer publishes the release from `main` with the `Publish to PyPI` workflow (`.github/workflows/publish.yml`). The workflow builds the sdist and the wheel and uploads them with [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/), so nobody holds a PyPI token. PyPI shows where each file was built.

## License

By contributing, you agree that your contributions will be licensed under the terms of the [MIT License](./LICENSE.md).
