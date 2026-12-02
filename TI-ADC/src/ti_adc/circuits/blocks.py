"""Block-level topologies + testbenches: switch, CDAC driver, logic (FO4), buffer, comparator.

Each block is a netlist *generator* parameterised by sizes and a PDK adapter,
plus testbenches that extract the numbers used by the system model.  The ADC
core / full TI-ADC is intentionally not assembled.

PVT plan used by :func:`pvt_cases`: all MOS corners at nominal T/VDD, T and VDD
extremes at TT, and the two worst combinations (SS/hot/low-VDD, FF/cold/high-VDD).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Optional

import numpy as np

from .. import metrics
from .pdk import Pdk
from .spice import Netlist, run, run_many


@dataclass(frozen=True)
class Pvt:
    corner: str = "tt"
    temp: float = 27.0
    vdd_scale: float = 1.0

    @property
    def label(self) -> str:
        return f"{self.corner}/{self.temp:g}C/{self.vdd_scale:.2f}VDD"


def pvt_cases() -> list[Pvt]:
    c = [Pvt(k) for k in ("tt", "ff", "ss", "fs", "sf")]
    c += [Pvt("tt", -40), Pvt("tt", 125), Pvt("tt", 27, 0.9), Pvt("tt", 27, 1.1)]
    c += [Pvt("ss", 125, 0.9), Pvt("ff", -40, 1.1)]
    return c


def _hdr(pdk: Pdk, pvt: Pvt, mismatch=False, seed=None) -> str:
    return pdk.header(pvt.corner, mismatch=mismatch, temp=pvt.temp, seed=seed)


def _first_cross(t, y, level, t_from=0.0, rising=True):
    m = t >= t_from
    t, y = t[m], y[m]
    s = (y >= level) if rising else (y <= level)
    idx = np.nonzero(s)[0]
    if idx.size == 0 or idx[0] == 0:
        return math.nan
    i = idx[0]
    return float(t[i - 1] + (level - y[i - 1]) * (t[i] - t[i - 1]) / (y[i] - y[i - 1]))


def _coherent_tone(f_target: float, n_fft: int = 512, cycles: int = 7):
    """Pick fs_rec so that `cycles` periods of f fill n_fft points exactly."""
    t_win = cycles / f_target
    return f_target, t_win / n_fft, t_win


# =====================================================================
# 1) Sampling switch
# =====================================================================
@dataclass
class SwitchDesign:
    style: str = "bootstrap"          # "nmos" | "cmos" | "bootstrap" (ideal bootstrap gate drive)
    w_um: float = 10.0
    l_um: Optional[float] = None       # None -> lmin
    cs: float = 100e-15                # sampling capacitor (ideal, isolates the switch)
    vcm: float = 0.5                   # input common mode [V]
    amp: float = 0.25                  # single-ended peak amplitude [V]


def _switch(pdk: Pdk, d: SwitchDesign, tag: str, a: str, b: str, clk: str, vdd: str) -> list[str]:
    l = d.l_um or pdk.lmin_um
    lines = []
    if d.style == "nmos":
        lines.append(pdk.mos(f"sw{tag}", b, clk, a, "0", d.w_um, l, "n"))
    elif d.style == "cmos":
        lines += [pdk.mos(f"sw{tag}", b, clk, a, "0", d.w_um, l, "n"),
                  f"eclkb{tag} clkb{tag} 0 {vdd} {clk} 1",
                  pdk.mos(f"swp{tag}", b, f"clkb{tag}", a, vdd, 2 * d.w_um, l, "p")]
    elif d.style == "bootstrap":
        # ideal bootstrap: V(gate) = V(in) + VDD when clk is high, 0 when low
        lines += [f"bboot{tag} g{tag} 0 v = v({clk})/v({vdd}) * (v({a}) + v({vdd}))",
                  pdk.mos(f"sw{tag}", b, f"g{tag}", a, "0", d.w_um, l, "n")]
    else:
        raise ValueError(d.style)
    return lines


@dataclass
class SwitchResult:
    design: SwitchDesign
    vin: np.ndarray
    ron: np.ndarray
    ron_cm: float
    bw: float
    tau: float
    hd2_dbc: float
    hd3_dbc: float
    sfdr_db: float
    hold_vin: np.ndarray = field(default_factory=lambda: np.zeros(0))
    hold_err: np.ndarray = field(default_factory=lambda: np.zeros(0))


def switch_char(pdk: Pdk, d: SwitchDesign, pvt: Pvt = Pvt(), f_in: float = 1e9,
                hold_points: int = 9) -> SwitchResult:
    vdd = pdk.vdd * pvt.vdd_scale
    # --- Ron(Vin) and BW in one netlist
    n = Netlist(f"switch {d.style} DC/AC {pvt.label}")
    n.add(_hdr(pdk, pvt), f"vsup vdd 0 {vdd}", "vck clk 0 dc 0", "vin a 0 dc 0 ac 1",
          "eb b2 a vdd 0 0.0005555556", "vm b2 b 0")          # b = a + 1 mV
    n.add(*_switch(pdk, d, "r", "a", "b", "vdd", "vdd"))
    n.add(f"vin2 a2 0 dc {d.vcm} ac 1", f"ccs cs 0 {d.cs}")
    n.add(*_switch(pdk, d, "t", "a2", "cs", "vdd", "vdd"))
    n.ctl(f"dc vin 0 {vdd:.4f} 0.01")
    n.write("ron.txt", ["i(vm)"])
    n.ctl("ac dec 40 1e6 1e12")
    n.write("ac.txt", ["vm(cs)"])
    # --- tracking distortion (switch on) - coherent record
    f, ts, tw = _coherent_tone(f_in)
    t0 = 5 * d.cs * 1e5 + 3 / f
    n2 = Netlist(f"switch {d.style} tran {pvt.label}")
    n2.add(_hdr(pdk, pvt), f"vsup vdd 0 {vdd}",
           f"vin a 0 sin({d.vcm} {d.amp} {f})", f"ccs cs 0 {d.cs}")
    n2.add(*_switch(pdk, d, "t", "a", "cs", "vdd", "vdd"))
    n2.ctl(f"tran {ts:.4e} {t0 + tw:.4e} {t0:.4e} {ts / 4:.4e}", "linearize v(cs)")
    n2.write("tr.txt", ["v(cs)"])
    # --- hold error vs Vin (charge injection + clock feedthrough), one instance per level
    vins = np.linspace(d.vcm - d.amp, d.vcm + d.amp, hold_points)
    n3 = Netlist(f"switch {d.style} hold {pvt.label}")
    n3.add(_hdr(pdk, pvt), f"vsup vdd 0 {vdd}", f"vck clk 0 pwl(0 {vdd} 1n {vdd} 1.02n 0)")
    for i, v in enumerate(vins):
        n3.add(f"vh{i} a{i} 0 {v:.5f}", f"ch{i} h{i} 0 {d.cs}")
        n3.add(*_switch(pdk, d, f"h{i}", f"a{i}", f"h{i}", "clk", "vdd"))
    n3.ctl("tran 1p 1.6n")
    n3.write("hold.txt", [f"v(h{i})" for i in range(hold_points)])

    r1, r2, r3 = run_many([n, n2, n3], workers=3)
    dd = r1["ron.txt"]
    vin = list(dd.values())[0]
    ron = 1e-3 / np.maximum(np.abs(list(dd.values())[1]), 1e-15)
    ron_cm = float(np.interp(d.vcm, vin, ron))
    ac = r1["ac.txt"]
    fa, mag = list(ac.values())[0], list(ac.values())[1]
    bw = float(np.interp(3.0103, -20 * np.log10(np.maximum(mag, 1e-12)), fa))
    y = list(r2["tr.txt"].values())[1]
    y = y[-512:] if y.size >= 512 else y
    m = metrics.analyze(y - y.mean(), 7, d.amp, n_harmonics=5)
    p = metrics.power_spectrum(y - y.mean())
    hd2 = 10 * math.log10(max(p[14], 1e-30) / p[7])
    hd3 = 10 * math.log10(max(p[21], 1e-30) / p[7])
    h = r3["hold.txt"]
    held = np.array([list(h.values())[1 + i][-1] for i in range(hold_points)])
    return SwitchResult(d, vin, ron, ron_cm, bw, ron_cm * d.cs, hd2, hd3, m.sfdr_db, vins, held - vins)


# =====================================================================
# 2) Inverter: FO4 delay (logic speed) and CDAC driver settling
# =====================================================================
def _inv(pdk: Pdk, tag, a, y, vdd, wn, l=None, ratio=2.0):
    l = l or pdk.lmin_um
    return [pdk.mos(f"n{tag}", y, a, "0", "0", wn, l, "n"),
            pdk.mos(f"p{tag}", y, a, vdd, vdd, ratio * wn, l, "p")]


def fo4_delay(pdk: Pdk, pvt: Pvt = Pvt(), wn: float = 0.42) -> float:
    """Average FO4 inverter delay (stage 3 of a 5-stage FO4 chain)."""
    vdd = pdk.vdd * pvt.vdd_scale
    n = Netlist(f"FO4 {pvt.label}")
    n.add(_hdr(pdk, pvt), f"vsup vdd 0 {vdd}", f"vin n0 0 pulse(0 {vdd} 100p 20p 20p 1n 2n)")
    w = wn
    for s in range(5):
        n.add(*_inv(pdk, f"s{s}", f"n{s}", f"n{s + 1}", "vdd", w))
        w *= 4
    n.add(*_inv(pdk, "load", "n5", "n6", "vdd", w))
    n.ctl("tran 0.5p 2.2n", "linearize v(n2) v(n3)")
    n.write("fo4.txt", ["v(n2)", "v(n3)"])
    d = run(n)["fo4.txt"]
    t, a, b = (list(d.values())[i] for i in range(3))
    vm = vdd / 2
    # n2 falls then rises (two inversions after a rising input); average both edges
    t_a_r = _first_cross(t, a, vm, 0, rising=True)
    t_b_f = _first_cross(t, b, vm, t_a_r if math.isfinite(t_a_r) else 0, rising=False)
    t_a_f = _first_cross(t, a, vm, 1.1e-9, rising=False)
    t_b_r = _first_cross(t, b, vm, t_a_f if math.isfinite(t_a_f) else 1.1e-9, rising=True)
    return float(np.nanmean([t_b_f - t_a_r, t_b_r - t_a_f]))


@dataclass
class DriverResult:
    wn: float
    c_load: float
    t_delay: float                 # input 50% -> output 50%
    t_settle: dict                 # n_bits -> time to settle within FS/2^(N+1) from input 50%
    tau_eff: float                 # exponential tail time constant
    energy: float                  # supply energy per rising transition [J]


def dac_driver(pdk: Pdk, wn: float, c_load: float, pvt: Pvt = Pvt(), bits=(6, 7, 8)) -> DriverResult:
    """Inverter driving a CDAC bottom plate (C_load) from VSS to VDD."""
    vdd = pdk.vdd * pvt.vdd_scale
    n = Netlist(f"DAC driver wn={wn} C={c_load:.3g} {pvt.label}")
    n.add(_hdr(pdk, pvt), f"vsup vdd 0 {vdd}", "vm vdd vddm 0",
          f"vin a 0 pwl(0 0 100p 0 120p {vdd})")          # a rises -> b falls -> y rises
    n.add(*_inv(pdk, "pre", "a", "b", "vddm", max(wn / 4, pdk.wmin_um)))   # realistic input slope
    n.add(*_inv(pdk, "drv", "b", "y", "vddm", wn), f"cl y 0 {c_load}")
    tstop = 100e-12 + 40 * (2e3 / wn) * c_load + 200e-12
    n.ctl(f"tran 0.2p {tstop:.4e}", "linearize v(b) v(y) i(vm)")
    n.write("drv.txt", ["v(b)", "v(y)", "i(vm)"])
    d = run(n)["drv.txt"]
    t, vb, vy, iv = (list(d.values())[i] for i in range(4))
    t_in = _first_cross(t, vb, vdd / 2, 0, rising=False)
    t_out = _first_cross(t, vy, vdd / 2, t_in, rising=True)
    err = np.abs(vdd - vy)
    settle = {}
    for nb in bits:
        tol = vdd / 2 ** (nb + 1)
        bad = np.nonzero((err > tol) & (t > t_in))[0]
        settle[nb] = float(t[bad[-1] + 1] - t_in) if bad.size and bad[-1] + 1 < t.size else math.nan
    nb_lo, nb_hi = min(bits), max(bits)
    tau = (settle[nb_hi] - settle[nb_lo]) / math.log(2 ** (nb_hi - nb_lo))
    energy = float(np.trapezoid(np.abs(iv), t) * vdd)
    return DriverResult(wn, c_load, t_out - t_in, settle, tau, energy)


# =====================================================================
# 3) Source-follower buffer (L1 / L2 buffer candidate)
# =====================================================================
@dataclass
class BufferDesign:
    w_in: float = 20.0
    l_in: Optional[float] = None
    w_bias: float = 20.0
    l_bias: float = 0.3
    v_bias: float = 1.0
    c_load: float = 200e-15
    vcm_in: float = 1.5            # keeps V(out) ~0.55 V: bias device stays saturated at -A
    amp: float = 0.2


@dataclass
class BufferResult:
    design: BufferDesign
    gain: float
    bw: float
    i_bias: float
    power: float
    hd2_dbc: float
    hd3_dbc: float
    sfdr_db: float
    noise_rms: float               # output-referred integrated noise, 1 MHz .. 3*BW [V]
    vout_cm: float


def buffer_char(pdk: Pdk, d: BufferDesign, pvt: Pvt = Pvt(), f_in: float = 1e9) -> BufferResult:
    vdd = pdk.vdd * pvt.vdd_scale
    li = d.l_in or pdk.lmin_um

    def core(n, src):
        n.add(_hdr(pdk, pvt), f"vsup vdd 0 {vdd}", "vm vdd vddm 0", f"vb vb 0 {d.v_bias}", src,
              pdk.mos("m1", "vddm", "in", "out", "0", d.w_in, li, "n"),
              pdk.mos("m2", "out", "vb", "0", "0", d.w_bias, d.l_bias, "n"),
              f"cl out 0 {d.c_load}")

    n = Netlist(f"SF buffer AC/noise {pvt.label}")
    core(n, f"vin in 0 dc {d.vcm_in} ac 1")
    n.ctl("op")
    n.write("op.txt", ["v(out)", "i(vm)"])
    n.ctl("ac dec 40 1e6 1e12")
    n.write("ac.txt", ["vm(out)"])
    n.ctl("noise v(out) vin dec 20 1e6 1e12", "setplot noise1")
    n.write("nz.txt", ["onoise_spectrum"])
    f, ts, tw = _coherent_tone(f_in)
    t0 = 3 / f + 1e-9
    n2 = Netlist(f"SF buffer tran {pvt.label}")
    core(n2, f"vin in 0 sin({d.vcm_in} {d.amp} {f})")
    n2.ctl(f"tran {ts:.4e} {t0 + tw:.4e} {t0:.4e} {ts / 4:.4e}", "linearize v(out)")
    n2.write("tr.txt", ["v(out)"])
    r1, r2 = run_many([n, n2], workers=2)
    op = r1["op.txt"]
    vout = float(list(op.values())[1][0])
    ib = abs(float(list(op.values())[2][0]))
    ac = r1["ac.txt"]
    fa, mag = list(ac.values())[0], list(ac.values())[1]
    g0 = float(mag[0])
    bw = float(np.interp(3.0103, -20 * np.log10(np.maximum(mag / g0, 1e-12)), fa))
    nz = r1["nz.txt"]
    fn, sn = list(nz.values())[0], list(nz.values())[1]
    m = fn <= 3 * bw
    noise_rms = float(math.sqrt(np.trapezoid(sn[m] ** 2, fn[m])))
    y = list(r2["tr.txt"].values())[1][-512:]
    p = metrics.power_spectrum(y - y.mean())
    met = metrics.analyze(y - y.mean(), 7, d.amp)
    return BufferResult(d, g0, bw, ib, ib * vdd,
                        10 * math.log10(max(p[14], 1e-30) / p[7]),
                        10 * math.log10(max(p[21], 1e-30) / p[7]),
                        met.sfdr_db, noise_rms, vout)


# =====================================================================
# 4) StrongARM latch comparator
# =====================================================================
@dataclass
class ComparatorDesign:
    w_in: float = 4.0
    w_tail: float = 4.0
    w_latch_n: float = 2.0
    w_latch_p: float = 2.0
    w_reset: float = 1.0
    l: Optional[float] = None
    c_load: float = 5e-15
    vcm: float = 1.0


def strongarm_subckt(pdk: Pdk, d: ComparatorDesign) -> str:
    l = d.l or pdk.lmin_um
    m = pdk.mos
    return "\n".join([
        ".subckt strongarm inp inn clk outp outn vdd",
        m("m0", "tail", "clk", "0", "0", d.w_tail, l, "n"),
        m("m1", "x", "inp", "tail", "0", d.w_in, l, "n"),
        m("m2", "y", "inn", "tail", "0", d.w_in, l, "n"),
        m("m3", "outn", "outp", "x", "0", d.w_latch_n, l, "n"),
        m("m4", "outp", "outn", "y", "0", d.w_latch_n, l, "n"),
        m("m5", "outn", "outp", "vdd", "vdd", d.w_latch_p, l, "p"),
        m("m6", "outp", "outn", "vdd", "vdd", d.w_latch_p, l, "p"),
        m("m7", "outn", "clk", "vdd", "vdd", d.w_reset, l, "p"),
        m("m8", "outp", "clk", "vdd", "vdd", d.w_reset, l, "p"),
        m("m9", "x", "clk", "vdd", "vdd", d.w_reset, l, "p"),
        m("m10", "y", "clk", "vdd", "vdd", d.w_reset, l, "p"),
        f"cop outp 0 {d.c_load}",
        f"con outn 0 {d.c_load}",
        ".ends strongarm",
    ])


@dataclass
class ComparatorResult:
    design: ComparatorDesign
    dv: np.ndarray
    t_delay: np.ndarray
    tau: float                     # regeneration time constant from the delay slope
    t0: float                      # fitted delay at dV = 1 V (=> t_comp0 + tau*ln(v_out))
    energy: float                  # per decision [J]
    pvt: Pvt = Pvt()


def comparator_delay(pdk: Pdk, d: ComparatorDesign, pvt: Pvt = Pvt(),
                     dvs=None, t_clk: float = 0.2e-9) -> ComparatorResult:
    """Decision delay vs differential input: one comparator instance per dV."""
    dvs = np.geomspace(1e-5, 0.1, 13) if dvs is None else np.asarray(dvs)
    vdd = pdk.vdd * pvt.vdd_scale
    n = Netlist(f"StrongARM delay {pvt.label}")
    n.add(_hdr(pdk, pvt), strongarm_subckt(pdk, d), f"vsup vdd 0 {vdd}", "vm vdd vddm 0",
          f"vck clk 0 pwl(0 0 {t_clk} 0 {t_clk + 10e-12} {vdd})")
    for i, dv in enumerate(dvs):
        n.add(f"vp{i} p{i} 0 {d.vcm + dv / 2:.7f}", f"vn{i} m{i} 0 {d.vcm - dv / 2:.7f}",
              f"x{i} p{i} m{i} clk op{i} on{i} vddm strongarm")
    tstop = t_clk + 3e-9
    n.ctl(f"tran 0.2p {tstop:.4e}", "linearize " + " ".join(f"v(op{i}) v(on{i})" for i in range(len(dvs)))
          + " i(vm)")
    n.write("cmp.txt", [f"v(op{i})-v(on{i})" for i in range(len(dvs))] + ["i(vm)"])
    dat = run(n)["cmp.txt"]
    cols = list(dat.values())
    t = cols[0]
    t_edge = t_clk + 5e-12
    td = np.array([_first_cross(t, cols[1 + i], vdd / 2, t_edge) - t_edge for i in range(len(dvs))])
    ok = np.isfinite(td) & (dvs <= 5e-3)
    slope, icpt = np.polyfit(np.log(1 / dvs[ok]), td[ok], 1)
    energy = float(np.trapezoid(np.abs(cols[-1]), t) * vdd) / len(dvs)
    return ComparatorResult(d, dvs, td, float(slope), float(icpt), energy, pvt)


@dataclass
class OffsetResult:
    offsets: np.ndarray            # [V], resolution = step
    step: float
    sigma: float
    mean: float


def comparator_offset(pdk: Pdk, d: ComparatorDesign, n_mc: int = 40, span: float = 0.03,
                      n_steps: int = 60, t_cycle: float = 1e-9, seed: int = 1,
                      pvt: Pvt = Pvt()) -> OffsetResult:
    """Local-mismatch offset: n_mc comparators share a staircase differential input.

    Each cycle the input steps by 2*span/n_steps; an instance's offset is the input
    of the first cycle in which it decides 'positive'.
    """
    vdd = pdk.vdd * pvt.vdd_scale
    step = 2 * span / n_steps
    levels = -span + step * np.arange(n_steps)
    half = t_cycle / 2
    # staircase changes in the reset phase (clk low = first half of each cycle)
    pw = ["0", f"{levels[0]:.6f}"]
    for k in range(1, n_steps):
        t = k * t_cycle + 0.1 * half
        pw += [f"{t:.4e}", f"{levels[k - 1]:.6f}", f"{t + 10e-12:.4e}", f"{levels[k]:.6f}"]
    n = Netlist("StrongARM offset MC")
    n.add(_hdr(pdk, pvt, mismatch=True, seed=seed), strongarm_subckt(pdk, d), f"vsup vdd 0 {vdd}",
          f"vck clk 0 pulse(0 {vdd} {half:.4e} 10p 10p {half - 10e-12:.4e} {t_cycle:.4e})",
          f"vd dif 0 pwl({' '.join(pw)})",
          f"ep inp 0 dif 0 0.5", f"en inn 0 dif 0 -0.5", f"vcmp cmp 0 {d.vcm}",
          "ebp ip cmp inp 0 1", "ebn in cmp inn 0 1")
    for i in range(n_mc):
        n.add(f"x{i} ip in clk op{i} on{i} vdd strongarm")
    tstop = n_steps * t_cycle
    n.ctl(f"tran 2p {tstop:.4e}", "linearize " + " ".join(f"v(op{i}) v(on{i})" for i in range(n_mc)))
    n.write("os.txt", [f"v(op{i})-v(on{i})" for i in range(n_mc)])
    dat = run(n, timeout=3600)["os.txt"]
    cols = list(dat.values())
    t = cols[0]
    sample_t = np.arange(n_steps) * t_cycle + 0.95 * t_cycle
    idx = np.searchsorted(t, sample_t).clip(0, t.size - 1)
    offs = []
    for i in range(n_mc):
        dec = cols[1 + i][idx] > 0
        pos = np.nonzero(dec)[0]
        offs.append(levels[pos[0]] - step / 2 if pos.size else math.nan)
    offs = np.array(offs)
    return OffsetResult(offs, step, float(np.nanstd(offs)), float(np.nanmean(offs)))


def with_pvt_vdd(pdk: Pdk, pvt: Pvt) -> float:
    return pdk.vdd * pvt.vdd_scale


__all__ = ["Pvt", "pvt_cases", "SwitchDesign", "switch_char", "fo4_delay", "dac_driver",
           "BufferDesign", "buffer_char", "ComparatorDesign", "strongarm_subckt",
           "comparator_delay", "comparator_offset", "replace"]
