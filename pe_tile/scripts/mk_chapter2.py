"""Build 'Chapter Two - PE tile and 8x8 array' PDF: tile and array layouts + performance.
Usage: python3 scripts/mk_chapter2.py <out.pdf>   (run from pe_tile/, after `make gls signoff`)
Reads: docs/img/*.png (scripts/render_gds.py), orfs/pins_*.json, build/signoff_*.rpt."""
import json, re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.image import imread
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

OUT = sys.argv[1]
IMG = "docs/img"
F = "/usr/share/fonts/truetype/dejavu/"
for n, f in [("DV", "DejaVuSans"), ("DVB", "DejaVuSans-Bold"), ("DVS", "DejaVuSerif"),
             ("DVSB", "DejaVuSerif-Bold"), ("DVM", "DejaVuSansMono")]:
    pdfmetrics.registerFont(TTFont(n, F + f + ".ttf"))
addMapping("DVS", 0, 0, "DVS"); addMapping("DVS", 1, 0, "DVSB")
addMapping("DV", 0, 0, "DV"); addMapping("DV", 1, 0, "DVB")

INK, ACC, RULE, BAND = (colors.HexColor(c) for c in ("#1b2733", "#1f5f8b", "#c9d3dc", "#eef3f7"))
ss = getSampleStyleSheet()
body = ParagraphStyle("b", parent=ss["Normal"], fontName="DVS", fontSize=9.6, leading=13.6, textColor=INK, spaceAfter=6)
small = ParagraphStyle("s", parent=body, fontSize=8, leading=10.5, spaceAfter=3, textColor=colors.HexColor("#4a5662"))
h1 = ParagraphStyle("h1", parent=body, fontName="DVB", fontSize=13, leading=17, spaceBefore=12, spaceAfter=6, textColor=ACC)
h2 = ParagraphStyle("h2", parent=body, fontName="DVB", fontSize=10.5, leading=14, spaceBefore=8, spaceAfter=4)
cell = ParagraphStyle("c", parent=body, fontName="DV", fontSize=7.6, leading=9.6, spaceAfter=0)
cellb = ParagraphStyle("cb", parent=cell, fontName="DVB")
bullet = ParagraphStyle("bl", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=3)
cap = ParagraphStyle("cap", parent=small, alignment=TA_CENTER)
def P(t, s=body): return Paragraph(t, s)
def bl(t): return Paragraph(t, bullet, bulletText="•")


def table(rows, widths, head_rows=1, sections=()):
    data = [[P(c, cellb if (i < head_rows or j == 0) else cell) for j, c in enumerate(r)] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=head_rows)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LINEBELOW", (0, head_rows - 1), (-1, head_rows - 1), 0.8, INK),
          ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK), ("LINEBELOW", (0, -1), (-1, -1), 0.8, INK),
          ("BACKGROUND", (0, 0), (-1, head_rows - 1), BAND),
          ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    for i in range(head_rows, len(rows)):
        st.append(("LINEBELOW", (0, i), (-1, i), 0.25, RULE))
    for i in sections:
        st += [("SPAN", (0, i), (-1, i)), ("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f6f8fa"))]
    t.setStyle(TableStyle(st))
    return t


def img(path, width_mm):
    from PIL import Image as PI
    w, h = PI.open(path).size
    return Image(path, width=width_mm * mm, height=width_mm * mm * h / w)


# ---------------------------------------------------------------- measured data
def signoff(d):
    t = open(f"build/signoff_{d}.rpt").read()
    g = lambda p: float(re.search(p, t).group(1))
    r2r = t.split("register-to-register only")[1]
    return dict(setup=g(r"worst slack max (-?[\d.]+)"), hold=g(r"worst slack min (-?[\d.]+)"),
                pmin=g(r"core_clock period_min = ([\d.]+)"),
                r2r=float(re.search(r"(-?[\d.]+)\s+slack \(", r2r).group(1)),
                power=float(re.search(r"^Total\s+\S+\s+\S+\s+\S+\s+(\S+)", t, re.M).group(1)),
                clk=float(re.search(r"^Clock\s+[\d.e+-]+\s+[\d.e+-]+\s+[\d.e+-]+\s+([\d.e+-]+)", t, re.M).group(1)))

T = {"ws": 10.8, "is": 10.8, "os": 16.2}
DIE = {"ws": (89.64, 87.48), "is": (89.64, 87.48), "os": (132.84, 130.68)}
# GLS full-rate run (tb, six back-to-back tiles): MACs and cycles from first input to last output
RUN = {"ws": (24576, 398), "is": (24576, 398), "os": (24576, 406)}
# Tile results (TT, routed, SPEF) from orfs tile runs; see README for the commands
TILE = {
    "ws": dict(cells=705, ff=55, clkbuf=5, hold=35, std=80.5, util=71, out=76.6, inp=759, r2r=245.1,
               holds=2.8, ir=2.6, pins=77),
    "os": dict(cells=1420, ff=116, clkbuf=17, hold=98, std=168.4, util=66, out=72.4, inp=790, r2r=303.0,
               holds=1.5, ir=5.7, pins=103),
}
TILE["is"] = TILE["ws"]
GLUE = {"ws": 9, "is": 9, "os": 9}   # clock spine: 1 root + 8 row buffers
S = {d: signoff(d) for d in ("ws", "is", "os")}
for d in S:
    macs, cyc = RUN[d]
    s = S[d]
    s["e_mac"] = s["power"] * cyc * 1e-9 / macs * 1e12           # pJ/MAC
    s["topsw"] = 2 / s["e_mac"]
    s["area"] = DIE[d][0] * DIE[d][1]
    s["util"] = macs / (64 * cyc) * 100


# ---------------------------------------------------------------- annotated tile figures
def tile_figure(d, out):
    size = T[d]
    pins = json.load(open(f"orfs/pins_{d}.json"))
    im = imread(f"{IMG}/tile_{d}.png")
    pad = size * 0.01
    fig, ax = plt.subplots(figsize=(6.6, 6.6), dpi=200)
    ax.imshow(im, extent=(-pad, size + pad, -pad, size + pad), interpolation="lanczos")
    ax.set_xlim(-size * 0.42, size * 1.42); ax.set_ylim(-size * 0.30, size * 1.30)
    ax.axis("off")
    groups = {}
    for n, l, x, y, w, h in pins:
        b = n.split("[")[0]
        edge = "clk" if b == "clk" else ("W" if x < 0.2 else "E" if x > size - 0.2 else "N" if y > size - 0.2 else "S")
        groups.setdefault((b, edge, l), []).append((x, y, n))
    kw = dict(fontsize=6.3, family="DejaVu Sans")
    for (b, edge, l), ps in groups.items():
        xs = [p[0] for p in ps]; ys = [p[1] for p in ps]
        lab = f"{b}[{len(ps) - 1}:0]" if len(ps) > 1 else b
        if edge == "W":
            ax.annotate(f"{lab}  {l}", (0, sum(ys) / len(ys)), (-size * 0.07, sum(ys) / len(ys)), ha="right", va="center",
                        arrowprops=dict(arrowstyle="-", lw=0.4, color="#333"), **kw)
            ax.plot([-0.25, -0.25], [min(ys), max(ys)], color="#e46c0a", lw=2)
        elif edge == "E":
            ax.annotate(f"{lab}  {l}", (size, sum(ys) / len(ys)), (size * 1.07, sum(ys) / len(ys)), ha="left", va="center",
                        arrowprops=dict(arrowstyle="-", lw=0.4, color="#333"), **kw)
            ax.plot([size + 0.25] * 2, [min(ys), max(ys)], color="#e46c0a", lw=2)
        elif edge in "NS":
            yy, ty, va = (size + 0.25, size * 1.06, "bottom") if edge == "N" else (-0.25, -size * 0.06, "top")
            ax.plot([min(xs), max(xs)], [yy, yy], color="#8064a2", lw=2)
            ax.text(sum(xs) / len(xs), ty, f"{lab}\n{l}", ha="center", va=va, **kw)
        else:
            ax.plot(xs, ys, marker="o", ms=7, mfc="none", mec="black", mew=1.2)
            ax.annotate(f"clk  ({l}, interior)", (xs[0], ys[0]), (size * 0.25, -size * 0.2), ha="center",
                        arrowprops=dict(arrowstyle="->", lw=0.6), **kw)
    ax.text(size / 2, size * 1.24, f"pe_{d}: {size} × {size} µm, {len(pins)} pins, metals M1–M6",
            ha="center", fontsize=8, weight="bold")
    ax.text(-size * 0.40, -size * 0.27, "orange: M4 west→east pins · purple: M5 north→south pins · "
            "M5 straps (vertical, violet) and M6 straps (horizontal, red) carry VDD/VSS",
            fontsize=5.6, color="#444")
    fig.savefig(out, bbox_inches="tight", pad_inches=0.05); plt.close(fig)

for d in ("ws", "os"):
    tile_figure(d, f"{IMG}/tile_{d}_ann.png")


# ---------------------------------------------------------------- document
def page(c, d):
    c.saveState()
    c.setFont("DV", 7.5); c.setFillColor(colors.HexColor("#6b7680"))
    c.drawString(18 * mm, 10 * mm, "Chapter Two — PE tiles and abutted 8×8 arrays (INT8, ASAP7, TT 0.7 V)")
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, str(d.page))
    c.restoreState()

f1 = lambda v: f"{v:+.1f} ps"
s = [Spacer(1, 14 * mm),
     P("Chapter Two", ParagraphStyle("k", parent=body, fontName="DVB", fontSize=11, textColor=ACC)),
     P("PE tiles and abutted 8×8 arrays", ParagraphStyle("t", parent=body, fontName="DVSB", fontSize=24, leading=30, spaceAfter=4)),
     P("One INT8 processing element placed and routed once, then tiled 64 times by abutment. At array level, "
       "only clock buffers are added.", ParagraphStyle("st", parent=body, fontSize=12, leading=16, textColor=colors.HexColor("#4a5662"))),
     Spacer(1, 3 * mm),
     P("December 2026 · OpenROAD-flow-scripts 26Q3 · ASAP7 RVT, typical corner 0.7 V / 25 °C · 1 GHz target", small),
     Spacer(1, 4 * mm)]

ws, os_ = S["ws"], S["os"]
s += [P("2.1 Summary", h1),
      bl(f"<b>All three arrays sign off at 1 GHz (TT).</b> Hierarchical STA covers the routed top level plus all 64 "
         f"routed tile netlists, each with its own extracted parasitics. Worst setup slack is {f1(ws['setup'])} for "
         f"WS/IS and {f1(os_['setup'])} for OS, and worst hold slack is {f1(ws['hold'])} / {f1(os_['hold'])}. "
         f"Register-to-register Fmax is {1e3 / ws['pmin']:.2f} GHz for WS/IS and {1e3 / os_['pmin']:.2f} GHz for OS."),
      bl(f"<b>Energy per MAC with gate-level simulation activity:</b> {ws['e_mac']:.3f} pJ for WS/IS "
         f"({ws['topsw']:.1f} TOPS/W) and {os_['e_mac']:.3f} pJ for OS ({os_['topsw']:.1f} TOPS/W). Sustained "
         f"utilisation is {ws['util']:.1f}% and {os_['util']:.1f}%."),
      bl(f"<b>The only glue logic is clock buffers:</b> {GLUE['ws']} per array (one root and eight row buffers). Every other "
         "signal net is either a zero-length abutment, where the output pin of one tile touches the input pin of the "
         "next, or a straight stub on the same track from an array-edge port to the edge tile."),
      bl("<b>Every tile and every array routes with 0 DRC and 0 antenna violations.</b> VDD and VSS are fully "
         "connected in every layout."),
      bl("<b>The tiles fill 95% of the die</b> (WS/IS), so the abutted array is compact. The only overhead is the "
         "3.24 µm clock-buffer column and the 0.54 µm power margins at the south and north edges.")]

rows = [["", "WS", "IS", "OS"],
        ["8×8 array, TT 0.7 V, 1 GHz", "", "", ""],
        ["Die (µm) / area", *[f"{DIE[d][0]:.2f} × {DIE[d][1]:.2f} / {S[d]['area'] / 1e6:.4f} mm²" for d in ("ws", "is", "os")]],
        ["Tile / tiles share of die", *[f"{T[d]} µm / {64 * T[d] ** 2 / S[d]['area'] * 100:.1f}%" for d in ("ws", "is", "os")]],
        ["Glue logic (top level)", *[f"{GLUE[d]} clock buffers, 0 other cells" for d in ("ws", "is", "os")]],
        ["Setup WNS / TNS", *[f"{f1(S[d]['setup'])} / 0" for d in ("ws", "is", "os")]],
        ["Reg-to-reg WNS (tile-to-tile)", *[f1(S[d]["r2r"]) for d in ("ws", "is", "os")]],
        ["Hold WNS", *[f1(S[d]["hold"]) for d in ("ws", "is", "os")]],
        ["Fmax (reg-to-reg)", *[f"{1e3 / S[d]['pmin']:.3f} GHz" for d in ("ws", "is", "os")]],
        ["Peak throughput", *["64 MAC/cycle = 128 GOPS" for d in ("ws", "is", "os")]],
        ["Sustained (GLS, 6 tiles)", *[f"{S[d]['util']:.1f}% = {S[d]['util'] * 1.28:.1f} GOPS" for d in ("ws", "is", "os")]],
        ["Power (GLS activity)", *[f"{S[d]['power'] * 1e3:.2f} mW (clock {S[d]['clk'] * 1e3:.2f})" for d in ("ws", "is", "os")]],
        ["Energy / MAC", *[f"<b>{S[d]['e_mac']:.3f} pJ</b>" for d in ("ws", "is", "os")]],
        ["TOPS/W (2 ops per MAC)", *[f"<b>{S[d]['topsw']:.2f}</b>" for d in ("ws", "is", "os")]],
        ["Peak TOPS/mm²", *[f"{0.128 / (S[d]['area'] / 1e6):.1f}" for d in ("ws", "is", "os")]],
        ["Route DRC / antenna / IR (top)", *["0 / 0 / 0.13%" for d in ("ws", "is", "os")]],
        ["Single PE tile (routed, SPEF)", "", "", ""],
        ["Cells / flops / std-cell area", *[f"{TILE[d]['cells']} / {TILE[d]['ff']} / {TILE[d]['std']} µm² ({TILE[d]['util']}%)" for d in ("ws", "is", "os")]],
        ["Clock buffers / hold buffers", *[f"{TILE[d]['clkbuf']} / {TILE[d]['hold']}" for d in ("ws", "is", "os")]],
        ["Reg-to-reg setup slack", *[f1(TILE[d]["r2r"]) for d in ("ws", "is", "os")]],
        ["Out budget: CLK→Q→pin (≤ 100 ps)", *[f"{TILE[d]['out']} ps" for d in ("ws", "is", "os")]],
        ["In budget: pin→D + setup (≤ 860 ps)", *[f"{TILE[d]['inp']} ps" for d in ("ws", "is", "os")]],
        ["Hold slack (tile)", *[f1(TILE[d]["holds"]) for d in ("ws", "is", "os")]],
        ["Pins / IR drop (tile)", *[f"{TILE[d]['pins']} / {TILE[d]['ir']} mV" for d in ("ws", "is", "os")]]]
arr_rows, tile_rows = rows[:16], [rows[0]] + rows[17:]
arr_rows[1] = ["8×8 array, TT 0.7 V, 1 GHz", "", "", ""]
s += [Spacer(1, 2 * mm), table(arr_rows, [52 * mm, 41 * mm, 41 * mm, 41 * mm], sections=(1,)),
      P("Table 1. 8×8 array performance. WS and IS are the same circuit with the operands renamed, and the test "
        "bench drives them with identical data, so their numbers are identical.", cap)]
s += [PageBreak(), P("2.2 Single PE tile", h1),
      table(tile_rows, [52 * mm, 41 * mm, 41 * mm, 41 * mm]),
      P("Table 2. Routed PE tiles, TT, with extracted parasitics. The boundary budgets exclude the tile's own "
        "clock-tree delay; see 2.3.", cap)]
s += [P("2.3 Tile timing contract", h2),
      P("Inside an array, a path that crosses a tile boundary leaves a flop in one tile and ends at a flop in the "
        "next, with no logic in between. The 1000 ps period was split per the approved plan: at most 100 ps from "
        "the source flop's clock pin to the output pin, 20 ps skew, at most 860 ps from the input pin to the capture "
        "flop including setup, and 20 ps uncertainty. Both sides include the tile's own clock-tree delay "
        "(≈ 60 ps in WS/IS, ≈ 80 ps in OS). That delay is identical in every tile, so it cancels on a tile-to-tile "
        "path, and Table 2 reports the budgets with it removed. The array-level STA below times these paths "
        "directly, with no budgets involved.")]


s += [P("2.4 PE tile layouts", h2),
      P("Each tile is a hard macro whose core equals its die. Rows run edge to edge, so the VDD/VSS rails of "
        "vertically adjacent tiles merge. West-to-east signals use M4 pins and north-to-south signals use M5 pins. "
        "Every input sits at exactly the coordinates of the matching output on the opposite edge, so a tile's "
        "outputs land on its neighbour's inputs. The clock pin is an M6 shape inside the tile, reached from the "
        "array's M7 clock drops. Power comes in on the tile's own M5/M6 straps, which the array's M7 straps connect "
        "to by vias."),
      PageBreak(), img(f"{IMG}/tile_ws_ann.png", 150),
      P("Figure 1. pe_ws (also pe_is) routed tile, 10.8 × 10.8 µm. Activations a and bank bit ab run west to east; "
        "weight load (w, ld, lb) and partial sums p run north to south.", cap),
      PageBreak(),
      img(f"{IMG}/tile_os_ann.png", 150),
      P("Figure 2. pe_os routed tile, 16.2 × 16.2 µm. a, av and al run west to east; b, q and qv run north to "
        "south. q carries finished 32-bit results down the column to the drain.", cap)]

s += [PageBreak(), P("2.5 8×8 array layouts", h1),
      P("The 64 tiles are placed by script at (3.24 + 10.8·c, 0.54 + 10.8·(7 − r)) µm, all in R0 orientation. "
        "The array adds only three things. (1) A clock spine in the 3.24 µm west column: a BUFx24 root next to the "
        "clk port drives eight BUFx24 row buffers, each level with its row of tiles, and each row buffer drives "
        "the 8 clk pins of its row. These nets route on M7/M8 and drop into each tile's M6 clk pin. (2) An M7/M8 power grid "
        "(M7 every 5.4 µm, M8 every 10.8 µm) connects to every tile's M6 straps, and to M1/M2 rails in the clock "
        "column. (3) Wire stubs: every other net is pre-built as one straight fixed wire on its own pin track, "
        "zero-length between abutted tiles and 3.24 µm or 0.54 µm long from an edge port to the edge tile. The "
        "router routes only the clock."),
      img(f"{IMG}/arr_ws.png", 165),
      P(f"Figure 3. sa8_ws routed array, {DIE['ws'][0]} × {DIE['ws'][1]} µm. Teal: M7 straps; yellow: M8 straps; "
        "red/violet: each tile's M6/M5 straps. The north and south edges carry the w/ld/lb/p input and p output "
        "port stubs; the west edge carries the a/ab ports and the clock column.", cap),
      PageBreak(),
      img(f"{IMG}/arr_ws_corner.png", 165),
      P("Figure 4. Bottom-left 26 × 22 µm of sa8_ws. Left to right: the clock column, with its M1/M2 rails, M7 "
        "straps and west-port M4 stubs (orange) leading into tile column 0, then abutted tiles. Along the bottom "
        "edge, the M5 stubs (purple) of the p_s output ports cross the 0.54 µm margin.", cap),
      img(f"{IMG}/arr_os.png", 165),
      P(f"Figure 5. sa8_os routed array, {DIE['os'][0]} × {DIE['os'][1]} µm.", cap)]

s += [PageBreak(), P("2.6 Sign-off method", h1),
      bl("<b>Timing:</b> OpenSTA reads the array netlist and the tile netlist (linked hierarchically, 64 instances), "
         "the top-level SPEF and the tile SPEF annotated onto each of the 64 instances. There are no abstract "
         "timing models: every tile-to-tile path is timed through real gates and extracted wires on both sides, "
         "with the propagated clock (top-level tree plus each tile's tree)."),
      bl("<b>Array I/O:</b> the blocks that feed and drain the array are modelled as flops on the same balanced "
         "clock tree, via a virtual clock whose early/late latency is the array's measured insertion "
         "range, measured on each array. The edge budgets are the same as for a single tile (input 120 ps, output "
         "880 ps). Without this virtual clock, the array insertion delay would be charged entirely to the I/O "
         "paths."),
      bl("<b>Function:</b> the routed array netlist plus 64 copies of the routed tile netlist simulate the same "
         "self-checking testbenches as the RTL (Icarus, zero-delay gate models): full rate and a random-stress seed, "
         "every output checked at its exact cycle. All pass."),
      bl("<b>Power:</b> OpenSTA report_power with switching activity from that gate-level simulation "
         "(about 131k annotated pins), over six back-to-back tiles of six random matrices. Because the simulation is "
         "zero-delay, glitch power is not captured, so the combinational power is a lower bound."),
      bl("<b>Physical:</b> 0 detailed-routing DRC and 0 antenna violations for every tile and array. PSM confirms "
         "every VDD/VSS shape is connected. Array IR drop covers the top-level grid only (0.9 mV); tile IR drop is "
         "2.6 mV (WS) and 5.7 mV (OS).")]

s += [P("2.7 Changes from the approved plan", h1),
      bl("<b>Weight/input load (WS/IS):</b> the planned load enable that travels down the column would have left "
         "every row holding the same weight. It is replaced by a 'first one wins' scheme. The controller sends a "
         "burst W[0]…W[7] down each column, top row first, with ld = 1, followed by at least one idle cycle. Each PE "
         "keeps the first word it sees and passes the rest on. Row r loads on cycle L + 2r. This also cuts the N/S "
         "load pins from 18 to 10 (w[7:0], ld, lb)."),
      bl("<b>OS drain:</b> no broadcast signal is used. Each PE forwards results arriving from above first and then "
         "sends its own, so the bottom of each column emits rows 0…7 in order. This needs K ≥ 9."),
      bl("<b>Array margins:</b> the array die extends 0.54 µm (2 rows) beyond the tiles at the south and north "
         "edges. The power-grid generator drops vias on a rail that lies on the die edge; with the margin, the edge "
         "tiles' boundary VSS rails get their vias."),
      bl("<b>Abstract and stubs:</b> the tile abstract used for array placement and routing has obstructions "
         "following the routed shapes rather than a full-tile block, and all non-clock nets are pre-built as fixed "
         "straight wires, so the router cannot insert detours."),
      bl("<b>Clock tree:</b> ORFS's TritonCTS was tried first. It plans an H-tree over the whole array, but the "
         "only legal rows are in the clock column, so its buffers were dragged there. The resulting long wires led "
         "repair to add 11 more buffers, leaving 108 ps of skew in OS and a −4.6 ps tile-to-tile hold violation. "
         "It is replaced by the planned spine (root plus row buffers), built by a pre-CTS hook, which gives every "
         "tile the same two buffer stages."),
      bl("<b>M8 sheet resistance:</b> the ASAP7 tech LEF has no M8 resistance, so the IR-drop analysis uses "
         "M7's value, which is pessimistic.")]

# Chapter One flat 8x8 (systolic3/build/signoff8_*_TT.rpt, ORFS logs of sa_ws8 / sa_os8)
FLAT = {"ws": dict(die=(100.295, 100.295), std=4519, fmax=1.027, setup=26.7, hold=33.4, p=17.29, clk=4.16,
                   e=0.28, util=96.0, run=39.8, route=22.8, mem=4.42, db=54),
        "os": dict(die=(137.946, 137.946), std=8657, fmax=1.048, setup=45.4, hold=34.1, p=30.00, clk=8.01,
                   e=0.50, util=94.3, run=75.3, route=44.4, mem=8.28, db=105)}
HIER_TOOL = {"ws": dict(run=(1.8, 7.7), route=(0.7, 6.9), mem=1.24, db=5),
             "os": dict(run=(3.2, 9.4), route=(1.7, 8.5), mem=1.27, db=8)}


def pct(a, b): return f"{(b / a - 1) * 100:+.0f}%"


def cmp_rows():
    r = [["", "WS/IS flat", "WS/IS tiled", "Δ", "OS flat", "OS tiled", "Δ"]]
    def add(name, fv, hv, fmt, better=None):
        row = [name]
        for d in ("ws", "os"):
            a, b = fv(d), hv(d)
            row += [fmt(a), f"<b>{fmt(b)}</b>", pct(a, b) if isinstance(a, float) else ""]
        r.append(row)
    fa = lambda d: FLAT[d]["die"][0] * FLAT[d]["die"][1] / 1e6
    ha = lambda d: S[d]["area"] / 1e6
    add("Die area (mm²)", fa, ha, lambda v: f"{v:.4f}")
    add("Std-cell area (µm²)", lambda d: float(FLAT[d]["std"]), lambda d: float(64 * TILE[d]["std"]), lambda v: f"{v:,.0f}")
    add("Fmax (GHz)", lambda d: FLAT[d]["fmax"], lambda d: 1e3 / S[d]["pmin"], lambda v: f"{v:.3f}")
    add("Setup slack @ 1 GHz (ps)", lambda d: f"{FLAT[d]['setup']:+.1f}", lambda d: f"{S[d]['setup']:+.1f}", str)
    add("Hold slack (ps)", lambda d: f"{FLAT[d]['hold']:+.1f}", lambda d: f"{S[d]['hold']:+.1f}", str)
    add("Power @ 1 GHz (mW)", lambda d: FLAT[d]["p"], lambda d: S[d]["power"] * 1e3, lambda v: f"{v:.1f}")
    add("Clock power (mW)", lambda d: FLAT[d]["clk"], lambda d: S[d]["clk"] * 1e3, lambda v: f"{v:.2f}")
    add("Energy / MAC (pJ)", lambda d: FLAT[d]["e"], lambda d: S[d]["e_mac"], lambda v: f"{v:.3f}")
    add("TOPS/W", lambda d: 2 / FLAT[d]["e"], lambda d: S[d]["topsw"], lambda v: f"{v:.2f}")
    add("TOPS/mm² @ 1 GHz", lambda d: 0.128 / fa(d), lambda d: 0.128 / ha(d), lambda v: f"{v:.1f}")
    add("TOPS/mm² @ Fmax", lambda d: 0.128 * FLAT[d]["fmax"] / fa(d), lambda d: 0.128e3 / S[d]["pmin"] / ha(d),
        lambda v: f"{v:.1f}")
    add("Utilisation (GLS)", lambda d: f"{FLAT[d]['util']:.1f}%", lambda d: f"{S[d]['util']:.1f}%", str)
    return r


def tool_rows():
    r = [["", "WS flat", "WS tiled (tile + array)", "OS flat", "OS tiled (tile + array)"]]
    def row(name, f, h): r.append([name, f("ws"), h("ws"), f("os"), h("os")])
    row("Full PnR wall time", lambda d: f"{FLAT[d]['run']} min",
        lambda d: f"<b>{sum(HIER_TOOL[d]['run']):.1f} min</b> ({HIER_TOOL[d]['run'][0]} + {HIER_TOOL[d]['run'][1]})")
    row("Detailed route", lambda d: f"{FLAT[d]['route']} min",
        lambda d: f"{HIER_TOOL[d]['route'][0]} + {HIER_TOOL[d]['route'][1]} min")
    row("Speed-up", lambda d: "1×", lambda d: f"<b>{FLAT[d]['run'] / sum(HIER_TOOL[d]['run']):.1f}×</b>")
    row("Peak memory", lambda d: f"{FLAT[d]['mem']} GB",
        lambda d: f"<b>{HIER_TOOL[d]['mem']} GB</b> ({FLAT[d]['mem'] / HIER_TOOL[d]['mem']:.1f}× less)")
    row("Final database", lambda d: f"{FLAT[d]['db']} MB", lambda d: f"{HIER_TOOL[d]['db']} MB")
    r.append(["Sign-off (STA + power)", "30 s", "33 s (64 tile SPEFs)", "–", "–"])
    r.append(["Activity VCD", "96 MB", "116 MB", "–", "–"])
    return r


W7 = [40 * mm, 21 * mm, 23 * mm, 13 * mm, 21 * mm, 23 * mm, 13 * mm]
s += [PageBreak(), P("2.8 Comparison with Chapter One (flat 8×8)", h1),
      P("Both versions use ASAP7 RVT at TT 0.7 V, a 1 GHz target, and power from the same kind of gate-level "
        "simulation activity. The flat arrays are Chapter One's ORFS runs at the default 45% core utilisation. "
        "The comparison slightly favours the tiled arrays: the flat ones also contain the edge skew/de-skew "
        "registers and the controller interface, which the tiled arrays leave to the testbench."),
      P("2.8.1 Silicon", h2),
      table(cmp_rows(), W7),
      P("Table 3. Flat versus tiled 8×8 arrays. Δ is tiled relative to flat. Tiled std-cell area is 64 × the "
        "tile's, excluding the 9 spine buffers and tapcells.", cap),
      bl("<b>Area:</b> the die shrinks (−22% WS, −9% OS) even though there are more standard cells, because each "
         "tile is packed to 66–71% while the flat runs placed at 45%."),
      bl("<b>Speed:</b> every tile-to-tile path is short and the same in every tile, and the spine gives about "
         "2 ps skew between tiles, so Fmax rises 15% (WS) and 7% (OS). The flat array's worst path ran through "
         "its edge skew registers."),
      bl("<b>WS/IS energy:</b> 6% better, almost all of it from the clock: nine large spine buffers plus a 5-buffer "
         "tree per tile cost 43% less than the flat global tree."),
      bl("<b>OS energy:</b> 18% worse. Each OS tile carries 98 hold buffers (6,272 across the array), about 14% more "
         "flip-flops than a flat OS PE, and its own 17-buffer clock tree, so clock power rises from 8.0 to "
         "11.0 mW. Timing each tile on its own forces conservative hold fixing inside every tile. Budgeting hold "
         "with the real neighbour delays should recover most of this; it has not been tried yet."),
      P("2.8.2 Tool time, memory and data", h2),
      table(tool_rows(), [38 * mm, 25 * mm, 44 * mm, 25 * mm, 44 * mm]),
      P("Table 4. Wall-clock time and peak memory of the ORFS steps on the same machine, from the step logs. "
        "Array-level detailed route is mostly pin-access analysis of the 64 tile instances, not real routing.", cap),
      bl("<b>4–6× faster, 3.5–6.5× less memory.</b> The gap grows with array size. Chapter One's flat 16×16 "
         "never finished detailed routing in reasonable time and was signed off at global route only. A tiled "
         "16×16 reuses the same tile unchanged and reruns only the array step."),
      bl("<b>Iteration cost:</b> a PE change reruns a 2–3 min tile flow plus the array step; in the flat flow it "
         "is another full 40–75 min run. Sign-off time is about the same for both."),
      P("2.8.3 Engineering effort", h2),
      table([["", "Flat", "Tiled"],
             ["Flow scripts and config", "~125 lines (stock ORFS)",
              "~600 lines: pin planner, array generator, placement, power grid, wire stubs, clock spine, tile "
              "abstracts, hierarchical sign-off"],
             ["RTL changes", "none", "first-one-wins weight/input load (10 load pins); OS drain through the tiles"],
             ["Problems that needed a fix", "1–2",
              "8: pins re-placed, edge rails losing vias, router could not reach tile pins, ORFS stripping the "
              "stub wires, missing M8 resistance, TritonCTS skewing OS by 108 ps, I/O timing paying the clock "
              "insertion delay, M7 width rule"],
             ["Each further run", "another full run", "reuse the tiles; only the array step reruns"]],
            [40 * mm, 40 * mm, 95 * mm]),
      P("Table 5. Engineering effort.", cap),
      P("2.8.4 Verdict", h2),
      P(f"For WS/IS the tiled array is better on every count: 22% less die area, 15% higher Fmax, 6% less energy "
        f"({ws['e_mac']:.3f} pJ/MAC, {ws['topsw']:.1f} TOPS/W), 28–47% more TOPS/mm², and about 4× less tool "
        f"time. OS gains area, speed and tool time but loses about 18% in energy ({os_['e_mac']:.3f} pJ/MAC); "
        "the next step for OS is tile-level hold budgeting. The cost is a one-off ~600 lines of flow code and two "
        "small RTL changes, which pays back from the second array size onward.")]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                        bottomMargin=16 * mm, title="Chapter Two - PE tiles and 8x8 arrays", author="")
doc.build(s, onFirstPage=page, onLaterPages=page)
print("wrote", OUT)
