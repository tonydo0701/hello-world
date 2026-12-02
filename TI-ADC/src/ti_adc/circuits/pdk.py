"""PDK adapter layer.

Every netlist generator in :mod:`ti_adc.circuits` talks to a :class:`Pdk`
object instead of hard-coding device names, so the same topology scripts run on
any process once an adapter exists:

* :data:`SKY130` - SkyWater 130 nm open PDK (Apache-2.0).  Fully wired and
  validated with ngspice; used here to demonstrate and test the flow with
  *real* foundry corner and mismatch statistics.
* :func:`gf22fdx_template` / :func:`finfet12_template` - adapters for the
  target processes.  Device/model names and library sections are
  PLACEHOLDERS: fill them from your PDK documentation and point ``lib_file``
  at the model library on your own machine.  Nothing proprietary lives here.

The adapter is the only place that knows:

* how to include the model library for a corner (``.lib file section``),
* which library sections give mismatch / global Monte-Carlo,
* how to instantiate a MOSFET (W/L vs fin count, terminals, back gate),
* how to instantiate a unit capacitor (MIM / MOM),
* the internal instance name used to read small-signal parameters.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field, replace
from typing import Optional


@dataclass
class MosTemplate:
    model: str                     # subckt / model name
    internal: Optional[str] = None  # ngspice path to the BSIM instance, '{inst}' = instance name
    width_mode: str = "w"          # "w" (planar / FDSOI) or "nfin" (FinFET)
    fin_pitch_um: float = 0.0      # effective width per fin [um] (FinFET only)
    back_gate: bool = False        # FDSOI: 5th terminal (back gate) is used
    extra: str = ""                # extra instance parameters (e.g. "nf=1")
    l_unit: float = 1e-6           # PDK length unit relative to metres (um -> 1e-6)
    max_w_um: float = 0.0          # >0: split wider devices into parallel copies (m=)
    mult_param: str = "m"


@dataclass
class CapTemplate:
    model: str
    density_f_per_um2: float       # nominal areal density [F/um^2] (for sizing only)
    terminals: str = "c0 c1"       # pin order understood by the model
    three_terminal: bool = False   # MOM caps with a substrate pin
    fixed_size: Optional[tuple] = None  # (w, l) for fixed-geometry cells


@dataclass
class Pdk:
    name: str
    lib_file: str
    vdd: float
    lmin_um: float
    nmos: MosTemplate
    pmos: MosTemplate
    nmos_lvt: Optional[MosTemplate] = None
    pmos_lvt: Optional[MosTemplate] = None
    cap_mim: Optional[CapTemplate] = None
    cap_mom: Optional[CapTemplate] = None
    mos_corners: dict = field(default_factory=dict)        # name -> lib section
    rc_corners: dict = field(default_factory=dict)         # name -> lib section
    mismatch_suffix: str = "_mm"                           # section + suffix = with local mismatch
    global_mc_section: Optional[str] = None
    extra_includes: list = field(default_factory=list)     # paths relative to lib_file's dir
    simulator: str = "ngspice"
    wmin_um: float = 0.0                                   # minimum device width
    validated: bool = False
    notes: str = ""

    # ------------------------------------------------------------------
    def available(self) -> bool:
        return bool(self.lib_file) and os.path.exists(self.lib_file)

    def header(self, corner: str = "tt", mismatch: bool = False, temp: float = 27.0,
               seed: Optional[int] = None) -> str:
        sec = self.mos_corners.get(corner, self.rc_corners.get(corner, corner))
        if mismatch:
            sec += self.mismatch_suffix
        lines = [f'.lib "{self.lib_file or "<MODEL_LIB_PATH>"}" {sec}']
        base = os.path.dirname(self.lib_file)
        lines += [f'.include "{os.path.join(base, inc)}"' for inc in self.extra_includes]
        lines.append(f".temp {temp:g}")
        if seed is not None:
            lines.append(f".option seed={int(seed)}")
        return "\n".join(lines)

    def _mos_tpl(self, kind: str) -> MosTemplate:
        tpl = {"n": self.nmos, "p": self.pmos, "nlvt": self.nmos_lvt, "plvt": self.pmos_lvt}[kind]
        if tpl is None:
            raise ValueError(f"{self.name}: no '{kind}' device defined")
        return tpl

    def mos(self, inst: str, d: str, g: str, s: str, b: str, w_um: float, l_um: float,
            kind: str = "n", nf: int = 1, bg: str = "0") -> str:
        """One MOSFET instance line (``inst`` without the leading X)."""
        t = self._mos_tpl(kind)
        nodes = f"{d} {g} {s} {b}" + (f" {bg}" if t.back_gate else "")
        if t.width_mode == "nfin":
            nfin = max(1, round(w_um / t.fin_pitch_um))
            size = f"nfin={nfin} l={l_um:g}"
        else:
            m = max(1, math.ceil(w_um / t.max_w_um - 1e-9)) if t.max_w_um else 1
            size = f"w={w_um / m:.6g} l={l_um:g}" + (f" {t.mult_param}={m}" if m > 1 else "")
        nf_s = f" nf={nf}" if nf > 1 else ""
        return f"x{inst} {nodes} {t.model} {size}{nf_s} {t.extra}".rstrip()

    def mos_param(self, inst: str, kind: str, param: str) -> Optional[str]:
        t = self._mos_tpl(kind)
        if not t.internal:
            return None
        return f"@{t.internal.format(inst=inst)}[{param}]"

    def cap(self, inst: str, a: str, b: str, w_um: float, l_um: float, kind: str = "mim",
            sub: str = "0", mult: int = 1) -> str:
        t = self.cap_mim if kind == "mim" else self.cap_mom
        if t is None:
            raise ValueError(f"{self.name}: no '{kind}' capacitor defined")
        nodes = f"{a} {b}" + (f" {sub}" if t.three_terminal else "")
        if t.fixed_size:
            # fixed cell: build larger caps from parallel cells (independent mismatch draws)
            return "\n".join(f"x{inst}{'' if mult == 1 else f'_{j}'} {nodes} {t.model}"
                             for j in range(mult))
        return f"x{inst} {nodes} {t.model} w={w_um:g} l={l_um:g}" + (f" mf={mult}" if mult > 1 else "")


# --------------------------------------------------------------------------
# SkyWater 130 nm (open, validated)
# --------------------------------------------------------------------------
def _sky130_lib() -> str:
    return os.environ.get("SKY130_LIB", "")


def sky130(lib_file: Optional[str] = None) -> Pdk:
    lib = lib_file or _sky130_lib()

    def mos(model):
        return MosTemplate(model=model, internal="m.x{inst}.m" + model, max_w_um=50.0)

    return Pdk(
        name="sky130",
        lib_file=lib,
        vdd=1.8,
        lmin_um=0.15,
        nmos=mos("sky130_fd_pr__nfet_01v8"),
        pmos=mos("sky130_fd_pr__pfet_01v8"),
        nmos_lvt=mos("sky130_fd_pr__nfet_01v8_lvt"),
        pmos_lvt=mos("sky130_fd_pr__pfet_01v8_lvt"),
        cap_mim=CapTemplate("sky130_fd_pr__cap_mim_m3_1", 2.0e-15),
        cap_mom=CapTemplate("sky130_fd_pr__cap_vpp_02p4x04p6_m1m2_noshield", 4.37e-15 / (2.4 * 4.6),
                            three_terminal=True, fixed_size=(2.4, 4.6)),
        mos_corners={"tt": "tt", "ff": "ff", "ss": "ss", "fs": "fs", "sf": "sf"},
        rc_corners={"rc_typ": "tt", "rc_hh": "hh", "rc_ll": "ll"},
        global_mc_section="mc",
        wmin_um=0.42,
        extra_includes=["capacitors/sky130_fd_pr__model__cap_vpp.model.spice"],
        validated=True,
        notes="SkyWater SKY130 open PDK (Apache-2.0); 1.8 V core devices. "
              "Used to validate the flow with real corner/mismatch models.",
    )


# --------------------------------------------------------------------------
# Target processes: TEMPLATES (fill in from your PDK; not validated here)
# --------------------------------------------------------------------------
def gf22fdx_template(lib_file: str = "") -> Pdk:
    """22 nm FD-SOI adapter skeleton.

    PLACEHOLDERS - replace with the names in your PDK's device list:
    model names, back-gate terminal convention, corner/mismatch library
    sections and the internal instance path for op-point parameters.
    FD-SOI devices have a 5th (back-gate / well) terminal: ``back_gate=True``.
    """
    return Pdk(
        name="22FDSOI-template",
        lib_file=lib_file or os.environ.get("FDSOI22_LIB", ""),
        vdd=0.8,
        lmin_um=0.020,
        nmos=MosTemplate(model="<NFET_SLVT_MODEL>", back_gate=True, internal=None),
        pmos=MosTemplate(model="<PFET_SLVT_MODEL>", back_gate=True, internal=None),
        cap_mom=CapTemplate("<MOM_CAP_MODEL>", 1.0e-15),
        mos_corners={"tt": "<TT_SECTION>", "ff": "<FF_SECTION>", "ss": "<SS_SECTION>",
                     "fs": "<FS_SECTION>", "sf": "<SF_SECTION>"},
        mismatch_suffix="<MISMATCH_SUFFIX_OR_SECTION>",
        simulator="spectre-or-hspice",
        notes="Template only: fill names from the PDK; run on the machine that holds the PDK.",
    )


def finfet12_template(lib_file: str = "") -> Pdk:
    """12 nm FinFET adapter skeleton: width is quantised in fins."""
    return Pdk(
        name="12FinFET-template",
        lib_file=lib_file or os.environ.get("FINFET12_LIB", ""),
        vdd=0.8,
        lmin_um=0.014,
        nmos=MosTemplate(model="<NFET_LVT_MODEL>", width_mode="nfin", fin_pitch_um=0.048),
        pmos=MosTemplate(model="<PFET_LVT_MODEL>", width_mode="nfin", fin_pitch_um=0.048),
        cap_mom=CapTemplate("<MOM_CAP_MODEL>", 1.0e-15),
        mos_corners={"tt": "<TT_SECTION>", "ff": "<FF_SECTION>", "ss": "<SS_SECTION>",
                     "fs": "<FS_SECTION>", "sf": "<SF_SECTION>"},
        mismatch_suffix="<MISMATCH_SUFFIX_OR_SECTION>",
        simulator="spectre-or-hspice",
        notes="Template only: fill names from the PDK; run on the machine that holds the PDK.",
    )


def with_lib(pdk: Pdk, lib_file: str) -> Pdk:
    return replace(pdk, lib_file=lib_file)
