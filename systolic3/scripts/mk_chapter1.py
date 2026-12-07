"""Build 'Chapter One - Baseline' PDF for the three systolic-array dataflows."""
import sys
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

OUT, IMG = sys.argv[1], sys.argv[2]
F = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", F + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", F + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVS", F + "DejaVuSerif.ttf"))
pdfmetrics.registerFont(TTFont("DVSB", F + "DejaVuSerif-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVM", F + "DejaVuSansMono.ttf"))
from reportlab.lib.fonts import addMapping
addMapping("DVS", 0, 0, "DVS"); addMapping("DVS", 1, 0, "DVSB")
addMapping("DV", 0, 0, "DV"); addMapping("DV", 1, 0, "DVB")

INK, ACC, RULE, BAND = colors.HexColor("#1b2733"), colors.HexColor("#1f5f8b"), colors.HexColor("#c9d3dc"), colors.HexColor("#eef3f7")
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


def page(c, d):
    c.saveState()
    c.setFont("DV", 7.5); c.setFillColor(colors.HexColor("#6b7680"))
    c.drawString(18 * mm, 10 * mm, "Chapter One — Baseline: WS, IS and OS systolic arrays in ASAP7")
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, str(d.page))
    c.restoreState()


s = []
s += [Spacer(1, 18 * mm),
      P("Chapter One", ParagraphStyle("k", parent=body, fontName="DVB", fontSize=11, textColor=ACC)),
      P("Baseline", ParagraphStyle("t", parent=body, fontName="DVSB", fontSize=28, leading=34, spaceAfter=4)),
      P("Weight-, input- and output-stationary INT8 systolic arrays, synthesised and laid out in ASAP7 at 1 GHz",
        ParagraphStyle("st", parent=body, fontSize=12, leading=16, textColor=colors.HexColor("#4a5662"))),
      Spacer(1, 4 * mm),
      P("December 2026 · OpenROAD-flow-scripts 26Q3 · ASAP7 RVT · branch <font name='DVM'>systolic-dataflows</font>", small),
      Spacer(1, 6 * mm)]

s += [P("1.1 Summary", h1),
      P("This chapter establishes the baseline for the accelerator: three systolic arrays that differ only in "
        "dataflow — which operand stays in the processing element (PE) and which ones move. All three are signed "
        "INT8 × INT8 arrays with one multiply-accumulate (MAC) per PE per cycle, written in Verilog, verified "
        "against a golden model at RTL and gate level, and taken through synthesis, placement, clock-tree "
        "synthesis and routing in the ASAP7 7 nm predictive PDK."),
      bl("<b>WS and IS are the same silicon.</b> One template generates both; they differ in which matrix is "
         "preloaded, so their area, timing and power are identical and the choice between them is a scheduling decision."),
      bl("<b>OS costs ~1.9× the area and ~1.75× the energy per MAC inside the array</b> (32-bit accumulator and "
         "32-bit drain register per PE, against two 8-bit stationary registers and a 20-bit partial sum)."),
      bl("<b>OS moves ~3.7× less data through the on-chip buffers</b> on the GateFormer-T workload. It wins on total "
         "energy whenever a buffer access costs more than about 0.6 pJ per byte."),
      bl("<b>All designs reach ~1 GHz at the typical corner</b> (routed 8×8 meets it with +27/+45 ps slack; "
         "16×16 misses by 4–11 ps before detailed routing). The slow corner reaches 650–710 MHz."),
      bl("<b>16×16 could not be detail-routed in the 15 GB build machine</b>; 16×16 figures use global-route "
         "parasitics, and fully routed 8×8 arrays provide the signoff-quality reference.")]

s += [P("1.2 Architecture", h1),
      P("Every array computes tiles of C = A × B. Operands enter at the array edges, are skewed so that each PE sees "
        "matching operands on the same cycle, and results are de-skewed on the way out. All inputs are registered, "
        "so every path inside the array is register to register and latency is R + C cycles. Each design accepts "
        "tiles back to back without bubbles: WS and IS keep two banks of the stationary operand and load the next "
        "tile while the current one streams; OS captures each finished sum into an output register and drains it "
        "down a shift chain while the next tile accumulates."),
      P("Table 1 is the specification of the three arrays at the reference size of 16 × 16 PEs. Rows marked † "
        "come from the 16×16 global-routed layouts; the fully routed 8×8 results follow in Table 3.", body)]

W = [43 * mm, 43 * mm, 43 * mm, 45 * mm]
spec = [
    ["Parameter", "Weight stationary (WS)", "Input stationary (IS)", "Output stationary (OS)"],
    ["Function", None, None, None],
    ["Computes", "C = A × B; B tile (R × C) held, rows of A streamed", "C = A × B; A tile held, columns of B streamed", "C = A × B; one R × C output tile per K-long stream"],
    ["Array size", "16 × 16 PEs (8 × 8 also built)", "16 × 16 PEs (8 × 8 also built)", "16 × 16 PEs (8 × 8 also built)"],
    ["Operands", "signed INT8 × INT8", "signed INT8 × INT8", "signed INT8 × INT8"],
    ["Held in the PE", "weight B[k][n], 2 banks × 8 bit", "input A[m][k], 2 banks × 8 bit", "output C[m][n], 32-bit accumulator"],
    ["Moves right", "activation A (8 bit + bank bit)", "weight B (8 bit + bank bit)", "A (8 bit + valid + last)"],
    ["Moves down", "partial sum, 20 bit (16 + log2 R)", "partial sum, 20 bit", "B (8 bit); finished outputs on a 32-bit drain chain"],
    ["Output width", "32 bit, sign-extended", "32 bit, sign-extended", "32 bit"],
    ["Output order", "one row of C per cycle", "one column of C per cycle", "R rows per tile, bottom row first"],
    ["Tile constraint", "stream ≥ R + C − 1 vectors before reusing a bank", "same as WS", "K ≥ 2R − 1 (31 at 16 × 16)"],
    ["Double buffering", "bank bit travels with the data", "bank bit travels with the data", "capture register + drain shift chain"],
    ["Latency", "R + C = 32 cycles", "R + C = 32 cycles", "R + C = 32 cycles after the last k"],
    ["Interface (16 × 16)", "w_load, w_bank, w_row[128]; a_valid, a_bank, a_vec[128]; c_valid, c_vec[512]",
     "x_load, x_bank, x_row[128]; b_valid, b_bank, b_vec[128]; c_valid, c_vec[512]",
     "in_valid, in_last, a_vec[128], b_vec[128]; c_valid, c_vec[512]"],
    ["Performance", None, None, None],
    ["Peak throughput @ 1 GHz", "256 GMAC/s (512 GOPS)", "256 GMAC/s (512 GOPS)", "256 GMAC/s (512 GOPS)"],
    ["Measured utilisation (6 tiles, gate level)", "92.3 %", "92.3 %", "89.1 %"],
    ["Fmax TT / SS / FF †", "0.996 / 0.66 / 1.35 GHz", "0.996 / 0.66 / 1.35 GHz", "0.989 / 0.65 / 1.38 GHz"],
    ["Setup slack TT @ 1 GHz †", "−4.3 ps", "−4.3 ps", "−11.2 ps"],
    ["Implementation (ASAP7)", None, None, None],
    ["Std-cell area †", "18,291 µm²", "18,291 µm²", "33,170 µm²"],
    ["Cells / flip-flops †", "150k / 14,705", "150k / 14,705", "268k / 26,337"],
    ["Power TT, simulated activity †", "75.2 mW", "75.2 mW", "126.1 mW"],
    ["Energy per MAC †", "0.32 pJ", "0.32 pJ", "0.55 pJ"],
    ["System (GateFormer-T, one frame, 4.02 GMAC)", None, None, None],
    ["Time per frame @ 1 GHz", "15.7 ms", "15.9 ms", "15.9 ms"],
    ["On-chip buffer traffic", "2,087 MB", "2,124 MB", "560 MB"],
    ["Array energy per frame", "1.28 mJ", "1.28 mJ", "2.22 mJ"],
]
sec = [i for i, r in enumerate(spec) if r[1] is None]
spec = [[r[0], "", "", ""] if r[1] is None else r for r in spec]
s += [PageBreak(), P("Table 1 — Specification of the three arrays (16 × 16)", h2), table(spec, W, sections=sec),
      P("† From the 16 × 16 layouts after global routing, with parasitics estimated from the global routes. "
        "Power uses switching activity from the gate-level simulation. Energy per MAC = power / (256 × 1 GHz × utilisation).", small)]

s += [KeepTogether([P("1.3 Verification", h1),
      P("Two self-checking testbenches cover the designs: <font name='DVM'>tb_stat.sv</font> for WS and IS, "
        "<font name='DVM'>tb_os.sv</font> for OS. Each run streams six back-to-back tiles, the first one filled with "
        "the −128/127 extremes to exercise the full accumulator range. Stress runs insert random input gaps and "
        "random tile lengths; an OS-specific run uses the minimum tile length K = 2R − 1 at full rate."),
      table([["Test", "WS", "IS", "OS"],
             ["RTL 16 × 16 (Verilator): full rate + stress seeds", "PASS (3 seeds)", "PASS (3 seeds)", "PASS (30 seeds, + K-min)"],
             ["Gate level 16 × 16 (global-route netlist, Icarus)", "PASS, 92.3 % util", "PASS, 92.3 %", "PASS, 89.1 %"],
             ["Gate level 8 × 8 (routed netlist): full rate / stress", "PASS, 96.0 % / 70.5 %", "PASS, 96.0 % / 70.5 %", "PASS, 94.3 % / 71.6 %"]],
            [64 * mm, 36 * mm, 36 * mm, 38 * mm]),
      P("Table 2 — Verification results. Utilisation is measured from first input to last output, including one "
        "pipeline fill and drain.", small)])]

s += [P("1.4 Physical design", h1),
      P("All three designs use identical flow settings so the comparison is fair: a 1000 ps clock, 20 % of the "
        "period as input and output delay, 45 % core utilisation, placement density 0.60, typical-corner libraries "
        "for implementation. Signoff timing is checked at the TT, SS and FF corners with OpenSTA; power is computed "
        "from the gate-level simulation activity (VCD)."),
      P("At 16 × 16 each array has about 180,000 nets. The detailed router needed more than 14 GB of memory and was "
        "killed by the 15 GB limit of the build machine four times, including once with 16 GB of swap. The "
        "16 × 16 results therefore come from the global-routed layouts, and the arrays were also built at 8 × 8, "
        "which completes detailed routing with zero DRC and zero antenna violations and gives signoff-quality numbers."),
      KeepTogether([P("Table 3 — 8 × 8 arrays: routed layout, signoff", h2),
      table([["Metric", "WS", "IS", "OS"],
             ["Std-cell area (synthesis / placed)", "4,348 / 4,519 µm²", "same as WS", "8,317 / 8,657 µm²"],
             ["Cells / flip-flops", "35.5k / 3,565", "same", "67.7k / 6,512"],
             ["DRC / antenna violations", "0 / 0", "0 / 0", "0 / 0"],
             ["Setup slack TT / SS / FF @ 1 GHz", "+26.7 / −406.6 / +265.0 ps", "same", "+45.4 / −439.1 / +312.0 ps"],
             ["Fmax TT / SS / FF", "1.03 / 0.71 / 1.36 GHz", "same", "1.05 / 0.70 / 1.45 GHz"],
             ["Worst hold slack", "+19.9 ps (SS)", "same", "+22.6 ps (FF)"],
             ["Power TT, simulated activity", "17.3 mW", "17.3 mW", "30.0 mW"],
             ["Power TT, vectorless (20 % input activity)", "81.6 mW", "81.6 mW", "31.4 mW"],
             ["Energy per MAC", "0.28 pJ", "0.28 pJ", "0.50 pJ"]], W)]),
      Spacer(1, 3 * mm),
      KeepTogether([P("Table 4 — 16 × 16 arrays: all corners (global-route parasitics)", h2),
      table([["Corner", "WS / IS setup slack", "WS / IS power", "OS setup slack", "OS power"],
             ["TT (0.70 V, 25 °C)", "−4.3 ps", "75.2 mW", "−11.2 ps", "126.1 mW"],
             ["SS", "−514.0 ps", "59.2 mW", "−528.0 ps", "99.3 mW"],
             ["FF", "+258.5 ps", "98.8 mW", "+275.7 ps", "165.2 mW"]],
            [34 * mm, 36 * mm, 32 * mm, 36 * mm, 36 * mm]),
      P("Power at all corners uses the same simulated activity and a 1 GHz clock. Hold is met at every corner "
        "(worst +14.0 ps WS/IS and +18.3 ps OS, both at FF).", small)]),
      Spacer(1, 3 * mm),
      KeepTogether([Image(IMG, width=150 * mm, height=150 * mm * 740 / 1430),
                    P("Figure 1 — Routed 8 × 8 layouts, drawn at the same height: WS/IS (left, 4,519 µm² of cells) "
                      "and OS (right, 8,657 µm²). Cyan: power straps; green/red: signal routing.", cap)])]

s += [P("1.5 Discussion", h1),
      P("Array cost.", h2),
      P("An OS PE keeps the full 32-bit sum in place and needs a second 32-bit register to drain it without "
        "stalling, so the flip-flop count nearly doubles (14.7k → 26.3k at 16 × 16) and the adder widens from 20 to "
        "32 bits. Those registers toggle every cycle, which is why OS power is 1.7× higher. In WS and IS the stationary "
        "banks barely toggle, which also explains why the vectorless power estimate is 4.7× too high for them: it "
        "assumes 20 % activity everywhere. Only simulated activity gives a fair comparison."),
      P("System cost.", h2),
      P("In WS and IS, any reduction longer than R spills partial sums out of the array and back in through the "
        "accumulator SRAM — a read and a write of 4 bytes per output per K tile. OS never lets a partial sum leave "
        "the array. On GateFormer-T this is the difference between 2.1 GB and 0.56 GB of buffer traffic per frame. "
        "The array saving of WS (0.94 mJ per frame) is cancelled once buffer accesses cost about 0.6 pJ per byte, "
        "which is in the range of typical 7 nm SRAM macros of tens of kilobytes. The next chapter should therefore "
        "measure the buffer energy rather than assume it."),
      P("Timing.", h2),
      P("The MAC (8 × 8 multiply followed by a 20- or 32-bit add) is the critical path in all three designs and "
        "limits the slow corner to 650–710 MHz. Meeting 1 GHz at SS would need the multiplier split across two "
        "pipeline stages, at the cost of one more register per PE.")]

s += [P("1.6 Limitations and next steps", h1),
      bl("Route the 16 × 16 arrays (and build 32 × 32) on a machine with at least 32 GB of memory, then repeat "
         "signoff with extracted parasitics."),
      bl("Close the small TT setup misses with post-route repair, and evaluate a two-stage pipelined PE for SS."),
      bl("Add the buffer SRAMs and the accumulator to the comparison, so that total energy per frame is measured "
         "rather than estimated from a break-even buffer cost."),
      bl("Measure power with GateFormer-T activations and weights instead of uniform random data."),
      Spacer(1, 2 * mm),
      P("Sources: <font name='DVM'>systolic3/</font> — RTL in <font name='DVM'>rtl/</font>, testbenches in "
        "<font name='DVM'>tb/</font>, flow configuration in <font name='DVM'>orfs/</font>, workload model in "
        "<font name='DVM'>scripts/dataflow_model.py</font>.", small)]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                        title="Chapter One — Baseline", subject="WS, IS and OS systolic arrays in ASAP7")
doc.build(s, onFirstPage=page, onLaterPages=page)
print("wrote", OUT)
