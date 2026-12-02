"""SKY130 layout generator + DRC (rule subset) + extraction/LVS + PEX for the comparator.

Layout style (deliberately simple and regular, a "channel-routed row"):

* every transistor is a multi-finger device with vertical poly gates; source /
  drain columns and gate contacts each get a vertical li1 stub,
* all devices sit in one row (NMOS section, then PMOS section inside an n-well,
  with a p-tap and an n-tap for the bulk connections),
* above the row is a routing channel: one horizontal met1 track per net; each
  li1 stub ends on its own net's track with an mcon.

Layer numbers are SKY130's published GDS layer map.  DRC covers a SUBSET of the
SKY130 periphery rules (widths, spacings, enclosures listed in ``RULES``); the
official DRC/LVS/PEX decks (Magic / KLayout from open_pdks) were not available
here, so DRC and PEX are approximations - see ``PEX_COEFF``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import klayout.db as db

from .comparator1g import PINS, CmpSizing, Dev, devices

# ------------------------------------------------------------------ layers
L = {
    "nwell": (64, 20), "diff": (65, 20), "tap": (65, 44), "poly": (66, 20), "licon": (66, 44),
    "npc": (95, 20), "li1": (67, 20), "mcon": (67, 44), "met1": (68, 20), "met1_lbl": (68, 5),
    "via": (68, 44), "met2": (69, 20),
    "nsdm": (93, 44), "psdm": (94, 20), "sub": (235, 4),      # 235/4: substrate marker (non-mask)
}

# ------------------------------------------------------------------ rule subset (um)
R = dict(
    diff_w=0.15, diff_s=0.27, poly_w=0.15, poly_s=0.21, poly_endcap=0.13, poly_diff_s=0.075,
    licon=0.17, licon_s=0.17, diff_enc_licon=0.06, licon_gate_s=0.055, poly_enc_licon=0.08,
    polylicon_diff_s=0.19, npc_enc_licon=0.10, li_w=0.17, li_s=0.17, mcon=0.17, mcon_s=0.19,
    m1_enc_mcon=0.06, m1_w=0.14, m1_s=0.14, nwell_w=0.84, nwell_enc_pdiff=0.18,
    nwell_ndiff_s=0.34, nwell_enc_ntap=0.18, sdm_enc_diff=0.125, sdm_s=0.38,
    via=0.15, via_s=0.17, m1_enc_via=0.085, m2_enc_via=0.085, m2_w=0.14, m2_s=0.14,
)
RULES = [  # (name, kind, layer(s), value)
    ("diff.width", "width", "diff", R["diff_w"]), ("diff.space", "space", "diff", R["diff_s"]),
    ("tap.width", "width", "tap", R["diff_w"]),
    ("poly.width", "width", "poly", R["poly_w"]), ("poly.space", "space", "poly", R["poly_s"]),
    ("licon.space", "space", "licon", R["licon_s"]),
    ("li1.width", "width", "li1", R["li_w"]), ("li1.space", "space", "li1", R["li_s"]),
    ("mcon.space", "space", "mcon", R["mcon_s"]),
    ("met1.width", "width", "met1", R["m1_w"]), ("met1.space", "space", "met1", R["m1_s"]),
    ("nwell.width", "width", "nwell", R["nwell_w"]),
    ("nsdm.space", "space", "nsdm", R["sdm_s"]), ("psdm.space", "space", "psdm", R["sdm_s"]),
    ("poly.endcap", "enclosing", ("poly", "gate"), R["poly_endcap"]),
    ("licon.diff_enc", "enclosing", ("diff", "licon_d"), R["diff_enc_licon"] - 0.02),
    ("licon.poly_enc", "enclosing", ("poly", "licon_p"), R["poly_enc_licon"] - 0.03),
    ("mcon.m1_enc", "enclosing", ("met1", "mcon"), 0.03),
    ("nwell.enc_pdiff", "enclosing", ("nwell", "pdiff"), R["nwell_enc_pdiff"]),
    ("nwell.ndiff_space", "separation", ("nwell", "ndiff"), R["nwell_ndiff_s"]),
    ("licon.gate_space", "separation", ("licon_d", "gate"), R["licon_gate_s"]),
    ("polylicon.diff_space", "separation", ("licon_p", "diff"), R["polylicon_diff_s"] - 0.01),
    ("nsdm.psdm_overlap", "overlap", ("nsdm", "psdm"), 0.0),
    ("via.space", "space", "via", R["via_s"]),
    ("met2.width", "width", "met2", R["m2_w"]), ("met2.space", "space", "met2", R["m2_s"]),
    ("via.m1_enc", "enclosing", ("met1", "via"), 0.055),
    ("via.m2_enc", "enclosing", ("met2", "via"), 0.055),
]

# ------------------------------------------------------------------ PEX coefficients
# poly: from the SKY130 model files (crpf, crpfsw).  li1/met1: APPROXIMATE public
# SKY130 values (replace with the PDK's PEX rule deck values when available).
PEX_COEFF = {
    "area": {"poly": 106e-18, "li1": 37e-18, "met1": 25.8e-18, "met2": 17.5e-18},   # F/um^2 to sub
    "fringe": {"poly": 50.4e-18, "li1": 40.7e-18, "met1": 40.6e-18, "met2": 37.6e-18},  # F/um
    "overlap": {("met1", "li1"): 114e-18, ("met1", "poly"): 44e-18, ("li1", "poly"): 94e-18,
                ("met2", "met1"): 60e-18, ("met2", "li1"): 30e-18},
    "lateral": {"li1": (30e-18, 0.17), "met1": (60e-18, 0.14), "poly": (20e-18, 0.21),
                "met2": (55e-18, 0.14)},                                  # F/um @ min spacing
    "lateral_max_um": 1.0,
}

DBU = 0.001


def _b(x1, y1, x2, y2) -> db.Box:
    return db.Box(round(x1 / DBU), round(y1 / DBU), round(x2 / DBU), round(y2 / DBU))


@dataclass
class Placed:
    dev: Dev
    x0: float
    stubs: list = field(default_factory=list)   # (net, x_left, y_bottom)
    box: tuple = (0, 0, 0, 0)


class CmpLayout:
    """Generate the comparator layout; ``self.layout`` / ``self.top`` hold the result."""

    SD = 0.17           # li / licon width
    GAP = 0.40          # device-to-device gap (diff edges)
    TRACK_PITCH = 0.50
    TRACK_H = 0.29      # mcon + 2*0.06

    def __init__(self, sz: CmpSizing = CmpSizing(), name: str = "cmp"):
        self.sz = sz
        self.layout = db.Layout()
        self.layout.dbu = DBU
        self.top = self.layout.create_cell(name)
        self.li = {k: self.layout.layer(*v) for k, v in L.items()}
        self.placed: list[Placed] = []
        self._build()

    # ---------------------------------------------------------- primitives
    def rect(self, layer, x1, y1, x2, y2):
        self.top.shapes(self.li[layer]).insert(_b(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)))

    def _licon_column(self, x, y1, y2):
        p = R["licon"] + R["licon_s"]
        n = max(1, int((y2 - y1 - R["licon"]) // p) + 1)
        used = (n - 1) * p + R["licon"]
        y = y1 + (y2 - y1 - used) / 2
        for _ in range(n):
            self.rect("licon", x, y, x + R["licon"], y + R["licon"])
            y += p

    def _mos(self, d: Dev, x0: float, mirror: bool = False) -> Placed:
        """Multi-finger MOS with diff bottom at y=0; returns stub positions.

        mirror=True reverses the source/drain column order (mirror image about the y axis).
        """
        nf = d.nf
        wf = d.w / nf
        pitch = 0.68                               # SD li -> next SD li
        e = R["diff_enc_licon"]
        diff_x1, diff_x2 = x0, x0 + 2 * e + nf * pitch + self.SD
        self.rect("diff", diff_x1, 0, diff_x2, wf)
        stubs = []
        for k in range(nf + 1):                    # S D S D ...
            xs = x0 + e + k * pitch
            kk = (nf - k) if mirror else k
            net = d.s if kk % 2 == 0 else d.d
            self._licon_column(xs, e, wf - e)
            stubs.append((net, xs, 0.0))
        for k in range(nf):                        # gates
            xg = x0 + e + k * pitch + 0.34 + 0.085   # gate centre
            gx1, gx2 = xg - d.l / 2, xg + d.l / 2
            yc = wf + R["polylicon_diff_s"]         # poly licon bottom
            self.rect("poly", gx1, -R["poly_endcap"], gx2, yc)
            px = R["licon"] / 2 + R["poly_enc_licon"]
            self.rect("poly", xg - px, yc - R["poly_enc_licon"], xg + px, yc + R["licon"] + R["poly_enc_licon"])
            self.rect("licon", xg - 0.085, yc, xg + 0.085, yc + R["licon"])
            self.rect("npc", xg - 0.085 - R["npc_enc_licon"], yc - R["npc_enc_licon"],
                      xg + 0.085 + R["npc_enc_licon"], yc + R["licon"] + R["npc_enc_licon"])
            stubs.append((d.g, xg - 0.085, yc - 0.08))
        return Placed(d, x0, stubs, (diff_x1, 0, diff_x2, wf))

    def _tap(self, net: str, x0: float, h: float = 1.0) -> Placed:
        e = R["diff_enc_licon"]
        self.rect("tap", x0, 0, x0 + 2 * e + self.SD, h)
        self._licon_column(x0 + e, e, h - e)
        return Placed(Dev(f"tap_{net}", "t", net, net, net, net, 0, 0), x0, [(net, x0 + e, 0.0)],
                      (x0, 0, x0 + 2 * e + self.SD, h))

    # ---------------------------------------------------------- build
    def _build(self):
        devs = {d.name: d for d in devices(self.sz)}
        n_order = ["mi2n", "m3", "m1", "m0", "m2", "m4", "mi1n"]
        p_order = ["mi2p", "m9", "m7", "m5", "m6", "m8", "m10", "mi1p"]
        x = 0.0
        tp = self._tap("vss", x)
        self.placed.append(tp)
        x = tp.box[2] + self.GAP
        n_x1 = x
        for name in n_order:
            p = self._mos(devs[name], x)
            self.placed.append(p)
            x = p.box[2] + self.GAP
        n_x2 = x - self.GAP
        x += 0.9                                   # n-well spacing region
        p_x1 = x
        for name in p_order:
            p = self._mos(devs[name], x)
            self.placed.append(p)
            x = p.box[2] + self.GAP
        p_x2 = x - self.GAP
        tn = self._tap("vdd", x)
        self.placed.append(tn)
        ymax_dev = max(p.box[3] for p in self.placed)
        e = R["sdm_enc_diff"]
        # implants: one region per section (abutting, never overlapping)
        self.rect("psdm", tp.box[0] - e, -e - R["poly_endcap"], (tp.box[2] + n_x1) / 2, ymax_dev + e)
        self.rect("nsdm", (tp.box[2] + n_x1) / 2, -e - R["poly_endcap"], n_x2 + e, ymax_dev + e)
        self.rect("psdm", p_x1 - e, -e - R["poly_endcap"], (p_x2 + tn.box[0]) / 2, ymax_dev + e)
        self.rect("nsdm", (p_x2 + tn.box[0]) / 2, -e - R["poly_endcap"], tn.box[2] + e, ymax_dev + e)
        ew = R["nwell_enc_pdiff"]
        self.rect("nwell", p_x1 - ew, -ew - 0.2, tn.box[2] + ew, ymax_dev + ew)

        # routing channel
        y_ch = ymax_dev + R["polylicon_diff_s"] + R["licon"] + 0.6
        nets = []
        for p in self.placed:
            for net, _, _ in p.stubs:
                if net not in nets:
                    nets.append(net)
        order = ["vss", "clk", "tail", "inp", "inn", "x", "y", "outp", "outn", "qp", "qn", "vdd"]
        nets = [n for n in order if n in nets] + [n for n in nets if n not in order]
        self.tracks = {}
        for k, net in enumerate(nets):
            yt = y_ch + k * self.TRACK_PITCH
            xs = [xs for p in self.placed for (n, xs, _) in p.stubs if n == net]
            m = R["m1_enc_mcon"]
            self.rect("met1", min(xs) - m, yt, max(xs) + self.SD + m, yt + self.TRACK_H)
            self.tracks[net] = yt
            self.top.shapes(self.li["met1_lbl"]).insert(
                db.Text(net, db.Trans(round((min(xs) - m) / DBU), round((yt + self.TRACK_H / 2) / DBU))))
        for p in self.placed:
            for net, xs, yb in p.stubs:
                yt = self.tracks[net]
                ym = yt + (self.TRACK_H - R["mcon"]) / 2
                self.rect("li1", xs, yb, xs + self.SD, ym + R["mcon"])
                self.rect("mcon", xs, ym, xs + R["mcon"], ym + R["mcon"])
        bb = self.top.bbox()
        self.rect("sub", bb.left * DBU - 1, bb.bottom * DBU - 1, bb.right * DBU + 1, bb.top * DBU + 1)

    def write(self, path: str):
        self.layout.write(path)

    @property
    def size_um(self):
        bb = self.top.dbbox()
        return bb.width(), bb.height()


class CmpLayoutSym(CmpLayout):
    """Iteration 2: mirror-symmetric placement and routing.

    Row (left -> right): ntap | PMOS-L | ptap | NMOS-L | tail | NMOS-R | ptap | PMOS-R | ntap,
    right half = mirror image of the left half.  Differential nets use split tracks
    (left piece | right piece) so each net's neighbours mirror its partner's:
        [inp|inn] [x|y] [outn|outp] (A) [outp|outn] (B) [qp|qn]
    outn/outp change rows at the centre (outn: met1 jog, outp: met2 bridge).
    """

    ROWS = [("vss", "vss"), ("clk", "clk"), ("tail", "tail"), ("inp", "inn"), ("x", "y"),
            ("outn", "outp"), ("outp", "outn"), ("qp", "qn"), ("vdd", "vdd")]

    def _build(self):
        devs = {d.name: d for d in devices(self.sz)}
        pl = ["mi1p", "m5", "m7", "m9"]          # PMOS left, outside -> inside
        nl_ = ["mi1n", "m3", "m1"]               # NMOS left, outside -> inside
        mir = {"mi1p": "mi2p", "m5": "m6", "m7": "m8", "m9": "m10", "mi1n": "mi2n", "m3": "m4",
               "m1": "m2"}
        x = 0.0
        self.side = {}
        tn = self._tap("vdd", x); self.placed.append(tn); x = tn.box[2] + self.GAP
        pL1 = x
        for nm in pl:
            p = self._mos(devs[nm], x); self.placed.append(p); self.side[nm] = "L"; x = p.box[2] + self.GAP
        pL2 = x - self.GAP
        x += 0.9
        tpl = self._tap("vss", x); self.placed.append(tpl); x = tpl.box[2] + self.GAP
        nL1 = x
        for nm in nl_:
            p = self._mos(devs[nm], x); self.placed.append(p); self.side[nm] = "L"; x = p.box[2] + self.GAP
        p0 = self._mos(devs["m0"], x); self.placed.append(p0); self.side["m0"] = "C"
        self.xc = (p0.box[0] + p0.box[2]) / 2
        x = p0.box[2] + self.GAP
        for nm in reversed(nl_):
            p = self._mos(devs[mir[nm]], x, mirror=True); self.placed.append(p); self.side[mir[nm]] = "R"
            x = p.box[2] + self.GAP
        nR2 = x - self.GAP
        tpr = self._tap("vss", x); self.placed.append(tpr); x = tpr.box[2] + self.GAP + 0.9
        pR1 = x
        for nm in reversed(pl):
            p = self._mos(devs[mir[nm]], x, mirror=True); self.placed.append(p); self.side[mir[nm]] = "R"
            x = p.box[2] + self.GAP
        pR2 = x - self.GAP
        tnr = self._tap("vdd", x); self.placed.append(tnr)
        self.side.update({"tap_vdd": "E", "tap_vss": "E"})
        ymax = max(p.box[3] for p in self.placed)
        e, ec, ew = R["sdm_enc_diff"], R["poly_endcap"], R["nwell_enc_pdiff"]
        yb, yt = -e - ec, ymax + e
        mid = lambda a, b: (a + b) / 2  # noqa: E731
        self.rect("nsdm", tn.box[0] - e, yb, mid(tn.box[2], pL1), yt)
        self.rect("psdm", mid(tn.box[2], pL1), yb, mid(tpl.box[2], nL1), yt)
        self.rect("nsdm", mid(tpl.box[2], nL1), yb, mid(nR2, tpr.box[0]), yt)
        self.rect("psdm", mid(nR2, tpr.box[0]), yb, mid(pR2, tnr.box[0]), yt)
        self.rect("nsdm", mid(pR2, tnr.box[0]), yb, tnr.box[2] + e, yt)
        self.rect("nwell", tn.box[0] - ew, -ew - 0.2, pL2 + ew, ymax + ew)
        self.rect("nwell", pR1 - ew, -ew - 0.2, tnr.box[2] + ew, ymax + ew)

        # ---- tracks: (left_net, right_net); full-width nets have left == right
        rows = self.ROWS
        y0 = ymax + R["polylicon_diff_s"] + R["licon"] + 0.6
        ry = {i: y0 + i * self.TRACK_PITCH for i in range(len(rows))}
        A = rows.index(("outn", "outp"))
        B = rows.index(("outp", "outn"))
        assert B == A + 1, "crossover rows must be adjacent"
        row_of = {}                          # (net, side) -> row index
        for i, (ln, rn) in enumerate(rows):
            row_of[(ln, "L")] = i
            row_of[(rn, "R")] = i
        xc, m, H = self.xc, R["m1_enc_mcon"], self.TRACK_H
        pieces = {}                          # (row, side) -> [xmin, xmax, net]

        def side_of(p, xs):
            return "L" if xs + self.SD / 2 < xc else "R"
        stubs = []
        for p in self.placed:
            for net, xs, yb_ in p.stubs:
                sd = side_of(p, xs)
                r_ = row_of[(net, sd)]
                stubs.append((net, xs, yb_, r_))
                key = (r_, sd) if rows[r_][0] != rows[r_][1] else (r_, "F")
                lo, hi = pieces.get(key, [1e9, -1e9])[:2]
                pieces[key] = [min(lo, xs - m), max(hi, xs + self.SD + m), net]
        jog = 0.145
        # outn: row A left piece -> met1 jog at the centre -> row B right piece
        pieces[(A, "L")][1] = max(pieces[(A, "L")][1], xc + jog)
        pieces[(B, "R")][0] = min(pieces[(B, "R")][0], xc - jog)
        self.rect("met1", xc - jog, ry[A], xc + jog, ry[B] + H)
        # outp: row B left piece -> via/met2 bridge -> row A right piece
        vx_l, vx_r = xc - 0.75, xc + 0.75
        pieces[(B, "L")][1] = max(pieces[(B, "L")][1], vx_l + 0.075 + R["m1_enc_via"])
        pieces[(A, "R")][0] = min(pieces[(A, "R")][0], vx_r - 0.075 - R["m1_enc_via"])
        ev = R["m2_enc_via"]
        for vx, ry_ in ((vx_l, ry[B]), (vx_r, ry[A])):
            vy = ry_ + (H - R["via"]) / 2
            self.rect("via", vx - 0.075, vy, vx + 0.075, vy + R["via"])
        vyA = ry[A] + (H - R["via"]) / 2
        vyB = ry[B] + (H - R["via"]) / 2
        self.rect("met2", vx_l - 0.075 - ev, vyA - ev, vx_l + 0.075 + ev, vyB + R["via"] + ev)
        self.rect("met2", vx_l - 0.075 - ev, vyA - ev, vx_r + 0.075 + ev, vyA + R["via"] + ev)
        for (r_, sd), (lo, hi, net) in pieces.items():
            self.rect("met1", lo, ry[r_], hi, ry[r_] + H)
            self.top.shapes(self.li["met1_lbl"]).insert(
                db.Text(net, db.Trans(round(lo / DBU), round((ry[r_] + H / 2) / DBU))))
        for net, xs, yb_, r_ in stubs:
            ym = ry[r_] + (H - R["mcon"]) / 2
            self.rect("li1", xs, yb_, xs + self.SD, ym + R["mcon"])
            self.rect("mcon", xs, ym, xs + R["mcon"], ym + R["mcon"])
        self.tracks = {rows[i]: ry[i] for i in ry}
        bb = self.top.bbox()
        self.rect("sub", bb.left * DBU - 1, bb.bottom * DBU - 1, bb.right * DBU + 1, bb.top * DBU + 1)


class CmpLayoutSymFast(CmpLayoutSym):
    """Iteration 3: v2 + switching nets on the tracks closest to the devices (short li1
    stubs for outp/outn, x/y, tail, qp/qn), static nets (vdd, vss, clk, inputs) on top,
    and a tighter track pitch."""

    ROWS = [("outn", "outp"), ("outp", "outn"), ("x", "y"), ("tail", "tail"), ("qp", "qn"),
            ("inp", "inn"), ("clk", "clk"), ("vss", "vss"), ("vdd", "vdd")]
    TRACK_PITCH = 0.44


# ======================================================================= DRC
def drc(lay) -> dict:
    ly, top = lay.layout, lay.top

    def reg(name):
        return db.Region(top.begin_shapes_rec(lay.li[name])).merged()

    diff, poly, licon = reg("diff"), reg("poly"), reg("licon")
    regs = {k: reg(k) for k in ("diff", "tap", "poly", "licon", "li1", "mcon", "met1", "nwell", "nsdm",
                                "psdm", "via", "met2")}
    regs["gate"] = poly & diff
    regs["licon_d"] = licon & (diff + regs["tap"])
    regs["licon_p"] = licon & poly
    regs["pdiff"] = diff & regs["psdm"]
    regs["ndiff"] = diff & regs["nsdm"]
    out = {}
    for name, kind, lays, val in RULES:
        d = round(val / DBU)
        if kind == "width":
            v = regs[lays].width_check(d)
        elif kind == "space":
            v = regs[lays].space_check(d)
        elif kind == "enclosing":
            a, b = lays
            if lays == ("poly", "gate"):
                # gate endcap: the gate edges lying on the diff boundary (top/bottom ends)
                # must be enclosed by poly by >= value
                ends = regs["gate"].edges() & diff.edges()
                v = ends.enclosed_check(poly.edges(), d)
            else:
                v = regs[b].enclosed_check(regs[a], d)
        elif kind == "separation":
            a, b = lays
            v = regs[a].separation_check(regs[b], d)
        elif kind == "overlap":
            a, b = lays
            ov = regs[a] & regs[b]
            out[name] = ov.count()
            continue
        out[name] = v.count()
    return out


# ======================================================================= extraction / LVS
def extract(lay):
    """Device + connectivity extraction with KLayout; returns (LayoutToNetlist, layers)."""
    ly, top = lay.layout, lay.top
    l2n = db.LayoutToNetlist(db.RecursiveShapeIterator(ly, top, []))
    lr = {k: l2n.make_layer(ly.layer(*v), k) for k, v in L.items() if k != "met1_lbl"}
    lbl = l2n.make_text_layer(ly.layer(*L["met1_lbl"]), "met1_lbl")
    pdiff = lr["diff"] & lr["psdm"]
    ndiff = lr["diff"] & lr["nsdm"]
    pg = pdiff & lr["poly"]
    ng = ndiff & lr["poly"]
    psd = pdiff - pg
    nsd = ndiff - ng
    ptap = lr["tap"] & lr["psdm"]
    ntap = lr["tap"] & lr["nsdm"]
    sub = lr["sub"] - lr["nwell"]
    for r_, n_ in ((pg, "pg"), (ng, "ng"), (psd, "psd"), (nsd, "nsd"), (ptap, "ptap"), (ntap, "ntap"),
                   (sub, "subs")):
        l2n.register(r_, n_)
    l2n.extract_devices(db.DeviceExtractorMOS4Transistor("NMOS"),
                        {"SD": nsd, "G": ng, "tG": lr["poly"], "W": sub})
    l2n.extract_devices(db.DeviceExtractorMOS4Transistor("PMOS"),
                        {"SD": psd, "G": pg, "tG": lr["poly"], "W": lr["nwell"]})
    for r_ in [psd, nsd, lr["poly"], lr["licon"], lr["li1"], lr["mcon"], lr["met1"], ptap, ntap,
               lr["nwell"], sub, lr["via"], lr["met2"]]:
        l2n.connect(r_)
    l2n.connect(lr["met1"], lr["via"])
    l2n.connect(lr["via"], lr["met2"])
    for a in (psd, nsd, lr["poly"], ptap, ntap):
        l2n.connect(a, lr["licon"])
    l2n.connect(lr["licon"], lr["li1"])
    l2n.connect(lr["li1"], lr["mcon"])
    l2n.connect(lr["mcon"], lr["met1"])
    l2n.connect(lr["met1"], lbl)
    l2n.connect(ntap, lr["nwell"])
    l2n.connect(ptap, sub)
    l2n.extract_netlist()
    return l2n, {"poly": lr["poly"], "li1": lr["li1"], "met1": lr["met1"], "met2": lr["met2"],
                 "diff": lr["diff"]}


def reference_netlist(sz: CmpSizing = CmpSizing()) -> db.Netlist:
    nl = db.Netlist()
    cls = {"n": db.DeviceClassMOS4Transistor(), "p": db.DeviceClassMOS4Transistor()}
    cls["n"].name, cls["p"].name = "NMOS", "PMOS"
    for c in cls.values():
        nl.add(c)
    circ = db.Circuit()
    circ.name = "cmp"
    nl.add(circ)
    nets = {}

    def net(n):
        if n not in nets:
            nets[n] = circ.create_net(n)
        return nets[n]

    for pn in PINS:
        pin = circ.create_pin(pn)
        circ.connect_pin(pin, net(pn))
    for d in devices(sz):
        dv = circ.create_device(cls[d.kind], d.name)
        for term, n in (("D", d.d), ("G", d.g), ("S", d.s), ("B", d.b)):
            dv.connect_terminal(term, net(n))
        dv.set_parameter("W", d.w)
        dv.set_parameter("L", d.l)
    return nl


def lvs(lay, l2n: Optional[db.LayoutToNetlist] = None) -> tuple[bool, str]:
    l2n = l2n or extract(lay)[0]
    ext = l2n.netlist().dup()
    ref = reference_netlist(lay.sz)
    for nl in (ext, ref):
        nl.combine_devices()
        nl.make_top_level_pins()
        nl.purge()
    circ = ext.circuit_by_name("cmp")
    # top-level pins from labels
    for pn in PINS:
        n = circ.net_by_name(pn)
        if n is not None and not any(p.pin().name() == pn for p in n.each_pin()):
            pin = circ.create_pin(pn)
            circ.connect_pin(pin, n)
    cmp = db.NetlistComparer()
    logger = []

    class Log(db.GenericNetlistCompareLogger):
        def net_mismatch(self, a, b, msg=""):
            logger.append(f"net mismatch: {a.expanded_name() if a else None} / {b.expanded_name() if b else None}")

        def device_mismatch(self, a, b, msg=""):
            logger.append(f"device mismatch: {a.expanded_name() if a else None} / {b.expanded_name() if b else None}")

    ok = cmp.compare(ext, ref, Log())
    return ok, "\n".join(logger[:40])


# ======================================================================= PEX
@dataclass
class Pex:
    devices: list            # dict per extracted device (finger)
    c_ground: dict           # net -> F
    c_couple: dict           # (net_a, net_b) -> F
    summary: dict = field(default_factory=dict)


def _boxes(region: db.Region):
    """Exact rectangles (rectilinear layout -> horizontal trapezoid decomposition)."""
    return [p.bbox() for p in region.merged().decompose_trapezoids_to_region().each()]


def pex(lay, coeff: dict = PEX_COEFF) -> Pex:
    l2n, lr = extract(lay)
    nl = l2n.netlist()
    circ = nl.circuit_by_name("cmp")
    devs = []
    for d in circ.each_device():
        kind = "n" if d.device_class().name == "NMOS" else "p"
        p = {k: d.parameter(k) for k in ("W", "L", "AS", "AD", "PS", "PD")}
        devs.append({"kind": kind, "d": d.net_for_terminal("D").expanded_name(),
                     "g": d.net_for_terminal("G").expanded_name(),
                     "s": d.net_for_terminal("S").expanded_name(),
                     "b": d.net_for_terminal("B").expanded_name(), **p})
    # per-net geometry
    field_poly = lr["poly"] - lr["diff"]
    layers = {"poly": field_poly, "li1": lr["li1"], "met1": lr["met1"], "met2": lr["met2"]}
    netgeo = {}
    for net in circ.each_net():
        name = net.expanded_name()
        g = {}
        for k, reg in layers.items():
            r = l2n.shapes_of_net(net, reg, True)
            g[k] = r.merged()
        netgeo[name] = g
    cg, cc = {}, {}
    um2 = DBU * DBU
    for name, g in netgeo.items():
        c = 0.0
        for k, r in g.items():
            c += coeff["area"][k] * r.area() * um2 + coeff["fringe"][k] * r.perimeter() * DBU
        cg[name] = c
    names = list(netgeo)
    smax = coeff["lateral_max_um"] / DBU
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            c = 0.0
            for (la, lb), cov in coeff["overlap"].items():
                c += cov * ((netgeo[a][la] & netgeo[b][lb]).area() + (netgeo[b][la] & netgeo[a][lb]).area()) * um2
            for lyr, (cl, s0) in coeff["lateral"].items():
                for ba in _boxes(netgeo[a][lyr]):
                    for bb in _boxes(netgeo[b][lyr]):
                        # facing in x
                        ov_y = min(ba.top, bb.top) - max(ba.bottom, bb.bottom)
                        gap_x = max(bb.left - ba.right, ba.left - bb.right)
                        if ov_y > 0 and 0 < gap_x <= smax:
                            c += cl * ov_y * DBU * (s0 / (gap_x * DBU))
                        ov_x = min(ba.right, bb.right) - max(ba.left, bb.left)
                        gap_y = max(bb.bottom - ba.top, ba.bottom - bb.top)
                        if ov_x > 0 and 0 < gap_y <= smax:
                            c += cl * ov_x * DBU * (s0 / (gap_y * DBU))
            if c > 1e-19:
                cc[(a, b)] = c
    return Pex(devs, cg, cc, {"n_devices": len(devs), "n_nets": len(names)})


def pex_subckt(px: Pex, pdk, name: str = "cmp") -> str:
    """Post-layout subckt: extracted devices (per finger, with AS/AD/PS/PD) + parasitic C."""
    lines = [f".subckt {name} " + " ".join(PINS)]
    for i, d in enumerate(px.devices):
        t = pdk.nmos if d["kind"] == "n" else pdk.pmos
        lines.append(f"x{d['kind']}{i} {d['d']} {d['g']} {d['s']} {d['b']} {t.model} w={d['W']:.4g} "
                     f"l={d['L']:.4g} as={d['AS']:.4g} ad={d['AD']:.4g} ps={d['PS']:.4g} pd={d['PD']:.4g}")
    k = 0
    gnd = "vss"
    for net, c in px.c_ground.items():
        if net in (gnd,) or c <= 0:
            continue
        lines.append(f"cpg{k} {net} {gnd} {c:.4e}")
        k += 1
    for (a, b), c in px.c_couple.items():
        lines.append(f"cpc{k} {a} {b} {c:.4e}")
        k += 1
    lines.append(f".ends {name}")
    return "\n".join(lines)
