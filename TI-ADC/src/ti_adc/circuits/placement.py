"""PCell-based placement of the StrongARM comparator (placement only, no routing).

The code is organised as the placement steps, in order:

  Step 1  pcell_mos / pcell_tap   - a stand-in for the PDK's parameterised cells
  Step 2  read_abstract           - what the placer is allowed to know about a PCell
  Step 3  split_into_units        - devices -> unit PCell instances (finger planning)
  Step 4  plan_rows               - which units go in which row, in which order (patterns)
  Step 5  build_row               - left-to-right placement with abutment / rule gaps
  Step 6  stack_rows              - rows stacked with rule-derived vertical gaps
  Step 7  draw_wells_implants     - n-well and implant regions around row groups
  Step 8  checks                  - DRC, symmetry, centroids, shared diffusion, flylines

A real PDK PCell (Virtuoso / KLayout) would replace Step 1; Steps 2-8 only use the
PCell's outline and pin shapes, so they stay the same.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import klayout.db as db

from .comparator1g import PINS, CmpSizing, Dev, devices
from .layout_cmp import DBU, L, PEX_COEFF, R

PIN = (67, 16)        # li1 pin purpose
PIN_LBL = (67, 5)     # li1 label purpose
BOUNDARY = (235, 0)   # PCell outline (placement boundary)
E = R["diff_enc_licon"]          # 0.06  diff around a contact
SD = R["licon"]                  # 0.17  contact / li1 column width
PITCH = 0.68                     # source/drain column pitch (see Part 1 of the notes)
COL = 2 * E + SD                 # 0.29  width of one S/D contact column incl. diff overlap


def _box(x1, y1, x2, y2):
    return db.Box(round(x1 / DBU), round(y1 / DBU), round(x2 / DBU), round(y2 / DBU))


# =============================================================================== Step 1
def pcell_mos(ly: db.Layout, kind: str, wf: float, l: float, nf: int) -> db.Cell:
    """Stand-in PDK PCell: an nf-finger MOS, finger width wf, length l.

    Like a real PCell it knows nothing about nets: its pins are just named
    "S", "D", "G" (every source column, drain column, gate contact).
    Columns alternate S D S D ... from left to right.
    """
    name = f"{kind}mos_w{wf:g}_l{l:g}_nf{nf}"
    c = ly.cell(name)
    if c is not None:
        return c                                   # PCell cache: same parameters -> same cell
    c = ly.create_cell(name)
    lay = {k: ly.layer(*v) for k, v in L.items()}
    pin, lbl, bnd = ly.layer(*PIN), ly.layer(*PIN_LBL), ly.layer(*BOUNDARY)
    w_diff = 2 * E + nf * PITCH + SD
    c.shapes(lay["diff"]).insert(_box(0, 0, w_diff, wf))
    for k in range(nf + 1):                        # source / drain contact columns
        x = E + k * PITCH
        n = max(1, int((wf - 2 * E - SD) // (2 * SD)) + 1)
        y0 = (wf - ((n - 1) * 2 * SD + SD)) / 2
        for i in range(n):
            c.shapes(lay["licon"]).insert(_box(x, y0 + i * 2 * SD, x + SD, y0 + i * 2 * SD + SD))
        c.shapes(lay["li1"]).insert(_box(x, 0, x + SD, wf))
        c.shapes(pin).insert(_box(x, 0, x + SD, wf))
        c.shapes(lbl).insert(db.Text("S" if k % 2 == 0 else "D", db.Trans(round((x + SD / 2) / DBU),
                                                                          round(wf / 2 / DBU))))
    yc = wf + R["polylicon_diff_s"]                # gate contact row above the diffusion
    for k in range(nf):                            # gates
        xg = E + k * PITCH + 0.34 + SD / 2
        c.shapes(lay["poly"]).insert(_box(xg - l / 2, -R["poly_endcap"], xg + l / 2, yc))
        px = SD / 2 + R["poly_enc_licon"]
        c.shapes(lay["poly"]).insert(_box(xg - px, yc - R["poly_enc_licon"], xg + px, yc + SD + R["poly_enc_licon"]))
        c.shapes(lay["licon"]).insert(_box(xg - SD / 2, yc, xg + SD / 2, yc + SD))
        c.shapes(lay["npc"]).insert(_box(xg - SD / 2 - 0.1, yc - 0.1, xg + SD / 2 + 0.1, yc + SD + 0.1))
        c.shapes(lay["li1"]).insert(_box(xg - SD / 2, yc - 0.08, xg + SD / 2, yc + SD + 0.08))
        c.shapes(pin).insert(_box(xg - SD / 2, yc - 0.08, xg + SD / 2, yc + SD + 0.08))
        c.shapes(lbl).insert(db.Text("G", db.Trans(round(xg / DBU), round((yc + SD / 2) / DBU))))
    bb = c.bbox()
    c.shapes(bnd).insert(bb)                       # the outline the placer sees
    return c


def pcell_tap(ly: db.Layout, width: float) -> db.Cell:
    """Stand-in substrate / well tap strip PCell with one pin "B"."""
    name = f"tap_w{width:.2f}"
    c = ly.cell(name)
    if c is not None:
        return c
    c = ly.create_cell(name)
    lay = {k: ly.layer(*v) for k, v in L.items()}
    pin, lbl, bnd = ly.layer(*PIN), ly.layer(*PIN_LBL), ly.layer(*BOUNDARY)
    h = 2 * E + SD
    c.shapes(lay["tap"]).insert(_box(0, 0, width, h))
    n = int((width - 2 * E - 0.16) // (2 * SD)) + 1
    for i in range(n):
        x = E + 0.08 + i * 2 * SD
        c.shapes(lay["licon"]).insert(_box(x, E, x + SD, E + SD))
    c.shapes(lay["li1"]).insert(_box(E, E, width - E, E + SD))
    c.shapes(pin).insert(_box(E, E, width - E, E + SD))
    c.shapes(lbl).insert(db.Text("B", db.Trans(round(width / 2 / DBU), round(h / 2 / DBU))))
    c.shapes(bnd).insert(c.bbox())
    return c


# =============================================================================== Step 2
@dataclass
class Abstract:
    """Everything the placer uses: the outline and the named pin rectangles."""
    boundary: db.DBox
    pins: dict                       # "S" / "D" / "G" / "B" -> [DBox, ...]  (left to right)


def read_abstract(ly: db.Layout, cell: db.Cell, trans: db.DCplxTrans = db.DCplxTrans()) -> Abstract:
    bnd = next(cell.shapes(ly.layer(*BOUNDARY)).each()).dbbox().transformed(trans)
    texts = [(s.text.string, db.DPoint(s.text.x * DBU, s.text.y * DBU))
             for s in cell.shapes(ly.layer(*PIN_LBL)).each()]
    pins: dict = {}
    for s in cell.shapes(ly.layer(*PIN)).each():
        b = s.dbbox()
        name = next(t for t, p in texts if b.contains(p))
        pins.setdefault(name, []).append(b.transformed(trans))
    for k in pins:
        pins[k].sort(key=lambda b: b.left)
    return Abstract(bnd, pins)


# =============================================================================== Step 3
@dataclass
class Unit:
    """One PCell instance = one piece of a schematic device."""
    name: str            # e.g. "m1a"
    dev: str             # schematic device, e.g. "m1" ("dum" for dummies)
    kind: str            # "n" / "p"
    wf: float
    l: float
    nf: int
    nets: dict           # {"S": net, "D": net, "G": net}
    mirror: bool = False

    def column_nets(self) -> list:
        """Nets of the S/D columns from left to right, as placed."""
        cols = [self.nets["S"] if k % 2 == 0 else self.nets["D"] for k in range(self.nf + 1)]
        return cols[::-1] if self.mirror else cols


def split_into_units(d: Dev, n_units: int, nf: int, tag: str = "abcdefgh") -> list[Unit]:
    """Split device d (total W) into n_units identical PCells with nf fingers each."""
    wf = d.w / (n_units * nf)
    return [Unit(f"{d.name}{tag[i]}", d.name, d.kind, wf, d.l, nf, {"S": d.s, "D": d.d, "G": d.g})
            for i in range(n_units)]


# =============================================================================== Step 4
PARTNER = {"m1": "m2", "m3": "m4", "m5": "m6", "m7": "m8", "m9": "m10", "mi1n": "mi2n",
           "mi1p": "mi2p", "m0": "m0", "dum": "dum"}
PARTNER.update({v: k for k, v in list(PARTNER.items())})


def mirror_half(left: list[Unit], devs: dict, swap: bool) -> list[Unit]:
    """Right half = mirror image of the left half (order reversed, each unit flipped).

    swap=True  : differential symmetry - each device is replaced by its partner
                 (m3 <-> m4 ...), so the left half carries one side of the circuit.
    swap=False : common-centroid symmetry - the SAME device appears on both sides,
                 so every device is symmetric about the axis on its own.
    """
    count: dict = {}
    for u in left:
        count[u.dev] = count.get(u.dev, 0) + 1
    right = []
    for u in reversed(left):
        dev = PARTNER[u.dev] if swap else u.dev
        k = count.get(dev, 0)
        count[dev] = k + 1
        nets = dict(u.nets) if dev == "dum" else {"S": devs[dev].s, "D": devs[dev].d, "G": devs[dev].g}
        right.append(Unit(f"{dev}{'abcdefgh'[k]}", dev, u.kind, u.wf, u.l, u.nf, nets, not u.mirror))
    return right


FINAL = CmpSizing(w_tail=8, w_in=8, w_latch_n=4, w_latch_p=4, w_reset=4, nf_big=4)


def plan_rows(sz: CmpSizing = FINAL) -> dict:
    """Placement pattern of every row, bottom to top.  Only the LEFT half is written;
    the right half is generated by mirror_half()."""
    devs = {d.name: d for d in devices(sz)}

    def units(name, n, nf):
        return split_into_units(devs[name], n, nf)

    in_unit = units("m1", 2, 2)[0]
    dummy = Unit("duma", "dum", "n", in_unit.wf, in_unit.l, 1, {"S": "tail", "D": "tail", "G": "vss"})
    inv_p = units("mi1p", 1, 1)[0]
    inv_p.mirror = True                              # its vdd source faces m9 -> can abut
    left = {
        # row name: (left half outer -> inner, swap?)
        "tail":    ([units("m0", 2, 2)[0]], False),                              # m0a | m0b
        "input":   ([dummy, units("m1", 2, 2)[0], units("m2", 2, 2)[0]], False),  # D A B | B A D
        "latch_n": ([units("mi1n", 1, 1)[0]] + units("m3", 2, 2), True),         # i A A | B B i
        "pmos":    ([inv_p] + units("m9", 2, 2) + units("m7", 2, 2) + units("m5", 2, 2), True),
    }
    rows, sym = {}, {}
    for k, (half, swap) in left.items():
        rows[k] = half + mirror_half(half, devs, swap)
        sym[k] = "differential mirror" if swap else "common centroid (plain mirror)"
    return {"rows": rows, "sym": sym, "devs": devs}


# =============================================================================== Step 5
SPACING = [  # (layer on the left/lower cell, layer on the right/upper cell, minimum space)
    ("diff", "diff", R["diff_s"]), ("poly", "poly", R["poly_s"]), ("li1", "li1", R["li_s"]),
    ("licon", "licon", R["licon_s"]), ("poly", "diff", R["poly_diff_s"]),
    ("diff", "poly", R["poly_diff_s"]), ("npc", "npc", 0.27), ("tap", "diff", R["diff_s"]),
    ("diff", "tap", R["diff_s"]), ("tap", "poly", R["poly_diff_s"]), ("poly", "tap", R["poly_diff_s"]),
]
WELL_RULE = [("diff", "diff", R["nwell_ndiff_s"] + R["nwell_enc_pdiff"])]  # ndiff..|nwell|..pdiff


def _extent(cell, trans, layer, side):
    """Extreme coordinate of one layer of a placed cell (side: left/right/bottom/top)."""
    ly = cell.layout()
    r = db.Region(cell.begin_shapes_rec(ly.layer(*L[layer]))).transformed(trans.to_itrans(DBU))
    if r.is_empty():
        return None
    b = r.bbox()
    return {"left": b.left, "right": b.right, "bottom": b.bottom, "top": b.top}[side] * DBU


def min_gap_x(a_cell, a_tr, b_cell, b_tr) -> tuple:
    """How far b must move right (from its trial position) so that every spacing rule
    between the two cells holds.  Returns (shift, binding rule)."""
    need, rule = -1e9, None
    for la, lb, s in SPACING:
        ra, lb_ = _extent(a_cell, a_tr, la, "right"), _extent(b_cell, b_tr, lb, "left")
        if ra is not None and lb_ is not None and ra - lb_ + s > need:
            need, rule = ra - lb_ + s, f"{la}-{lb} >= {s}"
    return need, rule


def can_abut(a: "Unit", b: "Unit") -> bool:
    """Diffusion sharing allowed: same type, same finger width, touching columns on one net."""
    return a.kind == b.kind and abs(a.wf - b.wf) < 1e-9 and a.column_nets()[-1] == b.column_nets()[0]


@dataclass
class Placed:
    unit: Unit
    cell: db.Cell
    trans: db.DCplxTrans
    abstract: "Abstract"
    how: str = ""                  # "first" / "abutted" / "gap 0.27 (diff-diff >= 0.27)"


def _trans(x, y, mirror, width):
    """Instance transformation: left outline edge at x; mirror = flip about the cell's own y axis."""
    if not mirror:
        return db.DCplxTrans(1.0, 0, False, db.DVector(x, y))
    return db.DCplxTrans(1.0, 180, True, db.DVector(x + width, y))


def build_row(ly: db.Layout, units: list, y: float = 0.0, abut: bool = True) -> list:
    """Place units left to right: share the S/D column with the previous unit when allowed,
    otherwise leave the smallest gap that satisfies every spacing rule."""
    placed = []
    for u in units:
        cell = pcell_mos(ly, u.kind, u.wf, u.l, u.nf)
        w = cell.dbbox().width()
        if not placed:
            x, how = 0.0, "first"
        elif abut and can_abut(placed[-1].unit, u):
            x, how = placed[-1].abstract.boundary.right - COL, "abutted (shared S/D column)"
        else:
            x = placed[-1].abstract.boundary.right             # outlines touching ...
            shift, rule = min_gap_x(placed[-1].cell, placed[-1].trans, cell, _trans(x, y, u.mirror, w))
            x += max(0.0, shift)                                # ... then pushed apart by the rules
            how = f"gap {max(0.0, shift):.3f} um (rule {rule})"
        tr = _trans(x, y, u.mirror, w)
        placed.append(Placed(u, cell, tr, read_abstract(ly, cell, tr), how))
    return placed


def row_span(row: list) -> tuple:
    return min(p.abstract.boundary.left for p in row), max(p.abstract.boundary.right for p in row)


def shift_row(row: list, dx: float, dy: float) -> list:
    out = []
    for p in row:
        tr = db.DCplxTrans(db.DVector(dx, dy)) * p.trans
        out.append(Placed(p.unit, p.cell, tr, read_abstract(p.cell.layout(), p.cell, tr), p.how))
    return out


# =============================================================================== Step 6
def min_gap_y(lower: list, upper: list, extra: list = ()) -> tuple:
    """Vertical distance between the two row origins (both rows built at y = 0) that
    satisfies every spacing rule between them.  Returns (distance, binding rule)."""
    need, rule = -1e9, None
    for la, lb, s in list(SPACING) + list(extra):
        tops = [t for t in (_extent(p.cell, p.trans, la, "top") for p in lower) if t is not None]
        bots = [b for b in (_extent(p.cell, p.trans, lb, "bottom") for p in upper) if b is not None]
        if tops and bots and max(tops) - min(bots) + s > need:
            need, rule = max(tops) - min(bots) + s, f"{la}-{lb} >= {s}"
    return need, rule


def tap_row(ly: db.Layout, net: str, width: float) -> list:
    cell = pcell_tap(ly, round(width, 2))
    tr = db.DCplxTrans(db.DVector(-cell.dbbox().width() / 2, 0))
    return [Placed(Unit(f"tap_{net}", "tap", "t", 0, 0, 0, {"B": net}), cell, tr,
                   read_abstract(ly, cell, tr), "tap strip")]


@dataclass
class Placement:
    layout: db.Layout
    top: db.Cell
    li: dict
    rows: dict                       # row name -> [Placed], bottom to top
    sym: dict
    gaps: dict = field(default_factory=dict)


ORDER = ["ptap", "tail", "input", "latch_n", "pmos", "ntap"]


def place(sz: CmpSizing = FINAL, abut: bool = True, upto: str = "ntap") -> Placement:
    """Steps 4-7: plan rows, build each row, centre it on the axis x = 0, stack the rows."""
    plan = plan_rows(sz)
    ly = db.Layout()
    ly.dbu = DBU
    top = ly.create_cell("cmp_placed")
    li = {k: ly.layer(*v) for k, v in L.items()}
    for extra in (PIN, PIN_LBL, BOUNDARY):
        ly.layer(*extra)
    built = {}
    for k in ("tail", "input", "latch_n", "pmos"):
        row = build_row(ly, plan["rows"][k], 0.0, abut)
        a, b = row_span(row)
        built[k] = shift_row(row, -(a + b) / 2, 0.0)              # centre on the symmetry axis
    wn = max(row_span(built[k])[1] - row_span(built[k])[0] for k in ("tail", "input", "latch_n"))
    built["ptap"] = tap_row(ly, "vss", wn)
    built["ntap"] = tap_row(ly, "vdd", row_span(built["pmos"])[1] - row_span(built["pmos"])[0])
    rows, gaps, y = {"ptap": built["ptap"]}, {}, 0.0
    for lower, upper in zip(ORDER, ORDER[1:]):
        if ORDER.index(upper) > ORDER.index(upto):
            break
        dy, rule = min_gap_y(built[lower], built[upper], WELL_RULE if upper == "pmos" else [])
        y += dy
        rows[upper] = shift_row(built[upper], 0.0, y)
        gaps[f"{lower} -> {upper}"] = (dy, rule)
    for row in rows.values():
        for p in row:
            top.insert(db.DCellInstArray(p.cell.cell_index(), p.trans))
    pl = Placement(ly, top, li, rows, plan["sym"], gaps)
    if upto == "ntap":
        draw_wells_implants(pl)
    return pl


# =============================================================================== Step 7
def _diff_ext(pl: Placement, rownames, side):
    vals = [v for rn in rownames for p in pl.rows[rn] for lyr in ("diff", "tap")
            for v in [_extent(p.cell, p.trans, lyr, side)] if v is not None]
    return min(vals) if side in ("left", "bottom") else max(vals)


def draw_wells_implants(pl: Placement) -> None:
    """Implant bands split half-way between rows of different type; n-well around the
    PMOS row and its tap.  (Drawn by the placer, not inside the PCells.)"""
    e, w = R["sdm_enc_diff"], R["nwell_enc_pdiff"]

    def band(layer, rownames, y1, y2):
        x1, x2 = _diff_ext(pl, rownames, "left") - e, _diff_ext(pl, rownames, "right") + e
        pl.top.shapes(pl.li[layer]).insert(_box(x1, y1, x2, y2))

    m1 = (_diff_ext(pl, ["ptap"], "top") + _diff_ext(pl, ["tail"], "bottom")) / 2
    m2 = (_diff_ext(pl, ["latch_n"], "top") + _diff_ext(pl, ["pmos"], "bottom")) / 2
    m3 = (_diff_ext(pl, ["pmos"], "top") + _diff_ext(pl, ["ntap"], "bottom")) / 2
    band("psdm", ["ptap"], _diff_ext(pl, ["ptap"], "bottom") - e, m1)
    band("nsdm", ["tail", "input", "latch_n"], m1, m2)
    band("psdm", ["pmos"], m2, m3)
    band("nsdm", ["ntap"], m3, _diff_ext(pl, ["ntap"], "top") + e)
    pl.top.shapes(pl.li["nwell"]).insert(_box(
        _diff_ext(pl, ["pmos", "ntap"], "left") - w, _diff_ext(pl, ["pmos"], "bottom") - w,
        _diff_ext(pl, ["pmos", "ntap"], "right") + w, _diff_ext(pl, ["ntap"], "top") + w))


# =============================================================================== Step 8
def flat_view(pl: Placement):
    """A flat copy with the attribute names the DRC routine expects."""
    class V:
        pass
    v = V()
    v.layout = db.Layout()
    v.layout.dbu = DBU
    v.top = v.layout.create_cell("flat")
    v.top.copy_tree(pl.top)
    v.top.flatten(True)
    v.li = {k: v.layout.layer(*val) for k, val in L.items()}
    return v


def symmetry_report(pl: Placement, tol: float = 0.0015) -> list[dict]:
    """For every unit: is the expected unit placed at the mirrored position, flipped?"""
    out = []
    for rn, row in pl.rows.items():
        if rn in ("ptap", "ntap"):
            continue
        for p in row:
            b = p.abstract.boundary
            want = db.DBox(-b.right, b.bottom, -b.left, b.top)
            swap = pl.sym[rn].startswith("differential")
            partner = PARTNER.get(p.unit.dev, p.unit.dev) if swap else p.unit.dev
            ok = any(q.unit.dev == partner and abs(q.abstract.boundary.left - want.left) < tol and
                     abs(q.abstract.boundary.bottom - want.bottom) < tol and q.unit.mirror != p.unit.mirror
                     for q in row)
            out.append({"row": rn, "unit": p.unit.name, "partner": partner, "ok": ok})
    return out


def centroids(pl: Placement) -> dict:
    """Centroid of each device = mean position of its gate fingers."""
    pts: dict = {}
    for rn, row in pl.rows.items():
        for p in row:
            if p.unit.dev in ("dum", "tap"):
                continue
            for g in p.abstract.pins.get("G", []):
                pts.setdefault(p.unit.dev, []).append(g.center())
    return {d: db.DPoint(sum(q.x for q in v) / len(v), sum(q.y for q in v) / len(v)) for d, v in pts.items()}


def net_pins(pl: Placement) -> dict:
    """net -> list of pin centres (S/D columns and gate contacts)."""
    out: dict = {}
    for rn, row in pl.rows.items():
        for p in row:
            if p.unit.dev == "tap":
                out.setdefault(p.unit.nets["B"], []).extend(b.center() for b in p.abstract.pins["B"])
                continue
            cols = sorted(p.abstract.pins.get("S", []) + p.abstract.pins.get("D", []), key=lambda b: b.left)
            for b, net in zip(cols, p.unit.column_nets()):
                out.setdefault(net, []).append(b.center())
            for b in p.abstract.pins.get("G", []):
                out.setdefault(p.unit.nets["G"], []).append(b.center())
    # merge coincident pins (abutted columns are one physical column)
    for k, v in out.items():
        uniq = []
        for q in v:
            if not any(abs(q.x - r.x) < 1e-3 and abs(q.y - r.y) < 1e-3 for r in uniq):
                uniq.append(q)
        out[k] = uniq
    return out


def hpwl(points) -> float:
    xs, ys = [p.x for p in points], [p.y for p in points]
    return (max(xs) - min(xs)) + (max(ys) - min(ys)) if len(points) > 1 else 0.0


def mst_edges(points):
    """Minimum spanning tree (Prim) - the 'flylines' a router has to realise."""
    if len(points) < 2:
        return []
    inside, edges = {0}, []
    while len(inside) < len(points):
        best = None
        for i in inside:
            for j in range(len(points)):
                if j in inside:
                    continue
                d = abs(points[i].x - points[j].x) + abs(points[i].y - points[j].y)
                if best is None or d < best[0]:
                    best = (d, i, j)
        inside.add(best[2])
        edges.append((points[best[1]], points[best[2]]))
    return edges


def junction_area_by_net(pl: Placement) -> dict:
    """Source/drain diffusion area per net (abutted columns counted once)."""
    v = flat_view(pl)
    diff = db.Region(v.top.begin_shapes_rec(v.li["diff"])).merged()
    poly = db.Region(v.top.begin_shapes_rec(v.li["poly"])).merged()
    sd = (diff - poly).merged()
    pins = net_pins(pl)
    out: dict = {}
    for poly_ in sd.each():
        b = poly_.bbox()
        for net, pts in pins.items():
            if any(b.contains(db.Point(round(q.x / DBU), round(q.y / DBU))) for q in pts):
                out[net] = out.get(net, 0.0) + poly_.area() * DBU * DBU
                break
    return out


# ============================================================================ STEP 9
# Post-placement parasitic estimate: what the placement already fixes (diffusion
# area/perimeter per net) plus a wire estimate from the flylines (routing not done).
MET1_W = 0.14
WIRE_C_PER_UM = PEX_COEFF["area"]["met1"] * MET1_W + 2 * PEX_COEFF["fringe"]["met1"]   # F/um to substrate


def estimated_parasitics(pl: Placement, detour: float = 1.0) -> dict:
    """net -> {area, perim, wire_um, c_wire}: S/D diffusion area [um^2] and perimeter without the
    gate edges [um] (abutted columns counted once), MST wire length [um] and its capacitance [F]."""
    v = flat_view(pl)
    diff = db.Region(v.top.begin_shapes_rec(v.li["diff"])).merged()
    poly = db.Region(v.top.begin_shapes_rec(v.li["poly"])).merged()
    sd = (diff - poly).merged()
    pins = net_pins(pl)
    out = {n: {"area": 0.0, "perim": 0.0, "wire_um": 0.0, "c_wire": 0.0} for n in pins}
    for poly_ in sd.each():
        b = poly_.bbox()
        for net, pts in pins.items():
            if any(b.contains(db.Point(round(q.x / DBU), round(q.y / DBU))) for q in pts):
                one = db.Region(poly_)
                out[net]["area"] += poly_.area() * DBU * DBU
                out[net]["perim"] += (one.edges() - poly.edges()).length() * DBU
                break
    for net, pts in pins.items():
        wl = detour * sum(abs(a.x - b.x) + abs(a.y - b.y) for a, b in mst_edges(pts))
        out[net]["wire_um"] = wl
        out[net]["c_wire"] = wl * WIRE_C_PER_UM
    return out


def placement_subckt(pl: Placement, pdk, sz: CmpSizing = FINAL, name: str = "cmp") -> str:
    """Schematic devices + the placement estimate: per-net diffusion shared among the devices
    on that net (in proportion to width) and the flyline wire capacitance to vss."""
    est = estimated_parasitics(pl)
    devs = devices(sz)
    w_on = {}
    for d in devs:
        for n in (d.s, d.d):
            w_on[n] = w_on.get(n, 0.0) + d.w
    lines = [f".subckt {name} " + " ".join(PINS)]
    for d in devs:
        def share(n, key):
            return est.get(n, {}).get(key, 0.0) * d.w / w_on[n]
        lines.append(pdk.mos(d.name, d.d, d.g, d.s, d.b, d.w, d.l, d.kind) +
                     f" as={share(d.s, 'area'):.4g} ad={share(d.d, 'area'):.4g}"
                     f" ps={share(d.s, 'perim'):.4g} pd={share(d.d, 'perim'):.4g}")
    for k, (net, e) in enumerate(sorted(est.items())):
        if net not in ("vss", "vdd") and e["c_wire"] > 0:
            lines.append(f"cw{k} {net} vss {e['c_wire']:.4e}")
    lines.append(f".ends {name}")
    return "\n".join(lines)
