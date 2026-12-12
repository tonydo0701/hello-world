#!/usr/bin/env python3
"""Floorplan and key-device layout views for the 16 x 16 Gb/s SerDes (gdstk).

Writes layout/serdes_16x16G.gds and an SVG per view into layout/img/.

IMPORTANT: generic layers and rules (no foundry PDK). These are floorplans and
device-placement views to show intent - not DRC/LVS-clean mask layout.

    pip install gdstk numpy
    python3 layout/gen_layout.py
"""
import os
import numpy as np
import gdstk
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPoly

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, 'img')
os.makedirs(IMG, exist_ok=True)
MU0 = 4e-7 * np.pi

# generic layer map ---------------------------------------------------------
NW, OD, PO, M1, M2, MT, RPO, CT, BLK, BUMP, PIN = 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12
STYLE = {
    (NW, 0): {'fill': '#e8f0e0', 'stroke': '#7a9a5a', 'stroke-width': '0.3'},
    (OD, 0): {'fill': '#a8d08d', 'stroke': '#4f7f2f', 'stroke-width': '0.2'},
    (PO, 0): {'fill': '#e06666', 'stroke': '#a02020', 'stroke-width': '0.1', 'fill-opacity': '0.85'},
    (M1, 0): {'fill': '#6fa8dc', 'stroke': '#1f4e79', 'stroke-width': '0.1', 'fill-opacity': '0.55'},
    (M2, 0): {'fill': '#b4a7d6', 'stroke': '#5b4b8a', 'stroke-width': '0.1', 'fill-opacity': '0.55'},
    (MT, 0): {'fill': '#f6b26b', 'stroke': '#b45f06', 'stroke-width': '0.4', 'fill-opacity': '0.8'},
    (RPO, 0): {'fill': 'none', 'stroke': '#cc0000', 'stroke-width': '0.3', 'stroke-dasharray': '1,1'},
    (CT, 0): {'fill': '#222222'},
    (BLK, 0): {'fill': '#f3f6fb', 'stroke': '#2370cd', 'stroke-width': '2'},
    (BLK, 1): {'fill': '#fdf1e4', 'stroke': '#e07b1f', 'stroke-width': '2'},
    (BLK, 2): {'fill': '#eef7ee', 'stroke': '#3a8a3a', 'stroke-width': '2'},
    (BLK, 3): {'fill': '#f4f4f4', 'stroke': '#888888', 'stroke-width': '2'},
    (BUMP, 0): {'fill': '#d9d9d9', 'stroke': '#666666', 'stroke-width': '1'},
    (PIN, 0): {'fill': '#2370cd', 'stroke': 'none'},
}
lib = gdstk.Library('serdes_16x16G', unit=1e-6, precision=1e-9)


def rect(cell, x0, y0, x1, y1, layer, dt=0):
    cell.add(gdstk.rectangle((x0, y0), (x1, y1), layer=layer, datatype=dt))


def label(cell, text, x, y, mag=1.0, layer=PIN):
    cell.add(gdstk.Label(text, (x, y), magnification=mag, layer=layer))


def svg(cell, name, figsize=(7, 4), fs=7, notes=None):
    """Render the cell's polygons with matplotlib (layer styles above), labels at a fixed font size."""
    fig, ax = plt.subplots(figsize=figsize)
    order = [NW, BLK, OD, PO, RPO, M1, M2, MT, CT, BUMP, PIN]
    polys = cell.get_polygons()
    polys.sort(key=lambda q: order.index(q.layer) if q.layer in order else 99)
    for q in polys:
        st = STYLE.get((q.layer, q.datatype), {})
        fc = st.get('fill', 'none')
        ax.add_patch(MplPoly(q.points, closed=True, facecolor=fc if fc != 'none' else 'none',
                             edgecolor=st.get('stroke', 'none'), alpha=float(st.get('fill-opacity', 1.0)),
                             lw=0.8, ls='--' if 'stroke-dasharray' in st else '-'))
    for lb in cell.labels:
        ax.text(lb.origin[0], lb.origin[1], lb.text, fontsize=fs, va='center', ha='left',
                color='#111111')
    (x0, y0), (x1, y1) = cell.bounding_box()
    mx, my = 0.04 * (x1 - x0), 0.04 * (y1 - y0)
    ax.set_xlim(x0 - mx, x1 + mx)
    ax.set_ylim(y0 - my, y1 + my)
    ax.set_aspect('equal')
    ax.set_xlabel('µm')
    ax.tick_params(labelsize=7)
    for sp in ax.spines.values():
        sp.set_visible(False)
    if notes:
        fig.text(0.01, 0.01, notes, fontsize=7.5, color='#333333', va='bottom')
    fig.tight_layout(rect=(0, 0.06 if notes else 0, 1, 1))
    fig.savefig(os.path.join(IMG, name + '.svg'))
    if os.environ.get('PREVIEW'):
        fig.savefig(os.path.join(os.environ['PREVIEW'], name + '.png'), dpi=100)
    plt.close(fig)


def wheeler_square(n, dout, w, s):
    din = dout - 2 * n * w - 2 * (n - 1) * s
    davg = (dout + din) / 2
    rho = (dout - din) / (dout + din)
    return 2.34 * MU0 * n ** 2 * davg * 1e-6 / (1 + 2.75 * rho), din


def square_spiral(cell, n, dout, w, s, layer, x0=0.0, y0=0.0, lead=12.0):
    """Square spiral (centre-line path), outer lead on the left; returns the path points."""
    h = dout / 2 - w / 2
    p = w + s
    x, y = x0 - h, y0 - h
    pts = [(x - lead, y), (x, y)]
    dirs = [(0, 1), (1, 0), (0, -1), (-1, 0)]
    for i in range(int(round(4 * n))):
        L = 2 * h - p * ((i - 1) // 2 if i >= 1 else 0)
        dx, dy = dirs[i % 4]
        x, y = x + dx * L, y + dy * L
        pts.append((x, y))
    cell.add(gdstk.FlexPath(pts, w, layer=layer, ends='flush'))
    return pts


# ---------------------------------------------------------------------------
# 1. Macro floorplan (3.65 mm x 1.1 mm)
# ---------------------------------------------------------------------------
def macro():
    c = lib.new_cell('MACRO_FLOORPLAN')
    pitch, lane_w, H = 200.0, 196.0, 1000.0
    common = 450.0
    x = 0.0
    xs = []
    for i in range(16):
        if i == 8:
            x0 = x
            rect(c, x0, 0, x0 + common - 4, H, BLK, 2)
            label(c, 'COMMON', x0 + 60, H * 0.62, 28)
            label(c, 'LC-PLL 8 GHz', x0 + 30, H * 0.52, 20)
            label(c, 'bias / ZCAL', x0 + 50, H * 0.44, 20)
            rect(c, x0 + 60, 120, x0 + 390, 420, BLK, 3)     # PLL VCO inductor keep-out
            label(c, 'VCO inductor', x0 + 75, 270, 16)
            x += common
        rect(c, x, 0, x + lane_w, H, BLK, 0)
        label(c, 'L%d' % i, x + 60, H * 0.55, 30)
        label(c, 'TX', x + 70, H * 0.80, 22)
        label(c, 'RX', x + 70, H * 0.30, 22)
        xs.append(x)
        # bumps: TXP, TXN, RXP, RXN + GND/VDD in a 2-row 150 um pitch pattern above lanes
        for j, (bx, by) in enumerate(((x + 25, H + 60), (x + 110, H + 60), (x + 25, H + 190), (x + 110, H + 190))):
            c.add(gdstk.ellipse((bx + 35, by + 35), 35, layer=BUMP))
        x += pitch
    W = x
    # clock spine (two arms) along the bottom of the lanes
    rect(c, 0, -60, W, -40, MT)
    label(c, 'clock spine  (west arm  <--  centre feed  -->  east arm)', W * 0.3, -110, 26)
    label(c, 'die edge / C4 bumps (TXP, TXN, RXP, RXN per lane + supplies)', W * 0.25, H + 300, 26)
    label(c, '%.2f mm x %.2f mm (lanes 200 um pitch)' % (W / 1000, (H + 300) / 1000), W * 0.33, -190, 26)
    svg(c, 'L1_macro_floorplan', figsize=(7.4, 3.2), fs=6)
    return W


# ---------------------------------------------------------------------------
# 2. One lane floorplan (196 um x 1000 um)
# ---------------------------------------------------------------------------
def lane():
    c = lib.new_cell('LANE_FLOORPLAN')
    W, H = 196.0, 1000.0
    rect(c, 0, 0, W, H, BLK, 3)
    blocks = [
        # name, x0, y0, x1, y1, style
        ('TX T-coil 90x90', 4, 900, 98, 996, 1),
        ('TX driver 60 slices', 102, 900, 192, 996, 0),
        ('TX pre-drv + 2:1 mux', 4, 840, 192, 896, 0),
        ('TX SER 32:2 + FFE', 4, 760, 192, 836, 0),
        ('TX clk buf + DCC + /2..16', 4, 700, 192, 756, 0),
        ('lane digital (FIFO, CDR LF, ctrl)', 4, 540, 192, 696, 2),
        ('RX DES 2:32', 4, 480, 192, 536, 0),
        ('RX samplers + DFE (7)', 4, 410, 192, 476, 0),
        ('PI x2 + DCC', 4, 340, 120, 406, 0),
        ('ILRO', 124, 340, 192, 406, 0),
        ('VGA + offset DAC', 4, 290, 192, 336, 0),
        ('CTLE L_sh 84x84 (x2)', 4, 110, 192, 286, 1),
        ('CTLE + R_S/C_S', 102, 60, 192, 106, 0),
        ('RX T-coil + term', 4, 4, 98, 106, 1),
        ('decap', 102, 4, 192, 56, 3),
    ]
    for nm, x0, y0, x1, y1, st in blocks:
        rect(c, x0, y0, x1, y1, BLK, st)
        label(c, nm, x0 + 3, (y0 + y1) / 2 - 3, 5.5)
    label(c, 'to TXP/TXN bumps', 50, 1008, 6)
    label(c, 'to RXP/RXN bumps (bottom side via RDL)', 4, -14, 6)
    label(c, 'spine tap', W + 6, 728, 6)
    rect(c, W, 724, W + 40, 728, MT)
    svg(c, 'L2_lane_floorplan', figsize=(4.4, 8.6), fs=5.5)


# ---------------------------------------------------------------------------
# 3. Inductors: CTLE shunt peaking, VCO tank, T-coil
# ---------------------------------------------------------------------------
def inductors():
    res = {}
    c = lib.new_cell('INDUCTORS')
    # CTLE L_sh: 3 turns, 84 um, w 4, s 2 (top metal)
    l1, din1 = wheeler_square(3, 84, 4, 2)
    square_spiral(c, 3, 84, 4, 2, MT, 0, 0)
    label(c, 'CTLE L_sh: 3 turns, 84 um, w=4 s=2', -42, -62, 5)
    label(c, 'L ~ %.2f nH (mod. Wheeler)' % (l1 * 1e9), -42, -72, 5)
    res['ctle_lsh_nH'] = l1 * 1e9
    # T-coil: 2-turn, 80 um, centre tap; L1=L2 ~ 0.21 nH, k ~ 0.5
    lt, dint = wheeler_square(2, 80, 4, 2)
    square_spiral(c, 2, 80, 4, 2, MT, 170, 0)
    rect(c, 170 - 2, -40, 170 + 2, -2, M2)     # centre-tap underpass to ESD
    label(c, 'T-coil: 2 turns, 80 um, centre tap', 128, -62, 5)
    label(c, 'L_total ~ %.2f nH (=L1+L2+2M)' % (lt * 1e9), 128, -72, 5)
    res['tcoil_total_nH'] = lt * 1e9
    # VCO: 1 turn 200 um centre-tapped, w=15 (thick top metal)
    lv, dinv = wheeler_square(1, 200, 15, 0)
    x0, y0 = 400, 0
    h = 100 - 7.5
    pts = [(x0 - 12, y0 - 10), (x0 - h, y0 - 10), (x0 - h, y0 - h), (x0 + h, y0 - h), (x0 + h, y0 + h),
           (x0 - h, y0 + h), (x0 - h, y0 + 10), (x0 - 12, y0 + 10)]
    c.add(gdstk.FlexPath(pts, 15, layer=MT, ends='flush'))
    rect(c, x0 + h - 7.5, y0 - 4, x0 + h + 40, y0 + 4, M2)   # centre tap to VDD
    label(c, 'VDD (centre tap)', x0 + h + 10, y0 + 8, 5)
    label(c, 'VCOP', x0 - 40, y0 - 22, 5)
    label(c, 'VCON', x0 - 40, y0 + 14, 5)
    label(c, 'VCO tank: 1 turn, 200 um, w=15', x0 - 90, -125, 5)
    label(c, 'L ~ %.2f nH, tank Q target 15' % (lv * 1e9), x0 - 90, -135, 5)
    res['vco_nH'] = lv * 1e9
    svg(c, 'L3_inductors', figsize=(7.4, 3.6), fs=7)
    return res


# ---------------------------------------------------------------------------
# 4. SST slice device placement (one of 60)
# ---------------------------------------------------------------------------
def sst_slice():
    c = lib.new_cell('SST_SLICE')
    # NMOS fingers (1.2 um base + legs), PMOS in N-well above, poly resistors to the right
    rect(c, -1, -1, 14, 6.5, OD)                      # NMOS active
    rect(c, -1.5, 8.5, 14.5, 18, NW)                  # N-well
    rect(c, -1, 9, 14, 16, OD)                        # PMOS active
    for i in range(12):
        x = 0.4 + i * 1.1
        rect(c, x, -1.6, x + 0.03 * 10, 7.0, PO)      # NMOS fingers (drawn 0.3 wide for visibility)
        rect(c, x, 8.4, x + 0.3, 16.6, PO)            # PMOS fingers
    for i in range(13):
        x = 0.0 + i * 1.1
        rect(c, x - 0.05, 0, x + 0.25, 5.5, M1)
        rect(c, x - 0.05, 10, x + 0.25, 15.5, M1)
    rect(c, -1, 6.8, 14, 8.2, M2)                     # gate/drain strap
    # poly resistors R_P / R_N (unsilicided, RPO), 1.38 kOhm each
    for k, y in enumerate((10.5, 1.0)):
        rect(c, 18, y, 30, y + 0.8, PO)
        rect(c, 18, y + 1.6, 30, y + 2.4, PO)
        rect(c, 17.5, y - 0.4, 30.5, y + 2.8, RPO)
        rect(c, 29.4, y, 30, y + 2.4, PO)
    rect(c, 30.5, 1, 33, 15.4, M2)                    # slice output to the pad bus
    label(c, 'MN 1.2 um + 4 ZCAL legs (NMOS)', -1, -4, 0.9)
    label(c, 'MP 2.4 um + 4 ZCAL legs (PMOS, N-well)', -1, 19, 0.9)
    label(c, 'R_P 1.38k', 18, 14, 0.9)
    label(c, 'R_N 1.38k', 18, 4.5, 0.9)
    label(c, 'OUT bus', 31, 16, 0.9)
    label(c, 'RPO = silicide block (poly resistor)', 18, -4, 0.9)
    svg(c, 'L4_sst_slice', figsize=(7.0, 4.0), fs=7)


# ---------------------------------------------------------------------------
# 5. CTLE input pair: common-centroid ABBA with dummies
# ---------------------------------------------------------------------------
def ctle_pair():
    c = lib.new_cell('CTLE_PAIR_CC')
    pattern = ['D', 'A', 'B', 'B', 'A', 'A', 'B', 'B', 'A', 'D']   # one row; 2 rows mirrored
    fw, gap = 2.0, 0.6
    for row, pat in enumerate((pattern, ['D'] + [('B' if p == 'A' else 'A') for p in pattern[1:-1]] + ['D'])):
        y = row * 4.5
        rect(c, -0.6, y - 0.4, len(pat) * (fw + gap) + 0.2, y + 2.4, OD)
        for i, p in enumerate(pat):
            x = i * (fw + gap)
            rect(c, x, y - 0.8, x + fw * 0.15 + 0.3, y + 2.8, PO)
            label(c, p, x + 0.9, y + 0.8, 0.9)
    rect(c, -0.6, 2.8, 26, 3.6, M2)
    svg(c, 'L5_ctle_pair', figsize=(7.0, 2.8), fs=7,
        notes='A = M1 (VINP), B = M2 (VINN), D = dummy. Two mirrored rows give a common centroid; each letter = 4 fingers x 2 um, so 8 x 8 um = 64 um per device.')


if __name__ == '__main__':
    W = macro()
    lane()
    res = inductors()
    sst_slice()
    ctle_pair()
    lib.write_gds(os.path.join(HERE, 'serdes_16x16G.gds'))
    print('macro width um', W, res)
