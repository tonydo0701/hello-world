"""StrongARM comparator @ 1 GHz: schematic sim -> layout (2 iterations) -> DRC/LVS/PEX -> post-layout sim.

    SKY130_LIB=/path/to/sky130.lib.spice python scripts/comparator_1ghz_flow.py [--quick]

Outputs (results/comparator_1ghz/): REPORT.md, summary.json, cmp_v1.gds, cmp_v2.gds,
layout_v1.png, layout_v2.png, waves.png, delay_vs_dv.png, offset_hist.png, pvt.png,
and every simulated netlist under netlists/.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import sys
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ti_adc.circuits import comparator1g as C  # noqa: E402
from ti_adc.circuits import layout_cmp as LC  # noqa: E402
from ti_adc.circuits import pdk as PDK  # noqa: E402
from ti_adc.circuits import spice  # noqa: E402

COL = {"nwell": ("#f2e6b3", 0.5), "diff": ("#55aa55", 0.6), "tap": ("#338833", 0.7), "poly": ("#cc3333", 0.7),
       "li1": ("#6666dd", 0.45), "met1": ("#3399cc", 0.35), "met2": ("#cc66cc", 0.5),
       "licon": ("#222222", 0.9), "mcon": ("#555555", 0.9), "via": ("#aa00aa", 0.9),
       "nsdm": ("none", 0), "psdm": ("none", 0), "npc": ("none", 0), "sub": ("none", 0)}


def stamp(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def render(lay, path, title):
    ly, top = lay.layout, lay.top
    bb = top.dbbox()
    fig, ax = plt.subplots(figsize=(max(8, bb.width() * 0.55), max(4, bb.height() * 0.55)))
    for name in ("nwell", "diff", "tap", "poly", "li1", "met1", "met2", "licon", "mcon", "via"):
        c, a = COL[name]
        for sh in top.begin_shapes_rec(lay.li[name]).each() if False else top.shapes(lay.li[name]).each():
            b = sh.dbbox()
            ax.add_patch(mpatches.Rectangle((b.left, b.bottom), b.width(), b.height(), fc=c, ec=c, alpha=a,
                                            lw=0.3))
    for sh in top.shapes(lay.li["met1_lbl"]).each():
        t = sh.text
        ax.text(t.x * LC.DBU - 0.05, t.y * LC.DBU, t.string, fontsize=6, ha="right", va="center", color="navy")
    ax.set_xlim(bb.left - 1.2, bb.right + 0.5)
    ax.set_ylim(bb.bottom - 0.5, bb.top + 0.5)
    ax.set_aspect("equal")
    ax.set_xlabel("x [um]")
    ax.set_ylabel("y [um]")
    ax.set_title(title, fontsize=9)
    handles = [mpatches.Patch(color=COL[k][0], alpha=COL[k][1], label=k) for k in
               ("nwell", "diff", "tap", "poly", "li1", "met1", "met2", "licon")]
    ax.legend(handles=handles, fontsize=6, ncol=8, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def characterise(P, cell, tag, n_mc, quick, pvt=True):
    stamp(f"{tag}: 1 GHz transient")
    tr = C.tran_1g(P, cell, keep_waves=True)
    stamp(f"{tag}: systematic offset")
    vos = C.systematic_offset(P, cell)
    stamp(f"{tag}: delay vs dV (offset-corrected)")
    dv, td, tau, t0 = C.delay_vs_dv(P, cell, v_os=vos)
    stamp(f"{tag}: offset MC")
    mc = C.offset_mc(P, cell, n_mc=n_mc, span=0.04, n_steps=80 if not quick else 40)
    rows = C.pvt_1g(P, cell) if pvt and not quick else []
    return {"tran": tr, "vos": vos, "dv": dv, "td": td, "tau": tau, "t0": t0, "mc": mc, "pvt": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join("results", "comparator_1ghz"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    out = args.out
    os.makedirs(out, exist_ok=True)
    spice.SAVE_DIR = os.path.join(out, "netlists")
    P = PDK.sky130()
    if not P.available():
        sys.exit("set SKY130_LIB")
    n_mc = 60 if not args.quick else 16

    # ---------------------------------------------------------------- layouts
    base = C.CmpSizing()
    final = C.CmpSizing(w_tail=8, w_in=8, w_latch_n=4, w_latch_p=4, w_reset=4, nf_big=4)
    lays = {"v1": (LC.CmpLayout(base), "single row, not symmetric, base sizing"),
            "v2": (LC.CmpLayoutSym(base), "mirror-symmetric, base sizing"),
            "v3": (LC.CmpLayoutSymFast(final), "symmetric + fast nets on low tracks, final sizing")}
    lay_info = {}
    for k, (lay, desc) in lays.items():
        lay.write(os.path.join(out, f"cmp_{k}.gds"))
        d = LC.drc(lay)
        ok, log = LC.lvs(lay)
        px = LC.pex(lay)
        w, h = lay.size_um
        lay_info[k] = {"w": w, "h": h, "area": w * h, "drc": d, "drc_total": sum(d.values()), "lvs": ok,
                       "lvs_log": log, "pex": px, "desc": desc}
        render(lay, os.path.join(out, f"layout_{k}.png"),
               f"comparator layout {k} ({desc}) - {w:.1f} x {h:.1f} um, DRC {sum(d.values())} viol., "
               f"LVS {'match' if ok else 'MISMATCH'}")
        stamp(f"layout {k}: {w:.1f}x{h:.1f} um, DRC {sum(d.values())}, LVS {ok}")

    cells = {"schematic (base)": (C.subckt(P, base), False),
             "post-layout v1 (base)": (LC.pex_subckt(lay_info["v1"]["pex"], P), False),
             "post-layout v2 (base)": (LC.pex_subckt(lay_info["v2"]["pex"], P), False),
             "schematic (final)": (C.subckt(P, final), True),
             "post-layout v3 (final)": (LC.pex_subckt(lay_info["v3"]["pex"], P), True)}
    res = {}
    for k, (cell, do_pvt) in cells.items():
        res[k] = characterise(P, cell, k, n_mc, args.quick, pvt=do_pvt)

    # ---------------------------------------------------------------- figures
    fig, axs = plt.subplots(3, 1, figsize=(12, 7), sharex=True)
    for k, ls in (("schematic (final)", "-"), ("post-layout v3 (final)", "--")):
        tr = res[k]["tran"]
        t = tr.t * 1e9
        axs[0].plot(t, tr.waves["clk"], ls, color="k", lw=0.8, label="clk" if ls == "-" else None)
        axs[1].plot(t, tr.waves["qp"], ls, color="tab:blue", lw=0.9, label=f"qp {k}")
        axs[1].plot(t, tr.waves["qn"], ls, color="tab:red", lw=0.9, label=f"qn {k}")
        axs[2].plot(t, (tr.waves["inp"] - 1.0) * 1e3, ls, lw=0.8, label=f"inp - Vcm {k}")
    pat = res["schematic (final)"]["tran"].pattern_mv
    for i, v in enumerate(pat):
        axs[0].text(i + 0.75, 1.9, f"{v:g} mV", fontsize=7, ha="center")
    axs[0].set_ylabel("clk [V]")
    axs[1].set_ylabel("outputs [V]")
    axs[2].set_ylabel("inp - Vcm [mV]\n(kickback)")
    axs[2].set_xlabel("time [ns]")
    for ax in axs:
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, ncol=4)
    fig.suptitle("StrongARM @ 1 GHz (final sizing): input per cycle, schematic (solid) vs post-layout v3 (dashed)")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "waves.png"), dpi=110)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for k, m in zip(res, ("o-", "s--", "^-", "D-", "v--")):
        r = res[k]
        ax.semilogx(r["dv"] * 1e3, r["td"] * 1e12, m, ms=4,
                    label=f"{k}: tau = {r['tau'] * 1e12:.1f} ps (offset-corrected by {r['vos'] * 1e3:.2f} mV)")
    ax.set_xlabel("effective |dVin| [mV]")
    ax.set_ylabel("clk -> qp/qn delay [ps]")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=7)
    ax.set_title("Decision delay at 1 GHz (TT, 27 C)")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "delay_vs_dv.png"), dpi=110)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    bins = np.linspace(-0.04, 0.04, 33) * 1e3
    for k in res:
        mc = res[k]["mc"] * 1e3
        ax.hist(mc, bins=bins, alpha=0.45, label=f"{k}: mean {np.nanmean(mc):.2f} mV, sigma {np.nanstd(mc):.2f} mV")
    ax.set_xlabel("input-referred offset [mV]")
    ax.set_ylabel("count")
    ax.legend(fontsize=7)
    ax.set_title(f"Offset Monte Carlo at 1 GHz ({n_mc} instances, local mismatch)")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "offset_hist.png"), dpi=110)
    plt.close(fig)

    if res["schematic (final)"]["pvt"]:
        fig, axs = plt.subplots(1, 2, figsize=(14, 4))
        labs = [f"{r['corner']}/{r['temp']}C/{r['vdd']:.2f}V" for r in res["schematic (final)"]["pvt"]]
        xx = np.arange(len(labs))
        for j, k in enumerate(("schematic (final)", "post-layout v3 (final)")):
            rows = res[k]["pvt"]
            d1 = [r["delay_1mV"] * 1e12 if math.isfinite(r["delay_1mV"]) and r["all_correct"] else 0 for r in rows]
            axs[0].bar(xx + (j - 0.5) * 0.4, d1, 0.4, label=k)
            axs[1].bar(xx + (j - 0.5) * 0.4, [r["power"] * 1e6 for r in rows], 0.4, label=k)
            for i, r in enumerate(rows):
                if not r["all_correct"]:
                    axs[0].text(i + (j - 0.5) * 0.4, 20, "FAIL", rotation=90, fontsize=7, color="red", ha="center")
        axs[0].axhline(500, color="red", ls=":", lw=0.8)
        axs[0].text(0, 510, "half period = 500 ps", fontsize=7, color="red")
        axs[0].set_ylabel("delay @ 1 mV [ps]")
        axs[1].set_ylabel("power @ 1 GHz [uW]")
        for ax in axs:
            ax.set_xticks(xx)
            ax.set_xticklabels(labs, rotation=60, fontsize=7)
            ax.grid(alpha=0.3, axis="y")
            ax.legend(fontsize=7)
        fig.suptitle("PVT at 1 GHz (final sizing): schematic vs post-layout v3")
        fig.tight_layout()
        fig.savefig(os.path.join(out, "pvt.png"), dpi=110)
        plt.close(fig)

    # ---------------------------------------------------------------- report
    L = []
    w = L.append
    w("# StrongARM comparator @ 1 GHz - schematic, layout, post-layout (SKY130)\n")
    w("Cell: StrongARM latch + 2 output inverters (`src/ti_adc/circuits/comparator1g.py`), 1.8 V, "
      "L = 0.15 um. Base sizing: tail/input 4 um, latch 2 um, reset 1 um, inverters 0.5/1 um. Final "
      "sizing: tail/input 8 um, latch 4 um, reset 4 um. Test: 1 GHz clock (50 %, 20 ps edges), "
      "Vcm = 1.0 V, 200 ohm source resistance per input, 5 fF on each output. ngspice + SKY130.\n")
    w("Note: the schematic netlist has zero source/drain junction area (SKY130 default AS/AD = 0), "
      "so schematic results are optimistic; post-layout adds layout-exact junctions + wiring C.\n")
    w("## 1. Results\n")
    w("| Metric (TT, 27 C, 1.8 V, 1 GHz) | " + " | ".join(res) + " |")
    w("|---|" + "---|" * len(res))
    keys = list(res)

    def row(name, f):
        w(f"| {name} | " + " | ".join(f(res[k]) for k in keys) + " |")
    row("decisions correct in time (12-cycle pattern +-100..+-0.1 mV)",
        lambda r: f"{int(r['tran'].correct.sum())}/{r['tran'].correct.size}")
    row("reset complete every cycle (q low, x/y > 95 % VDD)",
        lambda r: "yes" if r["tran"].reset_ok.all() else "**no**")
    row("power @ 1 GHz", lambda r: f"{r['tran'].power * 1e6:.1f} uW")
    row("energy / decision", lambda r: f"{r['tran'].energy * 1e15:.0f} fJ")
    row("delay clk->Q @ 10 mV (pattern)", lambda r: f"{r['tran'].delay[0] * 1e12:.0f} ps")
    row("delay clk->Q @ 1 mV effective", lambda r: f"{np.interp(1e-3, r['dv'], r['td']) * 1e12:.0f} ps")
    row("delay clk->Q @ 0.1 mV effective", lambda r: f"{np.interp(1e-4, r['dv'], r['td']) * 1e12:.0f} ps")
    row("regeneration tau", lambda r: f"{r['tau'] * 1e12:.1f} ps")
    row("systematic offset (no mismatch)", lambda r: f"{r['vos'] * 1e3:.2f} mV")
    row(f"offset MC sigma ({n_mc} inst.)", lambda r: f"{np.nanstd(r['mc']) * 1e3:.2f} mV")
    row("offset MC mean", lambda r: f"{np.nanmean(r['mc']) * 1e3:.2f} mV")
    row("kickback (peak at input, 200 ohm source)", lambda r: f"{r['tran'].kickback_mv:.1f} mV")
    w("")
    w("Systematic offset: coarse 0.2 mV staircase, then a 10 uV staircase around it. Delays are measured from the clock "
      "50 % point to the first output (qp or qn) crossing VDD/2. 'effective' = input minus the "
      "systematic offset of that netlist.\n")
    w("## 2. Layout iterations\n")
    lk = list(lay_info)
    w("| | " + " | ".join(f"{k}: {lay_info[k]['desc']}" for k in lk) + " |")
    w("|---|" + "---|" * len(lk))
    w("| size | " + " | ".join(f"{lay_info[k]['w']:.1f} x {lay_info[k]['h']:.1f} um = {lay_info[k]['area']:.0f} um^2"
                             for k in lk) + " |")
    w(f"| DRC ({len(LC.RULES)}-rule subset) | " + " | ".join(f"{lay_info[k]['drc_total']} violations" for k in lk) + " |")
    w("| LVS (KLayout extraction vs schematic) | " + " | ".join("match" if lay_info[k]["lvs"] else "MISMATCH"
                                                               for k in lk) + " |")
    for net in ("outp", "outn", "x", "y", "qp", "qn", "clk", "tail"):
        w(f"| C to ground: {net} | " + " | ".join(f"{lay_info[k]['pex'].c_ground[net] * 1e15:.2f} fF" for k in lk) + " |")

    def cc(px, a, b):
        return px.c_couple.get((a, b), px.c_couple.get((b, a), 0)) * 1e15
    for a, b, c, d in (("outp", "y", "outn", "x"), ("outn", "qp", "outp", "qn"), ("outp", "x", "outn", "y")):
        w(f"| coupling {a}-{b} / {c}-{d} | " + " | ".join(
            f"{cc(lay_info[k]['pex'], a, b):.2f} / {cc(lay_info[k]['pex'], c, d):.2f} fF" for k in lk) + " |")
    w("| coupling outp-outn | " + " | ".join(f"{cc(lay_info[k]['pex'], 'outp', 'outn'):.2f} fF" for k in lk) + " |")
    w("")
    w("Layer stack used: nwell, diff, tap, n/psdm, poly, npc, licon, li1, mcon, met1 (+ via, met2 "
      "for the v2 crossover). GDS: `cmp_v1.gds`, `cmp_v2.gds`, `cmp_v3.gds` (SKY130 GDS layer numbers).\n")
    if res["schematic (final)"]["pvt"]:
        w("## 3. PVT at 1 GHz, final sizing (12 cases)\n")
        w("| corner | T | VDD | sch: delay@1mV | sch: power | sch: ok | post v3: delay@1mV | post v3: power | post v3: ok |")
        w("|---|---|---|---|---|---|---|---|---|")
        for a, b in zip(res["schematic (final)"]["pvt"], res["post-layout v3 (final)"]["pvt"]):
            fd = lambda r: f"{r['delay_1mV'] * 1e12:.0f} ps" if math.isfinite(r["delay_1mV"]) else "-"  # noqa: E731
            w(f"| {a['corner']} | {a['temp']} | {a['vdd']:.2f} | {fd(a)} | {a['power'] * 1e6:.0f} uW | "
              f"{'yes' if a['all_correct'] else '**FAIL**'} | {fd(b)} | {b['power'] * 1e6:.0f} uW | "
              f"{'yes' if b['all_correct'] else '**FAIL**'} |")
        w("\n'ok' = every decision of the +-1 / +-3 / +-10 mV pattern made correctly within the 500 ps "
          "evaluation phase (sub-mV inputs are far below the ~10 mV random offset and are covered by "
          "the systematic-offset measurement instead).\n")
    w("## 4. Method limits\n")
    w("- DRC is a subset of the SKY130 rules (widths, spacings, enclosures; no density, antenna, "
      "latch-up or off-grid rules); the official Magic/KLayout decks were not available here.")
    w("- PEX: device junction areas/perimeters (AS/AD/PS/PD) are exact from the layout; wire capacitance "
      "uses area/fringe/overlap/lateral coefficients (poly from the SKY130 model files, li1/met1/met2 "
      "approximate public values, `PEX_COEFF`); wire resistance is not extracted (C-only).")
    w("- Comparator noise is not simulated (needs transient/periodic noise; ngspice lacks device "
      "transient noise).\n")
    with open(os.path.join(out, "REPORT.md"), "w") as fh:
        fh.write("\n".join(L))

    summ = {k: {"power": r["tran"].power, "energy": r["tran"].energy, "correct": r["tran"].correct.tolist(),
                "delay_pattern": r["tran"].delay.tolist(), "tau": r["tau"], "t0": r["t0"], "vos": r["vos"],
                "mc": r["mc"].tolist(), "kickback_mv": r["tran"].kickback_mv,
                "dv": r["dv"].tolist(), "td": r["td"].tolist(), "pvt": r["pvt"]} for k, r in res.items()}
    summ["layout"] = {k: {kk: (vv if kk != "pex" else {"c_ground": vv.c_ground,
                                                       "c_couple": {f"{a}|{b}": c for (a, b), c in vv.c_couple.items()},
                                                       "devices": vv.devices})
                          for kk, vv in v.items()} for k, v in lay_info.items()}
    with open(os.path.join(out, "summary.json"), "w") as fh:
        json.dump(summ, fh, indent=1, default=str)
    stamp(f"done -> {out}")


if __name__ == "__main__":
    main()
