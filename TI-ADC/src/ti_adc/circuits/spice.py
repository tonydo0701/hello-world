"""Minimal netlist container + ngspice batch runner with ASCII result parsing."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

import numpy as np

NGSPICE = os.environ.get("NGSPICE", "ngspice")

# Netlist capture: every rendered netlist is also written here (if set).
SAVE_DIR: Optional[str] = os.environ.get("TIADC_SAVE_NETLISTS") or None
# Emit-only: write netlists, do not simulate (for PDKs that live elsewhere).
EMIT_ONLY = False


class EmitOnly(Exception):
    """Raised by :func:`run` in emit-only mode after the netlist is written."""


def _save(net: "Netlist", text: str) -> None:
    if not SAVE_DIR:
        return
    os.makedirs(SAVE_DIR, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in net.title)[:120]
    with open(os.path.join(SAVE_DIR, safe + ".cir"), "w") as fh:
        fh.write(text)


@dataclass
class Netlist:
    """Title + circuit lines + an ngspice ``.control`` block.

    The circuit part is plain SPICE (portable to HSPICE / Spectre-in-SPICE-mode);
    only ``control`` is ngspice specific.  ``outputs`` maps a result-file name to
    the vectors written there with ``wrdata``.
    """

    title: str
    circuit: list[str] = field(default_factory=list)
    control: list[str] = field(default_factory=list)
    outputs: dict = field(default_factory=dict)    # fname -> [vector, ...]

    def add(self, *lines: str) -> "Netlist":
        for ln in lines:
            self.circuit.extend(ln.strip("\n").split("\n"))
        return self

    def ctl(self, *lines: str) -> "Netlist":
        self.control.extend(lines)
        return self

    def write(self, fname: str, vectors: Sequence[str]) -> "Netlist":
        self.outputs[fname] = list(vectors)
        self.control.append(f"wrdata {fname} " + " ".join(vectors))
        return self

    def render(self) -> str:
        return "\n".join([f"* {self.title}", *self.circuit, ".control", "set wr_singlescale",
                          "set wr_vecnames", "set filetype=ascii", *self.control, ".endc", ".end", ""])


@dataclass
class SimResult:
    data: dict                 # fname -> {vector: np.ndarray}; first column is the scale
    log: str
    netlist: str
    ok: bool

    def __getitem__(self, fname):
        return self.data[fname]


def _parse_wrdata(path: str) -> dict:
    with open(path) as fh:
        header = fh.readline().split()
        rows = [ln.split() for ln in fh if ln.strip()]
    arr = np.array(rows, dtype=float) if rows else np.zeros((0, len(header)))
    return {h: arr[:, i] for i, h in enumerate(header)}


def run(net: Netlist, keep_dir: Optional[str] = None, timeout: float = 900) -> SimResult:
    """Run one netlist in batch mode; parse every ``wrdata`` file."""
    _save(net, net.render())
    if EMIT_ONLY:
        raise EmitOnly(net.title)
    if shutil.which(NGSPICE) is None:
        raise RuntimeError("ngspice not found (set NGSPICE=/path/to/ngspice)")
    work = keep_dir or tempfile.mkdtemp(prefix="tiadc_")
    os.makedirs(work, exist_ok=True)
    text = net.render()
    cir = os.path.join(work, "tb.cir")
    with open(cir, "w") as fh:
        fh.write(text)
    p = subprocess.run([NGSPICE, "-b", "tb.cir"], cwd=work, capture_output=True, text=True,
                       timeout=timeout)
    log = p.stdout + p.stderr
    data = {}
    ok = p.returncode == 0
    for fname in net.outputs:
        fp = os.path.join(work, fname)
        if os.path.exists(fp):
            data[fname] = _parse_wrdata(fp)
        else:
            ok = False
    if keep_dir is None:
        shutil.rmtree(work, ignore_errors=True)
    if not ok:
        tail = "\n".join(ln for ln in log.splitlines() if "rror" in ln)[-2000:]
        raise RuntimeError(f"ngspice failed for '{net.title}':\n{tail or log[-2000:]}")
    return SimResult(data, log, text, ok)


def run_many(nets: Iterable[Netlist], workers: int = os.cpu_count() or 1) -> list[SimResult]:
    nets = list(nets)
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(run, nets))
