"""StrongARM comparator at a 1 GHz clock: one topology definition shared by
schematic simulation, layout generation, LVS and post-layout simulation.

Cell ``cmp`` = StrongARM latch + two output inverters (the realistic load):
    pins: inp inn clk qp qn vdd vss
    qp = INV(outn) -> high when V(inp) > V(inn);  qn = INV(outp)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from .pdk import Pdk
from .spice import Netlist, run, run_many

PINS = ["inp", "inn", "clk", "qp", "qn", "vdd", "vss"]


@dataclass
class Dev:
    name: str
    kind: str            # "n" | "p"
    d: str
    g: str
    s: str
    b: str
    w: float             # total width [um]
    l: float             # [um]
    nf: int = 1


@dataclass
class CmpSizing:
    w_tail: float = 4.0
    w_in: float = 4.0
    w_latch_n: float = 2.0
    w_latch_p: float = 2.0
    w_reset: float = 1.0
    w_inv_n: float = 0.5
    w_inv_p: float = 1.0
    l: float = 0.15
    nf_big: int = 2      # fingers for tail / input pair


def devices(sz: CmpSizing = CmpSizing()) -> list[Dev]:
    L = sz.l
    return [
        Dev("m0", "n", "tail", "clk", "vss", "vss", sz.w_tail, L, sz.nf_big),
        Dev("m1", "n", "x", "inp", "tail", "vss", sz.w_in, L, sz.nf_big),
        Dev("m2", "n", "y", "inn", "tail", "vss", sz.w_in, L, sz.nf_big),
        Dev("m3", "n", "outn", "outp", "x", "vss", sz.w_latch_n, L),
        Dev("m4", "n", "outp", "outn", "y", "vss", sz.w_latch_n, L),
        Dev("m5", "p", "outn", "outp", "vdd", "vdd", sz.w_latch_p, L),
        Dev("m6", "p", "outp", "outn", "vdd", "vdd", sz.w_latch_p, L),
        Dev("m7", "p", "outn", "clk", "vdd", "vdd", sz.w_reset, L),
        Dev("m8", "p", "outp", "clk", "vdd", "vdd", sz.w_reset, L),
        Dev("m9", "p", "x", "clk", "vdd", "vdd", sz.w_reset, L),
        Dev("m10", "p", "y", "clk", "vdd", "vdd", sz.w_reset, L),
        Dev("mi1n", "n", "qp", "outn", "vss", "vss", sz.w_inv_n, L),
        Dev("mi1p", "p", "qp", "outn", "vdd", "vdd", sz.w_inv_p, L),
        Dev("mi2n", "n", "qn", "outp", "vss", "vss", sz.w_inv_n, L),
        Dev("mi2p", "p", "qn", "outp", "vdd", "vdd", sz.w_inv_p, L),
    ]


def subckt(pdk: Pdk, sz: CmpSizing = CmpSizing(), name: str = "cmp") -> str:
    lines = [f".subckt {name} " + " ".join(PINS)]
    for d in devices(sz):
        lines.append(pdk.mos(d.name, d.d, d.g, d.s, d.b, d.w, d.l, d.kind))
    lines.append(f".ends {name}")
    return "\n".join(lines)


# ------------------------------------------------------------------ testbenches
@dataclass
class Tb:
    f_clk: float = 1e9
    vcm: float = 1.0
    t_edge: float = 20e-12
    c_out: float = 5e-15        # load on qp / qn
    r_src: float = 200.0        # source resistance of the input drivers (kickback)


def _clock(pdk_vdd: float, tb: Tb, n_cycles: int, delay: float = 0.0) -> str:
    T = 1 / tb.f_clk
    return (f"vck clk 0 pulse(0 {pdk_vdd} {delay + T / 2:.4e} {tb.t_edge:.3e} {tb.t_edge:.3e} "
            f"{T / 2 - tb.t_edge:.4e} {T:.4e})")


def _cross(t, y, level, t0, t1, rising):
    m = (t >= t0) & (t <= t1)
    tt, yy = t[m], y[m]
    s = yy >= level if rising else yy <= level
    idx = np.nonzero(s)[0]
    if idx.size == 0 or idx[0] == 0:
        return math.nan
    i = idx[0]
    return float(tt[i - 1] + (level - yy[i - 1]) * (tt[i] - tt[i - 1]) / (yy[i] - yy[i - 1]))


@dataclass
class TranResult:
    pattern_mv: np.ndarray
    correct: np.ndarray
    delay: np.ndarray            # clk rise 50% -> winning output 50% [s]
    reset_ok: np.ndarray         # both outputs back low before next eval edge
    power: float                 # average supply power [W]
    energy: float                # per cycle [J]
    kickback_mv: float           # peak input-node disturbance [mV]
    t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    waves: dict = field(default_factory=dict)


def tran_1g(pdk: Pdk, cell: str, tb: Tb = Tb(), pattern_mv=None, corner="tt", temp=27.0,
            vdd_scale=1.0, mismatch=False, seed=None, keep_waves=False) -> TranResult:
    """Run the comparator at f_clk with a differential input that changes every cycle."""
    if pattern_mv is None:
        pattern_mv = np.array([10, -10, 1, -1, 0.1, -0.1, 100, -100, 3, -3, 0.3, -0.3])
    pattern_mv = np.asarray(pattern_mv, dtype=float)
    vdd = pdk.vdd * vdd_scale
    T = 1 / tb.f_clk
    n = len(pattern_mv)
    # input changes in the reset phase (clk low = first half of each cycle)
    pw = [f"0 {pattern_mv[0] * 1e-3:.6e}"]
    for k in range(1, n):
        t = k * T + 0.1 * T
        pw += [f"{t:.4e} {pattern_mv[k - 1] * 1e-3:.6e}", f"{t + 20e-12:.4e} {pattern_mv[k] * 1e-3:.6e}"]
    net = Netlist(f"cmp 1GHz tran {corner} {temp}C {vdd_scale}VDD")
    net.add(pdk.header(corner, mismatch=mismatch, temp=temp, seed=seed), cell,
            f"vsup vdd 0 {vdd}", "vm vdd vddc 0", _clock(vdd, tb, n),
            f"vd dif 0 pwl({' '.join(pw)})",
            f"ep sp 0 dif 0 0.5", f"en sn 0 dif 0 -0.5", f"vc cm 0 {tb.vcm}",
            "ebp ipd cm sp 0 1", "ebn ind cm sn 0 1",
            f"rsp ipd inp {tb.r_src}", f"rsn ind inn {tb.r_src}",
            "xdut inp inn clk qp qn vddc 0 cmp",
            f"cqp qp 0 {tb.c_out}", f"cqn qn 0 {tb.c_out}")
    tstop = n * T
    net.ctl(f"tran 1p {tstop:.4e}",
            "linearize v(clk) v(qp) v(qn) v(inp) v(ipd) i(vm) v(xdut.x) v(xdut.y) "
            "v(xdut.outp) v(xdut.outn) v(xdut.tail) v(inn) v(ind)")
    net.write("w.txt", ["v(clk)", "v(qp)", "v(qn)", "v(inp)", "v(ipd)", "i(vm)", "v(xdut.x)", "v(xdut.y)",
                        "v(xdut.outp)", "v(xdut.outn)", "v(xdut.tail)", "v(inn)", "v(ind)"])
    d = run(net)["w.txt"]
    t, clk, qp, qn, inp, ipd, iv, vx, vy, vop, von, vtl, inn, ind = (list(d.values())[i] for i in range(14))
    half = vdd / 2
    delay, corr, rst = [], [], []
    for k in range(n):
        te = k * T + T / 2 + tb.t_edge / 2           # clk rising 50 %
        t_end = (k + 1) * T
        tp = _cross(t, qp, half, te, t_end, True)
        tn = _cross(t, qn, half, te, t_end, True)
        decided = math.isfinite(tp) or math.isfinite(tn)
        win_p = (tp if math.isfinite(tp) else 1) < (tn if math.isfinite(tn) else 1)
        delay.append(min(x for x in (tp, tn, math.inf) if math.isfinite(x)) - te if decided else math.nan)
        # a decision must happen inside the evaluation phase AND be right (timeout = error)
        corr.append(bool(decided and win_p == (pattern_mv[k] > 0)))
        # reset: q low and internal x/y precharged (> 95 % VDD) just before the next eval edge
        tr = t_end + T / 2 - 0.05 * T
        i = min(np.searchsorted(t, tr), t.size - 1)
        rst.append(bool(qp[i] < 0.1 * vdd and qn[i] < 0.1 * vdd and min(vx[i], vy[i]) > 0.95 * vdd)
                   if k < n - 1 else True)
    p = float(np.trapezoid(np.abs(iv), t) * vdd / t[-1])
    kick = float(np.max(np.abs(inp - ipd)) * 1e3)
    res = TranResult(pattern_mv, np.array(corr), np.array(delay), np.array(rst), p, p * T, kick)
    if keep_waves:
        res.t, res.waves = t, {"clk": clk, "qp": qp, "qn": qn, "inp": inp, "ipd": ipd, "x": vx, "y": vy,
                            "outp": vop, "outn": von, "tail": vtl, "inn": inn, "ind": ind, "i_vdd": iv}
    return res


def delay_vs_dv(pdk: Pdk, cell: str, tb: Tb = Tb(), dvs=None, corner="tt", temp=27.0,
                vdd_scale=1.0, v_os: float = 0.0) -> tuple[np.ndarray, np.ndarray, float, float]:
    """clk->Q delay vs |dV| at f_clk (one instance per dV); fit tau and t0.

    ``v_os``: known systematic offset; the applied input is dV + v_os so that dV is
    the *effective* input seen by the latch.
    """
    dvs = np.geomspace(1e-5, 0.1, 13) if dvs is None else np.asarray(dvs)
    vdd = pdk.vdd * vdd_scale
    T = 1 / tb.f_clk
    net = Netlist(f"cmp 1GHz delay {corner} {temp}C {vdd_scale}VDD")
    net.add(pdk.header(corner, temp=temp), cell, f"vsup vdd 0 {vdd}", _clock(vdd, tb, 2))
    for i, dv in enumerate(dvs):
        dva = dv + v_os
        net.add(f"vp{i} p{i} 0 {tb.vcm + dva / 2:.8f}", f"vn{i} m{i} 0 {tb.vcm - dva / 2:.8f}",
                f"x{i} p{i} m{i} clk qp{i} qn{i} vdd 0 cmp", f"cl{i} qp{i} 0 {tb.c_out}",
                f"cm{i} qn{i} 0 {tb.c_out}")
    nd = len(dvs)
    net.ctl(f"tran 0.5p {2 * T:.4e}", "linearize " + " ".join(f"v(qp{i}) v(qn{i})" for i in range(nd)))
    net.write("d.txt", [f"v(qp{i})" for i in range(nd)] + [f"v(qn{i})" for i in range(nd)])
    d = run(net)["d.txt"]
    cols = list(d.values())
    t = cols[0]
    te = T / 2 + tb.t_edge / 2
    # delay to whichever output wins (a large offset can flip the decision)
    td = np.array([np.nanmin([_cross(t, cols[1 + i], vdd / 2, te, T, True),
                              _cross(t, cols[1 + nd + i], vdd / 2, te, T, True)]) - te
                   for i in range(nd)])
    ok = np.isfinite(td) & (dvs <= 3e-3) & (dvs >= 3e-5)
    slope, icpt = np.polyfit(np.log(1 / dvs[ok]), td[ok], 1)
    return dvs, td, float(slope), float(icpt)


def offset_mc(pdk: Pdk, cell: str, tb: Tb = Tb(), n_mc: int = 60, span: float = 0.03,
              n_steps: int = 60, seed: int = 1, mismatch: bool = True) -> np.ndarray:
    """Offset of n_mc instances at f_clk (staircase input, one step per cycle).

    mismatch=False gives the deterministic (systematic) offset, e.g. from layout asymmetry.
    """
    vdd = pdk.vdd
    T = 1 / tb.f_clk
    step = 2 * span / n_steps
    levels = -span + step * np.arange(n_steps)
    pw = [f"0 {levels[0]:.6f}"]
    for k in range(1, n_steps):
        t = k * T + 0.1 * T
        pw += [f"{t:.4e} {levels[k - 1]:.6f}", f"{t + 10e-12:.4e} {levels[k]:.6f}"]
    net = Netlist("cmp 1GHz offset MC")
    net.add(pdk.header("tt", mismatch=mismatch, seed=seed), cell, f"vsup vdd 0 {vdd}",
            _clock(vdd, tb, n_steps), f"vd dif 0 pwl({' '.join(pw)})",
            "ep sp 0 dif 0 0.5", "en sn 0 dif 0 -0.5", f"vc cm 0 {tb.vcm}",
            "ebp inp cm sp 0 1", "ebn inn cm sn 0 1")
    for i in range(n_mc):
        net.add(f"x{i} inp inn clk qp{i} qn{i} vdd 0 cmp")
    net.ctl(f"tran 2p {n_steps * T:.4e}", "linearize " + " ".join(f"v(qp{i})" for i in range(n_mc)))
    net.write("o.txt", [f"v(qp{i})" for i in range(n_mc)])
    d = run(net, timeout=3600)["o.txt"]
    cols = list(d.values())
    t = cols[0]
    ts = np.arange(n_steps) * T + 0.97 * T
    idx = np.searchsorted(t, ts).clip(0, t.size - 1)
    offs = []
    for i in range(n_mc):
        pos = np.nonzero(cols[1 + i][idx] > vdd / 2)[0]
        offs.append(levels[pos[0]] - step / 2 if pos.size else math.nan)
    return np.array(offs)


def systematic_offset(pdk: Pdk, cell: str, tb: Tb = Tb()) -> float:
    """Deterministic offset (no mismatch): coarse staircase, then a fine one around it."""
    coarse = float(offset_mc(pdk, cell, tb, n_mc=1, span=0.01, n_steps=100, mismatch=False)[0])
    # fine pass: +-0.3 mV around the coarse value, 10 uV steps
    vdd = pdk.vdd
    T = 1 / tb.f_clk
    n_steps = 60
    levels = coarse - 0.3e-3 + 1e-5 * np.arange(n_steps)
    pw = [f"0 {levels[0]:.7f}"]
    for k in range(1, n_steps):
        t = k * T + 0.1 * T
        pw += [f"{t:.4e} {levels[k - 1]:.7f}", f"{t + 10e-12:.4e} {levels[k]:.7f}"]
    net = Netlist("cmp systematic offset fine")
    net.add(pdk.header("tt"), cell, f"vsup vdd 0 {vdd}", _clock(vdd, tb, n_steps),
            f"vd dif 0 pwl({' '.join(pw)})", "ep sp 0 dif 0 0.5", "en sn 0 dif 0 -0.5",
            f"vc cm 0 {tb.vcm}", "ebp inp cm sp 0 1", "ebn inn cm sn 0 1",
            "x0 inp inn clk qp qn vdd 0 cmp", f"cqp qp 0 {tb.c_out}", f"cqn qn 0 {tb.c_out}")
    net.ctl(f"tran 1p {n_steps * T:.4e}", "linearize v(qp)")
    net.write("f.txt", ["v(qp)"])
    d = run(net)["f.txt"]
    t, q = list(d.values())[0], list(d.values())[1]
    idx = np.searchsorted(t, np.arange(n_steps) * T + 0.97 * T).clip(0, t.size - 1)
    pos = np.nonzero(q[idx] > vdd / 2)[0]
    return float(levels[pos[0]] - 5e-6) if pos.size else coarse


def pvt_1g(pdk: Pdk, cell: str, tb: Tb = Tb()) -> list[dict]:
    cases = [("tt", 27, 1.0), ("ff", 27, 1.0), ("ss", 27, 1.0), ("fs", 27, 1.0), ("sf", 27, 1.0),
             ("tt", -40, 1.0), ("tt", 125, 1.0), ("tt", 27, 0.9), ("tt", 27, 1.1),
             ("ss", 125, 0.9), ("ss", -40, 0.9), ("ff", -40, 1.1)]
    pat = np.array([1, -1, 3, -3, 10, -10])
    from concurrent.futures import ThreadPoolExecutor

    def one(c):
        r = tran_1g(pdk, cell, tb, pat, corner=c[0], temp=c[1], vdd_scale=c[2])
        return {"corner": c[0], "temp": c[1], "vdd": pdk.vdd * c[2],
                "delay_1mV": float(np.nanmax(r.delay[:2])), "delay_10mV": float(np.nanmax(r.delay[4:6])),
                "power": r.power, "all_correct": bool(r.correct.all()), "reset_ok": bool(r.reset_ok.all())}
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(one, cases))
