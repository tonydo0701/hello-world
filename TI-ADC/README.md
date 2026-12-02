# TI-ADC

The TI-ADC Python sub-project inside the `hello-world` repository.

## Layout

```
TI-ADC/
├── pyproject.toml
├── src/ti_adc/
│   ├── __init__.py
│   └── __main__.py     # command-line entry point
└── tests/
    └── test_greet.py
```

## Run it

```bash
cd TI-ADC
PYTHONPATH=src python -m ti_adc            # Hello, world!
PYTHONPATH=src python -m ti_adc --name Tony # Hello, Tony!
```

## Test it

```bash
cd TI-ADC
PYTHONPATH=src python -m unittest discover -s tests
```

Or install it in editable mode with `pip install -e .` and run `ti-adc`.
