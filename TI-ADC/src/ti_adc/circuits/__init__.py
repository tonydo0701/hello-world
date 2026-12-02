"""Transistor / block-level characterisation flow (netlist generation + ngspice).

Builds device- and block-level testbenches from a PDK adapter, runs them, and
extracts the numbers the system-level TI-ADC model needs (``extract.py``).
The full ADC / ADC core is deliberately NOT assembled here.
"""

from . import blocks, devices, extract, pdk, spice  # noqa: F401
