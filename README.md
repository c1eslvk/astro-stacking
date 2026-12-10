# Astronomical Frame Selection

Master’s thesis topic

> Analiza wpływu metod i parametrów selekcji klatek na jakość obrazów astronomicznych uzyskiwanych metodą stackowania

## Development setup

Install Python 3.12, Git, and uv. From the project root, run:

```powershell
uv sync --locked
```

uv creates the isolated `.venv` environment and installs the development dependencies from `uv.lock`. Use `uv run` to run commands in that environment.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Run `uv run ruff format .` to apply formatting. pytest reports that no tests were collected until the project has tests.

Keep raw research files in an ignored location such as `data/raw/` and generated experiment results in `results/`. Use these locations for large images in formats such as PNG that Git does not ignore by extension.
