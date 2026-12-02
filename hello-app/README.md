# hello-app

A small Python sub-project inside the `hello-world` repository.

## Layout

```
hello-app/
├── pyproject.toml
├── src/hello_app/
│   ├── __init__.py
│   └── __main__.py     # command-line entry point
└── tests/
    └── test_greet.py
```

## Run it

```bash
cd hello-app
PYTHONPATH=src python -m hello_app            # Hello, world!
PYTHONPATH=src python -m hello_app --name Tony # Hello, Tony!
```

## Test it

```bash
cd hello-app
PYTHONPATH=src python -m unittest discover -s tests
```

Or install it in editable mode with `pip install -e .` and run `hello-app`.
