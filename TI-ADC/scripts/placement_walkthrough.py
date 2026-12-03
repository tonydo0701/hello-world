"""Step-by-step walkthrough of the comparator PLACEMENT (PCell based) -> PDF.

    SKY130_LIB=/path/to/sky130.lib.spice python scripts/placement_walkthrough.py   # -> results/placement/

Every figure is produced by the same code that is quoted in the PDF.
"""

from __future__ import annotations

import inspect
import os
import sys
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import klayout.db as db  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ti_adc.circuits import comparator1g as C  # noqa: E402
from ti_adc.circuits import layout_cmp as LC  # noqa: E402
from ti_adc.circuits import pdk as PDK  # noqa: E402
from ti_adc.circuits import placement as PL  # noqa: E402

OUT = os.path.join("results", "placement")
STYLE = {"nwell": ("#efe3b0", 0.6, 0), "nsdm": ("#9ecae1", 0.18, 0), "psdm": ("#fdae6b", 0.18, 0),
         "diff": ("#41ab5d", 0.65, 1), "tap": ("#1b7837", 0.8, 1), "poly": ("#d73027", 0.75, 2),
         "li1": ("#6a51a3", 0.35, 3), "licon": ("#111111", 0.9, 4), "npc": ("none", 0, 0)}
DEV_COL = {"m0": "#8c564b", "m1": "#1f77b4", "m2": "#ff7f0e", "m3": "#2ca02c", "m4": "#d62728",
           "m5": "#9467bd", "m6": "#e377c2", "m7": "#17becf", "m8": "#bcbd22", "m9": "#7f7f7f",
           "m10": "#aec7e8", "mi1n": "#c49c94", "mi2n": "#c49c94", "mi1p": "#c49c94", "mi2p": "#c49c94",
           "dum": "#bbbbbb", "tap": "#ffffff"}


def draw_layout(ax, ly, top, layers=("nwell", "nsdm", "psdm", "diff", "tap", "poly", "li1", "licon")):
    for name in layers:
        col, alpha, z = STYLE[name]
        if alpha == 0:
            continue
        it = top.begin_shapes_rec(ly.layer(*LC.L[name]))
        while not it.at_end():
            b = it.shape().dbbox().transformed(it.dtrans())
            ax.add_patch(mpatches.Rectangle((b.left, b.bottom), b.width(), b.height(), fc=col, ec="none",
                                            alpha=alpha, zorder=z))
            it.next()


def draw_outlines(ax, placed_rows, label=True, color_by_dev=True, fs=6):
    for row in placed_rows:
        for p in row:
            b = p.abstract.boundary
            c = DEV_COL.get(p.unit.dev, "k") if color_by_dev else "k"
            ax.add_patch(mpatches.Rectangle((b.left, b.bottom), b.width(), b.height(), fill=False,
                                            ec=c, lw=1.2, ls="--", zorder=6))
            if label:
                ax.text(b.center().x, b.bottom - 0.12, p.unit.name + (" (flip)" if p.unit.mirror else ""),
                        ha="center", va="top", fontsize=fs, color=c, zorder=7, fontweight="bold")


def finish(ax, title, pad=0.6):
    ax.set_aspect("equal")
    ax.autoscale_view()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    ax.set_xlabel("x [um]")
    ax.set_ylabel("y [um]")
    ax.set_title(title, fontsize=10)
    ax.grid(alpha=0.15)


def legend(ax, extra=()):
    h = [mpatches.Patch(color=STYLE[k][0], alpha=max(STYLE[k][1], 0.4), label=k)
         for k in ("diff", "tap", "poly", "li1", "licon", "nwell", "nsdm", "psdm")]
    ax.legend(handles=h + list(extra), fontsize=6, ncol=9, loc="upper center", bbox_to_anchor=(0.5, -0.2))


def save(fig, name):
    p = os.path.join(OUT, name)
    fig.savefig(p, dpi=170, bbox_inches="tight")
    plt.close(fig)
    return p


# ============================================================================== figures
def fig_step1():
    ly = db.Layout()
    ly.dbu = PL.DBU
    cell = PL.pcell_mos(ly, "n", 2.0, 0.15, 2)
    ab = PL.read_abstract(ly, cell)
    fig, ax = plt.subplots(figsize=(7, 5))
    draw_layout(ax, ly, cell, ("diff", "poly", "li1", "licon"))
    b = ab.boundary
    ax.add_patch(mpatches.Rectangle((b.left, b.bottom), b.width(), b.height(), fill=False, ec="k", lw=1.5,
                                    ls="--", zorder=8))
    ax.text(b.right + 0.05, b.top, "outline\n(boundary layer)", fontsize=7, va="top")
    for term, boxes in ab.pins.items():
        for bx in boxes:
            ax.add_patch(mpatches.Rectangle((bx.left, bx.bottom), bx.width(), bx.height(), fill=False,
                                            ec="red", lw=1.6, zorder=9))
            ax.text(bx.center().x, bx.center().y, term, color="red", fontsize=11, ha="center", va="center",
                    fontweight="bold", zorder=10)
    finish(ax, "Step 1-2: one PCell instance (NMOS, W=4 um as nf=2 x 2 um, L=0.15 um)\n"
               "red = pin shapes the placer reads; dashed = outline", 0.4)
    legend(ax)
    return save(fig, "step1_pcell.png"), ab


def fig_step4(plan):
    fig, ax = plt.subplots(figsize=(10, 3.6))
    order = ["tail", "input", "latch_n", "pmos"]
    for r, k in enumerate(order):
        units = plan["rows"][k]
        n = len(units)
        for i, u in enumerate(units):
            x = i - n / 2
            ax.add_patch(mpatches.Rectangle((x, r), 0.95, 0.8, fc=DEV_COL.get(u.dev, "#ccc"), ec="k", lw=0.6,
                                            alpha=0.85))
            ax.text(x + 0.475, r + 0.4, u.name + ("\n(flip)" if u.mirror else ""), ha="center", va="center",
                    fontsize=6)
        ax.text(-9.6, r + 0.4, f"{k}\n{plan['sym'][k]}", fontsize=7, va="center")
    ax.axvline(0, color="k", ls=":", lw=1)
    ax.text(0.05, 4.05, "symmetry axis", fontsize=7)
    ax.set_xlim(-10, 8)
    ax.set_ylim(-0.3, 4.3)
    ax.axis("off")
    ax.set_title("Step 4: placement plan (one box = one PCell instance; written: left half, generated: right half)",
                 fontsize=10)
    return save(fig, "step4_plan.png")


def fig_step5():
    paths = []
    for name, abut in (("no_abut", False), ("abut", True)):
        ly = db.Layout()
        ly.dbu = PL.DBU
        for l_ in (PL.PIN, PL.PIN_LBL, PL.BOUNDARY):
            ly.layer(*l_)
        plan = PL.plan_rows()
        row = PL.build_row(ly, plan["rows"]["input"], 0.0, abut)
        top = ly.create_cell("row")
        for p in row:
            top.insert(db.DCellInstArray(p.cell.cell_index(), p.trans))
        fig, ax = plt.subplots(figsize=(10, 3.2))
        draw_layout(ax, ly, top, ("diff", "poly", "li1", "licon"))
        draw_outlines(ax, [row])
        if abut:
            for p in row:
                if p.how.startswith("abutted"):
                    x = p.abstract.boundary.left + PL.COL / 2
                    ax.plot(x, -0.42, "^", color="k", ms=6, zorder=9)
        a, b = PL.row_span(row)
        finish(ax, f"Step 5: input-pair row {'WITH' if abut else 'WITHOUT'} abutment - width {b - a:.2f} um"
                   + ("  (black triangles = shared S/D columns)" if abut else ""), 0.3)
        legend(ax)
        paths.append(save(fig, f"step5_input_{name}.png"))
    # latch row: shows rule gaps where nets differ
    ly = db.Layout()
    ly.dbu = PL.DBU
    for l_ in (PL.PIN, PL.PIN_LBL, PL.BOUNDARY):
        ly.layer(*l_)
    row = PL.build_row(ly, PL.plan_rows()["rows"]["latch_n"], 0.0, True)
    top = ly.create_cell("row")
    for p in row:
        top.insert(db.DCellInstArray(p.cell.cell_index(), p.trans))
    fig, ax = plt.subplots(figsize=(10, 3.0))
    draw_layout(ax, ly, top, ("diff", "poly", "li1", "licon"))
    draw_outlines(ax, [row])
    for p in row:
        if p.how.startswith("gap"):
            x = p.abstract.boundary.left
            ax.plot(x - 0.135, -0.42, "v", color="red", ms=6, zorder=9)
            ax.text(x - 0.135, -0.55, "0.27", color="red", fontsize=6, ha="center", va="top", zorder=9)
    finish(ax, "Step 5: NMOS latch row - abut where columns share a net; red = 0.27 um diff-diff rule gap", 0.5)
    legend(ax)
    paths.append(save(fig, "step5_latch_row.png"))
    return paths


def fig_step6(pl_rows):
    fig, ax = plt.subplots(figsize=(10, 7))
    draw_layout(ax, pl_rows.layout, pl_rows.top, ("diff", "tap", "poly", "li1", "licon"))
    draw_outlines(ax, pl_rows.rows.values(), fs=5)
    names = list(pl_rows.rows)
    for lower, upper in zip(names, names[1:]):
        dy, rule = pl_rows.gaps[f"{lower} -> {upper}"]
        yb = min(p.abstract.boundary.bottom for p in pl_rows.rows[upper])
        ax.text(9.6, yb, f"{lower} -> {upper}:\nrow pitch {dy:.2f} um\nset by {rule}", fontsize=6, va="center")
    finish(ax, "Step 6: rows stacked - each vertical gap computed from the rules of the two rows", 0.4)
    ax.set_xlim(ax.get_xlim()[0], 13.5)
    legend(ax)
    return save(fig, "step6_stacked.png")


def fig_step7(pl):
    fig, ax = plt.subplots(figsize=(10, 7))
    draw_layout(ax, pl.layout, pl.top)
    draw_outlines(ax, pl.rows.values(), fs=5)
    ax.axvline(0, color="k", ls=":", lw=1)
    finish(ax, "Step 7: n-well around the PMOS row + tap; implant bands split between rows of different type", 0.4)
    legend(ax)
    return save(fig, "step7_final.png")


def fig_step8(pl):
    cents = PL.centroids(pl)
    fig, ax = plt.subplots(figsize=(10, 7))
    draw_layout(ax, pl.layout, pl.top, ("nwell", "diff", "tap", "poly"))
    draw_outlines(ax, pl.rows.values(), label=False)
    for d, c in cents.items():
        ax.plot(c.x, c.y, "o", color=DEV_COL.get(d, "k"), ms=7, mec="k", zorder=12)
        ax.text(c.x + 0.15, c.y + 0.15, d, fontsize=7, zorder=12)
    ax.axvline(0, color="k", ls=":", lw=1)
    finish(ax, "Step 8a: device centroids (mean gate position). m1 and m2 coincide = common centroid", 0.4)
    p1 = save(fig, "step8_centroids.png")

    pins = PL.net_pins(pl)
    nets = ["outp", "outn", "x", "y", "tail", "clk", "inp", "inn"]
    cols = {"outp": "#d62728", "outn": "#1f77b4", "x": "#2ca02c", "y": "#9467bd", "tail": "#8c564b",
            "clk": "#ff7f0e", "inp": "#17becf", "inn": "#e377c2"}
    fig, ax = plt.subplots(figsize=(10, 7))
    draw_layout(ax, pl.layout, pl.top, ("nwell", "diff", "poly"))
    hs = []
    for n in nets:
        for a, b in PL.mst_edges(pins[n]):
            ax.plot([a.x, b.x], [a.y, b.y], "-", color=cols[n], lw=1.1, zorder=12)
        ax.plot([q.x for q in pins[n]], [q.y for q in pins[n]], "o", color=cols[n], ms=3, zorder=13)
        hs.append(mpatches.Patch(color=cols[n], label=f"{n}: {len(pins[n])} pins, HPWL {PL.hpwl(pins[n]):.1f} um"))
    ax.axvline(0, color="k", ls=":", lw=1)
    finish(ax, "Step 8b: flylines (minimum spanning tree per net) = the connections routing must realise", 0.4)
    ax.legend(handles=hs, fontsize=6, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    p2 = save(fig, "step8_flylines.png")
    return p1, p2, cents, pins



# ============================================================================== schematic
CRIT = [  # (number, nodes, unused, colour, net)
    (1, "inp / inn", None, "#1f77b4", "inp"),
    (2, "tail", None, "#8c564b", "tail"),
    (3, "x / y", None, "#2ca02c", "x"),
    (4, "outp / outn", None, "#d62728", "outn"),
    (5, "qp / qn", None, "#9467bd", "qp"),
    (6, "clk", None, "#ff7f0e", "clk"),
]


def _mos(ax, x, y, gate_right=False, p=False, name="", gate_net="", gate_len=0.45, lw=1.3):
    """Draw a MOSFET: drain/source leads at (x, y +- 0.5); returns the gate lead end."""
    s = 1 if gate_right else -1
    k = dict(color="k", lw=lw, solid_capstyle="butt")
    ax.plot([x, x, x + s * 0.12], [y + 0.5, y + 0.25, y + 0.25], **k)
    ax.plot([x, x, x + s * 0.12], [y - 0.5, y - 0.25, y - 0.25], **k)
    ax.plot([x + s * 0.12] * 2, [y - 0.3, y + 0.3], **k)
    ax.plot([x + s * 0.22] * 2, [y - 0.22, y + 0.22], **k)
    g0 = x + s * 0.22
    if p:
        ax.add_patch(mpatches.Circle((g0 + s * 0.06, y), 0.06, fill=False, lw=lw))
        g0 += s * 0.12
    gx = x + s * gate_len
    ax.plot([g0, gx], [y, y], **k)
    if not p:  # arrow on the source (bottom) lead for NMOS
        ax.annotate("", xy=(x + s * 0.02, y - 0.25), xytext=(x + s * 0.12, y - 0.25),
                    arrowprops=dict(arrowstyle="-|>", lw=0.8, color="k", mutation_scale=7))
    ax.text(x - s * 0.08, y, name, ha="left" if s < 0 else "right", va="center", fontsize=7.5,
            color="#333", fontweight="bold")
    if gate_net:
        ax.text(gx + s * 0.05, y, gate_net, ha="left" if gate_right else "right", va="center", fontsize=7.5,
                color="#555", style="italic")
    return gx, y


def _wire(ax, pts, lw=1.3, color="k"):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle="round")


def _dot(ax, x, y):
    ax.add_patch(mpatches.Circle((x, y), 0.05, color="k"))


def _inv(ax, x, y, nin, nout):
    ax.add_patch(mpatches.Polygon([(x, y - 0.3), (x, y + 0.3), (x + 0.5, y)], fill=False, lw=1.3))
    ax.add_patch(mpatches.Circle((x + 0.56, y), 0.06, fill=False, lw=1.3))
    _wire(ax, [(x - 0.4, y), (x, y)])
    _wire(ax, [(x + 0.62, y), (x + 1.0, y)])
    ax.text(x - 0.45, y, nin, ha="right", va="center", fontsize=7.5, style="italic", color="#555")
    ax.text(x + 1.05, y, nout, ha="left", va="center", fontsize=8, fontweight="bold")


def fig_schematic():
    """StrongARM + output inverters, critical nodes numbered (see the table in the PDF)."""
    fig, ax = plt.subplots(figsize=(9.2, 6.2))
    VDD, VSS = 8.9, 1.1
    _wire(ax, [(0.2, VDD), (9.8, VDD)], lw=2)
    _wire(ax, [(0.2, VSS), (9.8, VSS)], lw=2)
    ax.text(0.1, VDD, "vdd", ha="right", va="center", fontsize=9, fontweight="bold")
    ax.text(0.1, VSS, "vss", ha="right", va="center", fontsize=9, fontweight="bold")
    yp, yl, yi, yt, yo, yx = 7.8, 6.0, 4.2, 2.3, 6.9, 5.1
    for side in (-1, 1):
        def X(v):
            return 5 + side * (5 - v)
        out_g = side > 0                # reset / input gates point outwards
        in_g = side < 0                 # cross-coupled gates point to the centre
        nm = {-1: ("m9", "m7", "m5", "m3", "m1"), 1: ("m10", "m8", "m6", "m4", "m2")}[side]
        own, other = ("outn", "outp") if side < 0 else ("outp", "outn")
        _mos(ax, X(0.9), yp, out_g, True, nm[0], "clk")
        _mos(ax, X(2.3), yp, out_g, True, nm[1], "clk")
        g5 = _mos(ax, X(3.7), yp, in_g, True, nm[2], "")
        for xx in (X(0.9), X(2.3), X(3.7)):
            _wire(ax, [(xx, yp + 0.5), (xx, VDD)])
            _dot(ax, xx, VDD)
        g3 = _mos(ax, X(3.7), yl, in_g, False, nm[3], "")
        _wire(ax, [g5, (g5[0], g3[1]), g3])
        ax.text(g5[0] + 0.08 * (1 if side < 0 else -1), (yp + yl) / 2 - 0.05, other,
                ha="left" if side < 0 else "right", va="center", fontsize=8, style="italic", color="#555")
        # regeneration node: m7 drain - m5 drain - m3 drain
        _wire(ax, [(X(2.3), yp - 0.5), (X(2.3), yo), (X(3.7), yo)])
        _wire(ax, [(X(3.7), yp - 0.5), (X(3.7), yl + 0.5)])
        _dot(ax, X(3.7), yo)
        ax.text(X(3.0), yo + 0.08, own, ha="center", va="bottom", fontsize=8.5, fontweight="bold")
        # integration node: m9 drain - m3 source - m1 drain
        _wire(ax, [(X(0.9), yp - 0.5), (X(0.9), yx), (X(3.7), yx)])
        _wire(ax, [(X(3.7), yl - 0.5), (X(3.7), yi + 0.5)])
        _dot(ax, X(3.7), yx)
        ax.text(X(2.3), yx + 0.08, "x" if side < 0 else "y", ha="center", va="bottom", fontsize=8.5,
                fontweight="bold")
        _mos(ax, X(3.7), yi, out_g, False, nm[4], "inp" if side < 0 else "inn", gate_len=0.6)
    _wire(ax, [(3.7, yi - 0.5), (3.7, 3.2), (6.3, 3.2), (6.3, yi - 0.5)])
    _wire(ax, [(5, 3.2), (5, yt + 0.5)])
    _dot(ax, 5, 3.2)
    ax.text(5.1, 3.28, "tail", fontsize=8.5, fontweight="bold")
    _mos(ax, 5, yt, False, False, "m0", "clk", gate_len=0.6)
    _wire(ax, [(5, yt - 0.5), (5, VSS)])
    _dot(ax, 5, VSS)
    _inv(ax, 11.3, 6.9, "outn", "qp")
    _inv(ax, 11.3, 5.6, "outp", "qn")
    ax.text(11.55, 7.4, "mi1n / mi1p", ha="center", fontsize=7, color="#333")
    ax.text(11.55, 5.0, "mi2n / mi2p", ha="center", fontsize=7, color="#333")
    marks = {1: [(2.45, 4.55), (7.55, 4.55)], 2: [(5.65, 3.5)], 3: [(1.6, 5.45), (8.4, 5.45)],
             4: [(2.95, 6.55), (7.05, 6.55)], 5: [(12.95, 6.9), (12.95, 5.6)], 6: [(3.6, 2.3)]}
    for no, _, _, col, _ in CRIT:
        for (mx, my) in marks[no]:
            ax.add_patch(mpatches.Circle((mx, my), 0.2, color=col, zorder=5))
            ax.text(mx, my, str(no), ha="center", va="center", color="white", fontsize=8, fontweight="bold",
                    zorder=6)
    ax.text(0.2, 0.45, "1 inputs   2 tail   3 integration nodes x / y   4 regeneration nodes outp / outn   "
            "5 outputs qp / qn   6 clock", fontsize=7.5, color="#333")
    ax.set_xlim(-0.6, 13.4)
    ax.set_ylim(0.2, 9.2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("StrongARM comparator + output inverters - critical nodes numbered", fontsize=10)
    return save(fig, "schematic.png")


# ============================================================================== pre vs post layout
CASES = [("schematic", "pre-layout: schematic, no parasitics", "#444444", "-"),
         ("placement", "post-placement estimate (this placement, unrouted)", "#1f77b4", "-"),
         ("v3", "post-layout v3 (earlier routed layout, same sizing)", "#d62728", "-")]


def run_sims(pl):
    """The same testbenches on three netlists of the same circuit."""
    P = PDK.sky130()
    if not P.available():
        raise SystemExit("set SKY130_LIB")
    px3 = LC.pex(LC.CmpLayoutSymFast(PL.FINAL))
    cells = {"schematic": C.subckt(P, PL.FINAL), "placement": PL.placement_subckt(pl, P),
             "v3": LC.pex_subckt(px3, P)}
    res = {}
    for k, cell in cells.items():
        tr = C.tran_1g(P, cell, keep_waves=True)
        vos = C.systematic_offset(P, cell)
        _, _, tau, t0 = C.delay_vs_dv(P, cell, v_os=vos)
        res[k] = {"tr": tr, "vos": vos, "tau": tau, "t0": t0, "cell": cell}
    # attribution experiment: give y the same wire capacitance as x in the estimate
    import re
    c = cells["placement"]
    cx = re.search(r"cw\d+ x vss (\S+)", c).group(1)
    res["xy_balanced_vos"] = C.systematic_offset(P, re.sub(r"(cw\d+ y vss )\S+", lambda m: m.group(1) + cx, c))
    res["px3"] = px3
    return res


def fig_waves(res, k0=2, ncyc=2):
    """Cycles k0 .. k0+ncyc-1 of the 1 GHz pattern (+1 mV, -1 mV)."""
    T = 1e-9
    pnl = [("clk", ["clk"], "clock"), ("tail", ["tail"], "2 tail"), ("x/y", ["x", "y"], "3 integration x, y"),
           ("out", ["outp", "outn"], "4 regeneration outp, outn"), ("q", ["qp", "qn"], "5 outputs qp, qn"),
           ("kick", ["kick"], "1 kickback at inp [mV]")]
    fig, axs = plt.subplots(len(pnl), 1, figsize=(8.6, 10.5), sharex=True)
    for ax, (_, nodes, title) in zip(axs, pnl):
        for key, lab, col, _ in CASES:
            tr = res[key]["tr"]
            t = tr.t
            m = (t >= k0 * T) & (t <= (k0 + ncyc) * T)
            for j, n in enumerate(nodes):
                y = (tr.waves["inp"] - tr.waves["ipd"]) * 1e3 if n == "kick" else tr.waves[n]
                ax.plot(t[m] * 1e9, y[m], color=col, ls="-" if j == 0 else "--", lw=1.1,
                        label=lab if (n == nodes[0] and ax is axs[0]) else None)
        ax.set_ylabel(title, fontsize=7.5)
        ax.grid(alpha=0.3)
        ax.tick_params(labelsize=7)
        for k in range(k0, k0 + ncyc + 1):
            ax.axvline(k + 0.5, color="#999", lw=0.5, ls=":")
    pat = res["schematic"]["tr"].pattern_mv
    for k in range(k0, k0 + ncyc):
        axs[0].text(k + 0.75, 1.9, f"eval, dV = {pat[k]:+g} mV", ha="center", fontsize=7)
    axs[0].set_ylim(-0.1, 2.15)
    axs[-1].set_xlabel("time [ns]   (solid = x / outp / qp,  dashed = y / outn / qn)")
    axs[-1].set_xlim(k0, k0 + ncyc)
    axs[0].legend(fontsize=7, loc="lower left", bbox_to_anchor=(0, 1.02), ncol=3, frameon=False)
    fig.tight_layout()
    return save(fig, "waves_pre_post.png")


def fig_delay(res):
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    pat = res["schematic"]["tr"].pattern_mv
    xs = list(range(len(pat)))
    wd = 0.27
    for i, (key, lab, col, _) in enumerate(CASES):
        ax.bar([x + (i - 1) * wd for x in xs], res[key]["tr"].delay * 1e12, wd, color=col, label=lab)
        bad = ~res[key]["tr"].correct
        for x in [x for x, b in zip(xs, bad) if b]:
            ax.text(x + (i - 1) * wd, 20, "x", ha="center", color="white", fontsize=8, fontweight="bold")
    ax.set_xticks(xs, [f"{v:+g}" for v in pat], fontsize=7)
    ax.set_xlabel("differential input of the cycle [mV]   (white x = wrong decision)")
    ax.set_ylabel("clk -> Q delay [ps]")
    ax.legend(fontsize=7, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return save(fig, "delay_pre_post.png")


def node_table(res, est):
    """Per critical node: diffusion area and wire C of the estimate vs the routed v3 extraction."""
    px = res["px3"]
    j3, cw3 = {}, {}
    for dv in px.devices:
        j3[dv["s"]] = j3.get(dv["s"], 0) + dv["AS"]
        j3[dv["d"]] = j3.get(dv["d"], 0) + dv["AD"]
    for n, c in px.c_ground.items():
        cw3[n] = cw3.get(n, 0) + c
    for (a, b), c in px.c_couple.items():
        cw3[a] = cw3.get(a, 0) + c
        cw3[b] = cw3.get(b, 0) + c
    rows = []
    for n in ("tail", "x", "y", "outp", "outn", "qp", "qn", "inp", "inn", "clk"):
        e = est.get(n, {"area": 0, "wire_um": 0, "c_wire": 0})
        rows.append([n, f"{e['area']:.2f}", f"{j3.get(n, 0):.2f}", f"{e['wire_um']:.1f}",
                     f"{e['c_wire'] * 1e15:.2f}", f"{cw3.get(n, 0) * 1e15:.2f}"])
    return rows


# ============================================================================== PDF
def code_of(fn, max_lines=60):
    src = textwrap.dedent(inspect.getsource(fn)).rstrip().splitlines()
    if len(src) > max_lines:
        src = src[:max_lines] + ["    ...  (truncated; full code in src/ti_adc/circuits/placement.py)"]
    return "\n".join(src)


def build_pdf(path, ctx):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted,
                                    SimpleDocTemplate, Spacer, Table, TableStyle)

    ss = getSampleStyleSheet()
    H1, H2, B = ss["Heading1"], ss["Heading2"], ss["BodyText"]
    B.fontSize, B.leading = 9.5, 13
    CODE = ParagraphStyle("code", fontName="Courier", fontSize=6.6, leading=8.0, backColor="#f4f4f4",
                          borderPadding=4, leftIndent=2)
    W = 178 * mm
    story = []

    def p(t):
        story.append(Paragraph(t, B))
        story.append(Spacer(1, 4))

    def code(fn, n=60):
        story.append(Preformatted(code_of(fn, n), CODE))
        story.append(Spacer(1, 6))

    def img(path_, w=W):
        from PIL import Image as PImg
        iw, ih = PImg.open(path_).size
        story.append(Image(path_, width=w, height=w * ih / iw))
        story.append(Spacer(1, 6))

    def table(rows, widths=None):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 7.5),
                               ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde6f0")),
                               ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(t)
        story.append(Spacer(1, 8))

    # ---------------------------------------------------------------- title
    story.append(Paragraph("Comparator placement, step by step (PCell-based)", ss["Title"]))
    p("<b>Block:</b> StrongARM latch comparator + output inverters, final sizing (tail and input pair 8 um, "
      "latch 4 um, reset 4 um, L = 0.15 um), SkyWater 130 nm layers. <b>Scope:</b> placement only - routing is "
      "the next step and is not covered here.")
    p("<b>About the PCell.</b> A real PDK PCell could not be used in this environment, so Step 1 uses a small "
      "stand-in PCell written in Python. It behaves like a PDK PCell where it matters for placement: you give it "
      "parameters (type, finger width, length, number of fingers) and it returns a cell with an <i>outline</i> and "
      "named <i>pin shapes</i> (S, D, G). From Step 2 on, the placer only uses that outline and those pins - so "
      "with a foundry PCell, only Step 1 changes.")
    p("<b>The steps:</b> 1 PCell instance &rarr; 2 read its abstract (outline + pins) &rarr; 3 split devices into "
      "unit PCells (fingers) &rarr; 4 placement plan per row (patterns, symmetry) &rarr; 5 build each row "
      "(abutment or rule gap) &rarr; 6 stack the rows (rule-derived gaps) &rarr; 7 wells and implants &rarr; "
      "8 checks (DRC, symmetry, centroids, shared diffusion, flylines) &rarr; 9 pre- vs post-layout simulation "
      "(schematic, this placement with estimated parasitics, the earlier routed layout v3). The schematic and its "
      "critical nodes come first, on the next page, because they decide what the placement has to protect.")
    table([["Schematic device", "Function", "Type", "W [um]", "Nets D / G / S"]] +
          [[d.name, ctx["func"].get(d.name, ""), d.kind + "MOS", f"{d.w:g}", f"{d.d} / {d.g} / {d.s}"]
           for d in C.devices(PL.FINAL)], [25 * mm, 55 * mm, 18 * mm, 16 * mm, 50 * mm])
    story.append(PageBreak())

    # ---------------------------------------------------------------- schematic
    story.append(Paragraph("Step 0 - Schematic and critical nodes", H1))
    p("The circuit is a StrongARM latch with two output inverters (the inverters are the realistic load of the "
      "latch). One clock phase resets (clk low: m7-m10 pull outp, outn, x, y to vdd), the other evaluates "
      "(clk high: m0 turns on, the input pair discharges x and y at different rates, then the cross-coupled "
      "pair m3-m6 regenerates the small difference to full logic levels). The numbered nodes are the ones the "
      "layout has to protect; the table says why, and which placement decision in this document addresses each.")
    img(ctx["fsch"], 140 * mm)
    table([[Paragraph("<b>#</b>", B), Paragraph("<b>Node</b>", B), Paragraph("<b>Why it is critical</b>", B),
            Paragraph("<b>What the layout must do (step)</b>", B)]] +
          [[Paragraph(str(n), B), Paragraph(a, B), Paragraph(b_, B), Paragraph(c, B)] for n, a, b_, c in (
              (1, "inp / inn", "Gates of m1/m2. Their V<sub>T</sub> and current-factor mismatch is the "
               "input-referred offset (sigma 6.6 mV). Kickback from x/y couples back here through C<sub>gd</sub>.",
               "Common-centroid input pair with dummies (Step 4); identical gate wiring on both sides (routing)."),
              (2, "tail", "Common source of the input pair. Its capacitance slows the start of integration and "
               "adds common-mode charge; it is not differential, so its C need not be matched.",
               "Keep the diffusion small (Step 8d shows +20 % from dummies tied to tail)."),
              (3, "x / y", "Integration nodes: the input difference becomes a voltage difference here. "
               "C<sub>x</sub> sets the integration time, the gain before regeneration and the noise. "
               "<b>Any C<sub>x</sub> - C<sub>y</sub> imbalance is an offset</b>. Must reach vdd during reset.",
               "Mirror-symmetric devices and diffusion (Steps 4-5); <b>equal wire C</b> (Step 9 shows why)."),
              (4, "outp / outn", "Regeneration nodes. tau = C<sub>out</sub> / g<sub>m</sub> sets the delay for "
               "small inputs and the metastability rate. Most speed-critical, and their C must be matched.",
               "Shared diffusion to minimise C (Step 5: -35 %); short, mirrored wires (routing)."),
              (5, "qp / qn", "Drive the SAR logic. Edge rate and load set the logic timing; not matching-critical.",
               "Inverters close to the latch (PMOS row, Step 4)."),
              (6, "clk", "Drives m0 and the four reset switches: largest wire on the cell. Its edge rate sets the "
               "start of evaluation; its coupling to x/y and outp/outn must be equal on both sides.",
               "Symmetric clock spine on the axis (routing)."))],
          [8 * mm, 22 * mm, 75 * mm, 73 * mm])
    story.append(PageBreak())

    # ---------------------------------------------------------------- step 1
    story.append(Paragraph("Step 1 - Instantiate a PCell", H1))
    p("The PCell is called with parameters only. It draws the diffusion, the poly gates (with a contact head "
      "above the diffusion), one contact column per source/drain, the li1 metal on each column, and finally an "
      "outline on a boundary layer. It does <b>not</b> know the nets: its pins are just called S, D and G. "
      "Columns alternate S D S ... so a 2-finger device has sources on both ends - which is what later allows "
      "two devices to share a source column (abutment).")
    p("Identical parameters return the same cell (a cache), exactly like PDK PCells: all units with the same "
      "size are the same master.")
    code(PL.pcell_mos, 48)
    img(ctx["f1"], 140 * mm)

    # ---------------------------------------------------------------- step 2
    story.append(Paragraph("Step 2 - Read the abstract: outline and pins", H1))
    p("This answers \"how do you know the pins of a PCell before placement\": after creating an instance, the "
      "placer reads (a) the outline from the boundary layer and (b) every shape on the <i>pin</i> layer together "
      "with the text label sitting on it. That is the only information Steps 3-8 use. With a Virtuoso PCell the "
      "same data comes from the instance's prBoundary and its terminals/pins; with a KLayout PCell from its "
      "boundary and pin-purpose shapes.")
    p("The instance transformation (position and flip) is applied to the abstract, so a flipped instance "
      "reports its pins at the flipped positions.")
    code(PL.read_abstract)
    ab = ctx["abstract"]
    rows = [["Pin", "Rectangle (x1, y1) - (x2, y2) [um]"]]
    for k in ("S", "D", "G"):
        for b in ab.pins[k]:
            rows.append([k, f"({b.left:.3f}, {b.bottom:.3f}) - ({b.right:.3f}, {b.top:.3f})"])
    rows.append(["outline", f"({ab.boundary.left:.3f}, {ab.boundary.bottom:.3f}) - "
                            f"({ab.boundary.right:.3f}, {ab.boundary.top:.3f})"])
    table(rows, [25 * mm, 90 * mm])
    story.append(PageBreak())

    # ---------------------------------------------------------------- step 3
    story.append(Paragraph("Step 3 - Split devices into unit PCells (finger planning)", H1))
    p("A device is not placed as one block. It is split into identical <i>units</i> so that units of matched "
      "devices can be interleaved (common centroid) and so that all units in one row have the same finger width "
      "(a condition for sharing diffusion). The choice here: 2 units x 2 fingers for every 8 um / 4 um device, "
      "finger width 2 um (tail, input) or 1 um (latch, reset, PMOS). An even finger count puts the source on both "
      "ends of each unit.")
    code(PL.split_into_units)
    urows = [["Device", "Units", "Fingers per unit", "Finger width [um]", "Unit names"]]
    for d, us in ctx["units"].items():
        urows.append([d, str(len(us)), str(us[0].nf), f"{us[0].wf:g}", ", ".join(u.name for u in us)])
    table(urows, [20 * mm, 14 * mm, 28 * mm, 28 * mm, 70 * mm])
    p("<b>Alternatives you would sweep here:</b> 1 x 4 fingers (fewer units, no interleaving), 4 x 1 finger "
      "(finest interleaving, but every unit then has a drain on one end - less sharing), different finger widths "
      "(row height vs number of fingers).")
    story.append(PageBreak())

    # ---------------------------------------------------------------- step 4
    story.append(Paragraph("Step 4 - Placement plan: rows, order and symmetry", H1))
    p("Rows from bottom to top follow the signal path of the StrongARM: substrate tap, tail, input pair, NMOS "
      "latch, (well edge), PMOS latch + reset, n-well tap. For every row only the <b>left half</b> is written; "
      "the right half is generated by <font face='Courier'>mirror_half()</font>, which guarantees symmetry. Two "
      "kinds of symmetry are used:")
    p("&bull; <b>Common centroid (plain mirror)</b> for the input pair and tail: the same device appears on both "
      "sides, so each device is symmetric about the axis on its own. Input row: dummy, m1, m2 | m2, m1, dummy = "
      "<b>D A B B A D</b>. Both devices then have the same centroid, which cancels linear process gradients - "
      "the most important matching in the comparator (input-referred offset).")
    p("&bull; <b>Differential mirror</b> for the latch, reset and inverter devices: the left half holds one side "
      "of the circuit (m3, m5, m7, m9, inverter 1), the right half its partner (m4, m6, m8, m10, inverter 2). "
      "This matches the parasitics of the two sides; the pair is not common-centroid.")
    p("Dummies (gate off, S = D = tail) sit at both ends of the input row so that the outermost input fingers "
      "see the same surroundings as the inner ones. In the PMOS row the inverter is flipped so that its vdd "
      "source faces the reset device's vdd source.")
    code(PL.mirror_half)
    code(PL.plan_rows, 40)
    img(ctx["f4"])
    story.append(PageBreak())

    # ---------------------------------------------------------------- step 5
    story.append(Paragraph("Step 5 - Build each row: abut or keep a rule gap", H1))
    p("Units are placed left to right. For each new unit the placer asks one question - <i>can it share the "
      "diffusion column with the previous unit?</i> That is allowed when both are the same type, have the same "
      "finger width, and the two touching columns are the <b>same net</b> "
      "(<font face='Courier'>can_abut</font>). Then the new unit is moved left by one column (0.29 um) so the "
      "columns overlap: one diffusion, one set of contacts, less area and less junction capacitance.")
    p("If they cannot share, the gap is <b>computed</b>, not a fixed constant: "
      "<font face='Courier'>min_gap_x</font> checks every spacing rule between the layers of the two cells "
      "(diff-diff, poly-poly, li1-li1, contact-contact, poly-diff, ...) and returns the largest requirement and "
      "the rule that set it. Here it is 0.27 um (diff-diff). This answers the earlier question about one uniform "
      "gap: the gap now depends on the pair.")
    code(PL.can_abut, 10)
    code(PL.min_gap_x, 20)
    code(PL.build_row, 30)
    img(ctx["f5"][0])
    img(ctx["f5"][1])
    p(f"Input row width: {ctx['w_noabut']:.2f} um without abutment, {ctx['w_abut']:.2f} um with abutment "
      f"({100 * (1 - ctx['w_abut'] / ctx['w_noabut']):.0f} % narrower). In the latch row, m3 (sources on x) "
      "and m4 (sources on y) cannot share, so a 0.27 um rule gap separates them; the two m3 units share x, the "
      "two m4 units share y:")
    img(ctx["f5"][2])
    rrows = [["Row", "Unit", "How it was placed"]]
    for rn in ("input", "latch_n", "pmos"):
        for pp in ctx["pl"].rows[rn]:
            rrows.append([rn, pp.unit.name + (" (flipped)" if pp.unit.mirror else ""), pp.how])
    table(rrows, [20 * mm, 30 * mm, 110 * mm])
    story.append(PageBreak())

    # ---------------------------------------------------------------- step 6
    story.append(Paragraph("Step 6 - Stack the rows", H1))
    p("Each row is centred on the symmetry axis x = 0. Rows are then stacked bottom to top. The vertical "
      "distance between two rows is computed the same way as the horizontal gaps: every spacing rule between "
      "the layers of the lower row and the upper row is evaluated and the largest requirement wins "
      "(<font face='Courier'>min_gap_y</font>). Between the NMOS latch row and the PMOS row an extra well rule is "
      "added: n-diffusion to n-well 0.34 um plus n-well around p-diffusion 0.18 um = 0.52 um.")
    code(PL.min_gap_y, 20)
    code(PL.place, 40)
    grows = [["Rows", "Row pitch [um]", "Binding rule"]]
    for k, (dy, rule) in ctx["pl"].gaps.items():
        grows.append([k, f"{dy:.3f}", rule])
    table(grows, [45 * mm, 30 * mm, 60 * mm])
    p("Most row pitches are set by poly-to-poly spacing: the gate-contact heads on top of one row face the poly "
      "end-caps of the next row. That is a placement fact routing will have to live with (gate contacts of every "
      "row point up).")
    img(ctx["f6"])
    story.append(PageBreak())

    # ---------------------------------------------------------------- step 7
    story.append(Paragraph("Step 7 - Wells and implants", H1))
    p("The stand-in PCell does not draw wells or implants; the placer draws them around row groups (common "
      "practice for wells; PDK PCells often include their own implants). n+ implant covers the three NMOS rows "
      "and the n-well tap, p+ implant covers the substrate tap and the PMOS row. Boundaries between n+ and p+ sit "
      "half-way between the rows, which keeps the 0.125 um implant enclosure of every diffusion. The n-well "
      "encloses the PMOS row and its tap by 0.18 um.")
    code(PL.draw_wells_implants, 30)
    img(ctx["f7"])
    story.append(PageBreak())

    # ---------------------------------------------------------------- step 8
    story.append(Paragraph("Step 8 - Check the placement before routing", H1))
    p("<b>8a. DRC</b> on the placed (unrouted) cell with the same 28-rule subset as before: "
      f"<b>{ctx['drc_total']} violations</b>.")
    p(f"<b>8b. Symmetry:</b> for every unit the placer checks that the expected unit (the partner in "
      f"differential rows, the same device in common-centroid rows) sits at the mirrored position and is flipped: "
      f"<b>{ctx['sym_ok']}/{ctx['sym_n']} units OK</b>.")
    code(PL.symmetry_report, 25)
    p("<b>8c. Centroids</b> (mean gate position of each device):")
    cents = ctx["cents"]
    crow = [["Device pair", "Centroid A (x, y) [um]", "Centroid B (x, y) [um]", "Meaning"]]
    for a, b, m in (("m1", "m2", "common centroid: identical"), ("m3", "m4", "mirror pair: symmetric about x=0"),
                    ("m5", "m6", "mirror pair"), ("m7", "m8", "mirror pair"), ("m9", "m10", "mirror pair")):
        crow.append([f"{a} / {b}", f"({cents[a].x:.3f}, {cents[a].y:.3f})", f"({cents[b].x:.3f}, {cents[b].y:.3f})", m])
    table(crow, [25 * mm, 40 * mm, 40 * mm, 60 * mm])
    img(ctx["f8a"])
    p("<b>8d. Shared diffusion:</b> source/drain diffusion area on each net, this placement versus the earlier "
      "layout v3 (no sharing). Less diffusion on a switching node = less junction capacitance.")
    jrows = [["Net", "This placement [um^2]", "Layout v3 [um^2]", "Change"]]
    for n in ("tail", "x", "y", "outp", "outn", "qp", "qn"):
        a, b = ctx["junc"].get(n, 0.0), ctx["junc_v3"].get(n, 0.0)
        jrows.append([n, f"{a:.2f}", f"{b:.2f}", f"{100 * (a / b - 1):+.0f} %" if b else "-"])
    table(jrows, [20 * mm, 40 * mm, 40 * mm, 25 * mm])
    p("Sharing cuts the diffusion on the fast latch nodes (outp/outn -35 %, x/y -16 %). The <b>tail</b> node "
      "grows instead, because both input-row dummies are tied to tail (S = D = tail). A common alternative is to "
      "tie each dummy's outer column to vss: it keeps the shared column with the input pair and removes one tail "
      "diffusion per dummy. This is exactly the kind of choice Step 8 makes visible before routing.")
    p("<b>8e. Flylines and wire-length estimate.</b> Before routing, each net is drawn as the minimum spanning "
      "tree of its pins, and its half-perimeter wire length (HPWL) is a first estimate of routing length and "
      "capacitance. This is how a placement is judged for routability: long flylines on fast nets (outp/outn, "
      "x/y) or many crossings are warnings.")
    img(ctx["f8b"])
    hrows = [["Net", "Pins", "HPWL [um]"]] + [[n, str(len(ctx["pins"][n])), f"{PL.hpwl(ctx['pins'][n]):.1f}"]
                                              for n in ("outp", "outn", "x", "y", "tail", "clk", "inp", "inn",
                                                        "qp", "qn")]
    table(hrows, [25 * mm, 20 * mm, 25 * mm])

    # ---------------------------------------------------------------- step 9
    story.append(PageBreak())
    story.append(Paragraph("Step 9 - Pre- vs post-layout simulation", H1))
    p("The same 1 GHz testbench (12 cycles, input stepping through +-10, +-1, +-0.1, +-100, +-3, +-0.3 mV, 200 ohm "
      "source resistance, 5 fF load on qp/qn, SKY130 tt, 27 C, 1.8 V) is run on three netlists of the same "
      "circuit and sizing:")
    p("&bull; <b>Pre-layout</b>: the schematic. In SKY130 the default source/drain area is 0, so this netlist has "
      "<i>no</i> junction or wire capacitance - the best case.<br/>"
      "&bull; <b>Post-placement estimate</b>: this placement is not routed yet, so there is no real extraction. "
      "What placement already fixes is put in exactly: the diffusion area and perimeter of every net (shared "
      "columns counted once, gate edges excluded) as AS/AD/PS/PD. Wires are estimated from the flylines of "
      "Step 8e: minimum-spanning-tree length x the capacitance of a minimum-width met1 wire "
      f"({ctx['c_per_um'] * 1e18:.0f} aF/um, to substrate only).<br/>"
      "&bull; <b>Post-layout v3</b>: the earlier, fully routed layout (DRC clean, LVS match) with its extraction: "
      "exact AS/AD/PS/PD plus wire capacitance to substrate and coupling between wires. Same sizing, different "
      "(non-shared, single-row-per-type) placement.")
    code(PL.estimated_parasitics, 30)
    code(PL.placement_subckt, 25)
    story.append(PageBreak())
    p("<b>9a. Waveforms</b> of cycles 3 and 4 (+1 mV, then -1 mV). Panel labels use the node numbers of Step 0. "
      "During reset (clk low) x, y, outp, outn are pulled to vdd. At the clock edge, tail falls, x/y discharge "
      "(integration), and once x/y are about one V<sub>T</sub> below vdd the latch NMOS turn on and outp/outn "
      "split (regeneration). Parasitic capacitance stretches both phases: the post-layout curves move right.")
    img(ctx["fwav"], 160 * mm)
    story.append(PageBreak())
    p("<b>9b. Delay per cycle.</b> Small inputs take longer (regeneration time grows as tau ln(V<sub>DD</sub>/dV)); "
      "a white x marks a wrong decision.")
    img(ctx["fdel"], 150 * mm)
    sims = ctx["sims"]
    mrows = [["Metric", "Pre-layout (schematic)", "Post-placement estimate", "Post-layout v3"]]

    def m(label, f):
        mrows.append([label] + [f(sims[k]) for k, *_ in CASES])
    m("Power at 1 GHz [uW]", lambda r: f"{r['tr'].power * 1e6:.0f}")
    m("Delay at 10 / 1 / 0.1 mV [ps]", lambda r: " / ".join(f"{r['tr'].delay[i] * 1e12:.0f}" for i in (0, 2, 4)))
    m("Regeneration tau [ps]", lambda r: f"{r['tau'] * 1e12:.1f}")
    m("Systematic offset [mV]", lambda r: f"{r['vos'] * 1e3:+.2f}")
    m("Correct decisions (of 12)", lambda r: f"{int(r['tr'].correct.sum())}")
    m("Kickback at the input [mV]", lambda r: f"{r['tr'].kickback_mv:.0f}")
    table(mrows, [52 * mm, 38 * mm, 42 * mm, 38 * mm])
    p("<b>9c. Where the capacitance sits</b> - per critical node, diffusion area and wire capacitance. The "
      "estimate's wire column is the flyline length x met1 capacitance; v3's is the extracted wire capacitance "
      "(to substrate plus all coupling on that net).")
    table([[Paragraph(f"<b>{h}</b>", B) for h in ("Node", "Diffusion, this placement [um<super>2</super>]",
                                                   "Diffusion, v3 [um<super>2</super>]", "Flyline length [um]",
                                                   "Wire C estimate [fF]", "Wire C v3 extracted [fF]")]]
          + ctx["nodes"],
          [16 * mm, 33 * mm, 26 * mm, 27 * mm, 30 * mm, 36 * mm])
    vs = sims
    p("<b>9d. What the comparison says.</b>")
    p(f"&bull; <b>Speed:</b> delay at 1 mV is {vs['schematic']['tr'].delay[2] * 1e12:.0f} / "
      f"{vs['placement']['tr'].delay[2] * 1e12:.0f} / {vs['v3']['tr'].delay[2] * 1e12:.0f} ps and tau "
      f"{vs['schematic']['tau'] * 1e12:.1f} / {vs['placement']['tau'] * 1e12:.1f} / {vs['v3']['tau'] * 1e12:.1f} ps "
      "(schematic / estimate / v3). Be careful with the middle column: the diffusion part of the estimate is "
      "exact, but its <b>wire part is optimistic by 3-5x</b> (table 9c: e.g. outp 1.8 fF estimated vs 8.6 fF "
      "extracted in v3). A flyline has no coupling to neighbouring wires, no gate-poly and li1 strips, no vias "
      "and no detours - and coupling is most of v3's wire capacitance. So the estimate is a lower bound: shared "
      "diffusion buys a real but modest gain over v3, and the final speed will be decided by how short and "
      "uncoupled routing keeps outp/outn and x/y.")
    p(f"&bull; <b>Offset - the important finding.</b> The estimate shows a systematic offset of "
      f"<b>{vs['placement']['vos'] * 1e3:+.2f} mV</b>. The devices and diffusions are perfectly symmetric; the "
      f"cause is the wires on x and y: {ctx['est']['x']['c_wire'] * 1e15:.2f} fF vs "
      f"{ctx['est']['y']['c_wire'] * 1e15:.2f} fF. The common-centroid input row (D A B B A D) puts m1 (x) on "
      "the outer positions and m2 (y) on the inner ones, so the x net spans a wider area than y. Giving y the "
      f"same wire capacitance as x brings the offset to <b>{vs['xy_balanced_vos'] * 1e3:+.3f} mV</b> - so a "
      "0.2 fF imbalance on the integration nodes is worth about 2 mV. This is the trade-off asked about earlier, "
      "made concrete: common centroid fixes <i>device</i> matching but makes <i>wire</i> matching harder; the "
      "router must equalise x and y (matched lengths, or a dummy stub on y), or the placement must change "
      "(e.g. A B A B, or a two-row common centroid that keeps x and y spans equal).")
    pat = vs["schematic"]["tr"].pattern_mv
    wrong = {k: ", ".join(f"{v:+g}" for v in pat[~vs[k]["tr"].correct]) or "none" for k, *_ in CASES}
    p(f"&bull; <b>Correctness:</b> wrong decisions [mV] - schematic: {wrong['schematic']}; estimate: "
      f"{wrong['placement']}; v3: {wrong['v3']}. These are the small inputs that the systematic offset "
      "overrides (the estimate's +2.1 mV flips everything positive below 2.1 mV, i.e. +0.1, +0.3, +1 mV; "
      "v3's -0.12 mV flips -0.1 mV). They are offset errors, not timing errors: every cycle decides inside the "
      "evaluation phase and resets fully.")

    # ---------------------------------------------------------------- summary
    story.append(Paragraph("What this placement does and does not do", H1))
    p("<b>Done:</b> PCell abstraction (only outline + pins used); finger planning; common-centroid input pair "
      "and tail; mirrored latch/reset/inverter halves; dummies at the input-pair ends; diffusion sharing "
      "wherever the nets allow; every gap computed from the rules of the two neighbours; wells and implants; "
      "checks for DRC, symmetry, centroids, shared diffusion and estimated wire length.")
    p("<b>Done (simulation):</b> pre-layout, post-placement estimate and routed v3 compared with the same "
      "testbench; the estimate predicted a 2 mV routing-induced offset on x/y before any wire was drawn.")
    p("<b>Not yet:</b> routing (next step), after which the true post-layout simulation of <i>this</i> placement "
      "replaces the estimate; dummies on the other rows; 2-D common centroid (ABBA in two rows) "
      "and guard rings; an automatic sweep over the alternatives of Steps 3-4 (units/fingers, patterns, row "
      "order) ranked by the checks of Step 8; foundry DRC deck and real PDK PCells.")
    p(f"Cell size after placement: {ctx['size'][0]:.2f} x {ctx['size'][1]:.2f} um "
      f"({ctx['size'][0] * ctx['size'][1]:.0f} um<super>2</super>); layout v3 was 33.2 x 11.2 um (370 um<super>2</super>), "
      f"but that included routing - the comparison is only fair after routing.")

    SimpleDocTemplate(path, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm,
                      bottomMargin=14 * mm, title="Comparator placement step by step").build(story)


def main():
    os.makedirs(OUT, exist_ok=True)
    ctx = {"func": {"m0": "tail (clocked)", "m1": "input pair, + side", "m2": "input pair, - side",
                    "m3": "NMOS latch", "m4": "NMOS latch", "m5": "PMOS latch", "m6": "PMOS latch",
                    "m7": "reset outn", "m8": "reset outp", "m9": "reset x", "m10": "reset y",
                    "mi1n": "output inverter 1", "mi1p": "output inverter 1", "mi2n": "output inverter 2",
                    "mi2p": "output inverter 2"}}
    ctx["f1"], ctx["abstract"] = fig_step1()
    plan = PL.plan_rows()
    devs = {d.name: d for d in C.devices(PL.FINAL)}
    ctx["units"] = {}
    for rn, units in plan["rows"].items():
        for u in units:
            if u.dev != "dum":
                ctx["units"].setdefault(u.dev, []).append(u)
    ctx["f4"] = fig_step4(plan)
    ctx["f5"] = fig_step5()
    for abut in (False, True):
        ly = db.Layout()
        ly.dbu = PL.DBU
        for l_ in (PL.PIN, PL.PIN_LBL, PL.BOUNDARY):
            ly.layer(*l_)
        row = PL.build_row(ly, plan["rows"]["input"], 0.0, abut)
        a, b = PL.row_span(row)
        ctx["w_abut" if abut else "w_noabut"] = b - a
    pl_rows = PL.place(upto="ntap")
    # rows only (no wells yet) for the step-6 picture
    pl6 = PL.place()
    for layer in ("nwell", "nsdm", "psdm"):
        pl6.top.shapes(pl6.li[layer]).clear()
    ctx["f6"] = fig_step6(pl6)
    ctx["pl"] = pl_rows
    ctx["f7"] = fig_step7(pl_rows)
    ctx["f8a"], ctx["f8b"], ctx["cents"], ctx["pins"] = fig_step8(pl_rows)
    flat = PL.flat_view(pl_rows)
    d = LC.drc(flat)
    ctx["drc_total"] = sum(d.values())
    sym = PL.symmetry_report(pl_rows)
    ctx["sym_ok"], ctx["sym_n"] = sum(r["ok"] for r in sym), len(sym)
    ctx["junc"] = PL.junction_area_by_net(pl_rows)
    v3 = LC.pex(LC.CmpLayoutSymFast(PL.FINAL))
    jv3: dict = {}
    for dv in v3.devices:
        jv3[dv["s"]] = jv3.get(dv["s"], 0) + dv["AS"]
        jv3[dv["d"]] = jv3.get(dv["d"], 0) + dv["AD"]
    ctx["junc_v3"] = jv3
    bb = pl_rows.top.dbbox()
    ctx["size"] = (bb.width(), bb.height())
    pl_rows.layout.write(os.path.join(OUT, "cmp_placed.gds"))
    ctx["fsch"] = fig_schematic()
    ctx["est"] = PL.estimated_parasitics(pl_rows)
    ctx["c_per_um"] = PL.WIRE_C_PER_UM
    ctx["sims"] = run_sims(pl_rows)
    ctx["fwav"] = fig_waves(ctx["sims"])
    ctx["fdel"] = fig_delay(ctx["sims"])
    ctx["nodes"] = node_table(ctx["sims"], ctx["est"])
    for k, *_ in CASES:
        r = ctx["sims"][k]
        print(k, f"P={r['tr'].power * 1e6:.0f}uW tau={r['tau'] * 1e12:.1f}ps vos={r['vos'] * 1e3:+.2f}mV",
              "delay", (r["tr"].delay * 1e12).round(0), "ok", int(r["tr"].correct.sum()))
    print("xy balanced vos", ctx["sims"]["xy_balanced_vos"] * 1e3)
    pdf = os.path.join(OUT, "comparator_placement_step_by_step.pdf")
    build_pdf(pdf, ctx)
    print("DRC", ctx["drc_total"], "symmetry", ctx["sym_ok"], "/", ctx["sym_n"], "size", ctx["size"])
    print("junction", {k: round(v, 2) for k, v in ctx["junc"].items()})
    print("junction v3", {k: round(v, 2) for k, v in jv3.items()})
    print("wrote", pdf)


if __name__ == "__main__":
    main()
