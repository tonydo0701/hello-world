"""Device-level characterisation testbenches (generated from the PDK adapter).

Each function builds the netlist(s), runs ngspice and returns plain numbers /
arrays.  Many device instances share one netlist wherever possible (Monte-Carlo
mismatch is drawn per instance), because loading a full PDK library dominates
run time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .pdk import Pdk
from .spice import Netlist, run, run_many

K_B = 1.380649e-23


# ------------------------------------------------------------------ gm/Id
@dataclass
class GmIdCurve:
    kind: str
    w_um: float
    l_um: float
    corner: str
    temp: float
    vgs: np.ndarray
    id: np.ndarray
    gm: np.ndarray
    gds: np.ndarray
    cgg: np.ndarray
    vth: float

    @property
    def gm_id(self):
        return self.gm / np.maximum(self.id, 1e-30)

    @property
    def ft(self):
        return self.gm / (2 * math.pi * np.maximum(self.cgg, 1e-30))

    @property
    def intrinsic_gain(self):
        return self.gm / np.maximum(self.gds, 1e-30)


def gm_id_netlist(pdk: Pdk, kind: str, w_um: float, l_um: float, corner="tt", temp=27.0,
                  vds=None, step=0.01) -> Netlist:
    vds = pdk.vdd / 2 if vds is None else vds
    p = kind.startswith("p")
    n = Netlist(f"gm/Id {kind} W={w_um} L={l_um} {corner} {temp}C")
    n.add(pdk.header(corner, temp=temp))
    # PMOS: source/bulk at VDD, |Vgs| swept by lowering the gate
    if p:
        n.add(f"vdd s 0 {pdk.vdd}", "vg g 0 0", f"vd d 0 {pdk.vdd - vds}",
              pdk.mos("m1", "d", "g", "s", "s", w_um, l_um, kind))
    else:
        n.add("vg g 0 0", f"vd d 0 {vds}", pdk.mos("m1", "d", "g", "0", "0", w_um, l_um, kind))
    vecs = [pdk.mos_param("m1", kind, k) for k in ("id", "gm", "gds", "cgg", "vth")]
    if None in vecs:
        # PDK adapter has no internal-parameter path: measure Id only, differentiate later
        vecs = ["i(vd)"]
    else:
        n.ctl("save " + " ".join(vecs))
    if p:
        n.ctl(f"dc vg {pdk.vdd} 0 {-step}")
    else:
        n.ctl(f"dc vg 0 {pdk.vdd} {step}")
    n.write("gmid.txt", vecs)
    return n


def gm_id(pdk: Pdk, kind: str, w_um: float, l_um: float, corner="tt", temp=27.0, vds=None) -> GmIdCurve:
    return _gmid_from(run(gm_id_netlist(pdk, kind, w_um, l_um, corner, temp, vds)), pdk, kind,
                      w_um, l_um, corner, temp)


def _gmid_from(r, pdk, kind, w_um, l_um, corner, temp) -> GmIdCurve:
    d = r["gmid.txt"]
    keys = list(d)
    vg = d[keys[0]]
    vgs = (pdk.vdd - vg) if kind.startswith("p") else vg
    col = {k.split("[")[-1].rstrip("]"): d[k] for k in keys[1:]}
    if "id" not in col:                       # fallback: only drain current available
        i_d = np.abs(d[keys[1]])
        col = {"id": i_d, "gm": np.gradient(i_d, vgs), "gds": np.full_like(i_d, np.nan),
               "cgg": np.full_like(i_d, np.nan), "vth": np.full_like(i_d, np.nan)}
    order = np.argsort(vgs)
    return GmIdCurve(kind, w_um, l_um, corner, temp, vgs[order], np.abs(col["id"])[order],
                     np.abs(col["gm"])[order], np.abs(col["gds"])[order], np.abs(col["cgg"])[order],
                     float(np.abs(np.median(col["vth"]))))


def gm_id_many(pdk: Pdk, cases: list[tuple]) -> list[GmIdCurve]:
    """cases = [(kind, w, l, corner, temp), ...] run in parallel."""
    nets = [gm_id_netlist(pdk, k, w, l, c, t) for (k, w, l, c, t) in cases]
    return [_gmid_from(r, pdk, k, w, l, c, t) for r, (k, w, l, c, t) in zip(run_many(nets), cases)]


# ------------------------------------------------------------------ noise
@dataclass
class NoiseResult:
    kind: str
    f: np.ndarray
    sid: np.ndarray          # drain current noise PSD [A^2/Hz]
    vin: np.ndarray          # input-referred noise density [V/sqrt(Hz)]
    gm: float
    id: float
    gamma: float             # excess noise factor at high frequency
    f_corner: float          # 1/f corner [Hz]


def noise(pdk: Pdk, kind: str, w_um: float, l_um: float, vov: float = 0.15, corner="tt",
          temp=27.0) -> NoiseResult:
    """Drain-current noise at a fixed overdrive (Vgs = Vth + vov), Vds = VDD/2."""
    c = gm_id(pdk, kind, w_um, l_um, corner, temp)
    vgs = c.vth + vov
    p = kind.startswith("p")
    n = Netlist(f"noise {kind} W={w_um} L={l_um}")
    n.add(pdk.header(corner, temp=temp))
    if p:
        n.add(f"vdd s 0 {pdk.vdd}", f"vg g 0 dc {pdk.vdd - vgs} ac 1", f"vd dm 0 {pdk.vdd / 2}",
              "vm dm d 0", pdk.mos("m1", "d", "g", "s", "s", w_um, l_um, kind))
    else:
        n.add(f"vg g 0 dc {vgs} ac 1", f"vd dm 0 {pdk.vdd / 2}", "vm dm d 0",
              pdk.mos("m1", "d", "g", "0", "0", w_um, l_um, kind))
    n.add("hout out 0 vm 1")          # out [V] = drain current [A]
    vecs = [pdk.mos_param("m1", kind, k) for k in ("gm", "id")]
    # noise first: a 'save' list would also restrict the noise vectors
    n.ctl("noise v(out) vg dec 20 1e3 1e11", "setplot noise1")
    n.write("noise.txt", ["onoise_spectrum", "inoise_spectrum"])
    n.ctl("save " + " ".join(vecs), "op")
    n.write("op.txt", vecs)
    r = run(n)
    op = r["op.txt"]
    gm = abs(list(op.values())[0][0])
    idd = abs(list(op.values())[1][0])
    d = r["noise.txt"]
    keys = list(d)
    f = d[keys[0]]
    sid = d["onoise_spectrum"] ** 2
    white = float(np.median(sid[(f > 1e9) & (f < 1e10)]))
    gamma = white / (4 * K_B * (273.15 + temp) * gm)
    above = np.nonzero(sid <= 2 * white)[0]
    f_c = float(f[above[0]]) if above.size else float("nan")
    return NoiseResult(kind, f, sid, d["inoise_spectrum"], gm, idd, gamma, f_c)


# ------------------------------------------------------------------ MOS mismatch
@dataclass
class MosMismatch:
    kind: str
    sizes: list                     # [(w, l)]
    sigma_vgs: list                 # sigma of Vgs at constant current density [V]
    sigma_beta: list                # sigma of dId/Id in strong inversion [-]
    a_vt: float                     # Pelgrom fit sigma = A/sqrt(WL) [V*um]
    a_beta: float                   # [um] (fraction*um)
    samples: dict = field(default_factory=dict)


def mos_mismatch(pdk: Pdk, kind: str, sizes: list[tuple], n_mc: int = 100, j_um: float = 0.5e-6,
                 corner="tt", temp=27.0, seed: int = 1) -> MosMismatch:
    """Local mismatch: n_mc instances per (W, L) in ONE netlist (per-instance draws).

    sigma_vgs: spread of the Vgs that gives I = j_um * W/L (offset-relevant);
    sigma_beta: spread of dI/I at Vgs = VDD (strong inversion).
    """
    p = kind.startswith("p")
    net = Netlist(f"MOS mismatch {kind}")
    net.add(pdk.header(corner, mismatch=True, temp=temp, seed=seed))
    if p:
        net.add(f"vdd s 0 {pdk.vdd}", "vg g 0 0", f"vd d 0 {pdk.vdd / 2}")
    else:
        net.add("vg g 0 0", f"vd d 0 {pdk.vdd / 2}")
    names = []
    for si, (w, l) in enumerate(sizes):
        for k in range(n_mc):
            nm = f"s{si}_{k}"
            names.append(nm)
            if p:
                net.add(f"vm{nm} d{nm} d 0", pdk.mos(nm, f"d{nm}", "g", "s", "s", w, l, kind))
            else:
                net.add(f"vm{nm} d d{nm} 0", pdk.mos(nm, f"d{nm}", "g", "0", "0", w, l, kind))
    if p:
        net.ctl(f"dc vg {pdk.vdd} 0 -0.005")
    else:
        net.ctl(f"dc vg 0 {pdk.vdd} 0.005")
    net.write("mm.txt", [f"i(vm{nm})" for nm in names])
    d = run(net)["mm.txt"]
    keys = list(d)
    vg = d[keys[0]]
    vgs = (pdk.vdd - vg) if p else vg
    order = np.argsort(vgs)
    vgs = vgs[order]
    res_v, res_b, samples = [], [], {}
    for si, (w, l) in enumerate(sizes):
        itarget = j_um * w / l
        vth_s, beta_s = [], []
        for k in range(n_mc):
            i = np.abs(d[keys[1 + si * n_mc + k]])[order]   # columns follow instance order
            vth_s.append(float(np.interp(math.log(itarget), np.log(np.maximum(i, 1e-30)), vgs)))
            beta_s.append(float(i[-1]))
        vth_s, beta_s = np.array(vth_s), np.array(beta_s)
        res_v.append(float(np.std(vth_s)))
        res_b.append(float(np.std(beta_s) / np.mean(beta_s)))
        samples[(w, l)] = (vth_s, beta_s)
    x = np.array([1 / math.sqrt(w * l) for (w, l) in sizes])
    a_vt = float(np.dot(x, res_v) / np.dot(x, x))
    a_b = float(np.dot(x, res_b) / np.dot(x, x))
    return MosMismatch(kind, list(sizes), res_v, res_b, a_vt, a_b, samples)


# ------------------------------------------------------------------ capacitors
@dataclass
class CapMismatch:
    kind: str
    sizes: list                      # [(w, l)] (MIM) or [mult] (MOM unit cell)
    c_mean: list                     # [F]
    sigma_rel: list                  # sigma(dC/C)
    area_um2: list
    a_c: float                       # Pelgrom: sigma = A_C / sqrt(area) [%*um]
    samples: dict = field(default_factory=dict)


def _cap_netlist(pdk: Pdk, items: list[tuple], header: str, title: str) -> tuple[Netlist, list]:
    """items: [(tag, kind, w, l, mult)]; each instance gets its own 1 V AC source."""
    net = Netlist(title)
    net.add(header, "vac a 0 dc 0 ac 1")
    names = []
    for tag, kind, w, l, mult in items:
        nm = f"c{tag}"
        names.append(nm)
        net.add(f"vm{nm} a n{nm} 0", pdk.cap(nm, f"n{nm}", "0", w, l, kind, sub="0", mult=mult))
    f = 1e8
    net.ctl(f"ac lin 1 {f} {f}")
    lets = []
    for nm in names:
        net.ctl(f"let k{nm} = imag(i(vm{nm}))/(2*pi*{f})")
        lets.append(f"k{nm}")
    # wrdata in chunks keeps lines short
    for i in range(0, len(lets), 200):
        net.write(f"cap{i // 200}.txt", lets[i:i + 200])
    return net, names


def _collect(res, names):
    vals = {}
    for fname, d in res.data.items():
        for k, v in d.items():
            if k.startswith("kc"):
                vals[k[1:]] = abs(float(v[0]))
    return [vals[nm] for nm in names]


def cap_mismatch(pdk: Pdk, kind: str, sizes: list, n_mc: int = 100, corner="tt", temp=27.0,
                 seed: int = 1) -> CapMismatch:
    """Unit-cap Monte Carlo (local mismatch) for several sizes; one netlist."""
    t = pdk.cap_mim if kind == "mim" else pdk.cap_mom
    items, groups = [], []
    for si, s in enumerate(sizes):
        if t.fixed_size:
            w, l = t.fixed_size
            mult = int(s)
        else:
            (w, l), mult = s, 1
        groups.append([])
        for k in range(n_mc):
            tag = f"{si}_{k}"
            items.append((tag, kind, w, l, mult))
            groups[-1].append(f"c{tag}")
    net, names = _cap_netlist(pdk, items, pdk.header(corner, mismatch=True, temp=temp, seed=seed),
                              f"cap mismatch {kind}")
    vals = dict(zip(names, _collect(run(net), names)))
    c_mean, sig, area, samples = [], [], [], {}
    for si, s in enumerate(sizes):
        v = np.array([vals[nm] for nm in groups[si]])
        c_mean.append(float(v.mean()))
        sig.append(float(v.std() / v.mean()))
        if t.fixed_size:
            a = t.fixed_size[0] * t.fixed_size[1] * int(s)
        else:
            a = s[0] * s[1]
        area.append(a)
        samples[str(s)] = v
    x = 1 / np.sqrt(area)
    a_c = float(np.dot(x, sig) / np.dot(x, x))
    return CapMismatch(kind, list(sizes), c_mean, sig, area, a_c, samples)


def cap_corners(pdk: Pdk, kind: str, w: float, l: float, temps=(-40, 27, 125)) -> dict:
    """Nominal capacitance of one cell at each R/C corner and temperature."""
    nets, keys = [], []
    for cn in pdk.rc_corners:
        for tmp in temps:
            net, names = _cap_netlist(pdk, [("x", kind, w, l, 1)], pdk.header(cn, temp=tmp),
                                      f"cap corner {cn} {tmp}")
            nets.append((net, names))
            keys.append((cn, tmp))
    res = run_many([n for n, _ in nets])
    return {k: _collect(r, nm)[0] for k, r, (_, nm) in zip(keys, res, nets)}


# ------------------------------------------------------------------ PVT spot
def pvt_spot(pdk: Pdk, kind: str, w_um: float, l_um: float, corners=("tt", "ff", "ss", "fs", "sf"),
             temps=(-40, 27, 125), vov: float = 0.15) -> list[dict]:
    """Id, gm, ft, vth at a fixed |Vgs| = Vth(tt, 27 C) + vov, Vds = VDD/2, across corner x T.

    (Supply variation is exercised at block level, where it changes headroom.)
    """
    ref = gm_id(pdk, kind, w_um, l_um)
    vgs = ref.vth + vov
    cases = [(kind, w_um, l_um, c, t) for c in corners for t in temps]
    out = []
    for (k, w, l, c, t), cv in zip(cases, gm_id_many(pdk, cases)):
        out.append({"corner": c, "temp": t,
                    "id": float(np.interp(vgs, cv.vgs, cv.id)),
                    "gm": float(np.interp(vgs, cv.vgs, cv.gm)),
                    "ft": float(np.interp(vgs, cv.vgs, cv.ft)),
                    "vth": cv.vth})
    return out
