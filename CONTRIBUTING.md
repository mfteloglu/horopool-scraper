# Contributing

Thanks for contributing.

## Development Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Run Tests

```bash
python3 -m unittest discover -s tests -v
```

## Pull Request Guidelines

- Keep changes focused and minimal.
- Add or update tests for behavior changes.
- Preserve CLI backward compatibility where possible.
- Update `README.md` when flags or behavior change.

## Style

- Python 3.11+
- Type hints where practical
- Clear, short functions over clever code
