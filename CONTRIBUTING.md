# Contributing to Foldorg

Thanks for your interest in Foldorg. The project is an early-stage desktop application prototype, so focused bug reports and small, test-backed improvements are especially useful.

## Before opening an issue

- Search existing issues to avoid duplicates.
- Include your operating system and Python version.
- Include the exact steps to reproduce the behavior.
- Remove personal paths, filenames, and private file metadata from logs or screenshots.
- Never attach private documents or their contents.

## Development setup

1. Create a virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Run the application with `python main.py`.
4. Run core tests with `python -m unittest discover -s tests -v`.

## Pull requests

- Keep changes focused and explain the problem being solved.
- Add or update tests for changes to core processing or file operations.
- Do not introduce automatic file deletion or overwrite behavior.
- Do not make filesystem changes directly from UI widgets; route them through the core operation layer.
- Update documentation when behavior or architecture changes.
