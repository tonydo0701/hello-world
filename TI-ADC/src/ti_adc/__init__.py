"""ti_adc: the TI-ADC package."""

__version__ = "0.1.0"


def greet(name: str = "world") -> str:
    """Return a friendly greeting for ``name``."""
    name = name.strip() or "world"
    return f"Hello, {name}!"
