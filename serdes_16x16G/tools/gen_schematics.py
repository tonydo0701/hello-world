#!/usr/bin/env python3
"""Generate the SVG schematics for the 16 x 16 Gb/s SerDes design.

Usage:  pip install schemdraw matplotlib
        python3 tools/gen_schematics.py            # writes ../schematics/*.svg
        python3 tools/gen_schematics.py --png      # also writes PNG previews
"""
import os
import sys
import schemdraw
import schemdraw.elements as elm
import schemdraw.flow as flow
import schemdraw.logic as logic

schemdraw.use('matplotlib')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'schematics')
PNG = '--png' in sys.argv


def save(d, name):
    d.save(os.path.join(OUT, name + '.svg'))
    if PNG:
        d.save(os.path.join(OUT, name + '.png'), dpi=110)


# --------------------------------------------------------------------------
# 1. Top-level architecture
# --------------------------------------------------------------------------
def top_level():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=1)
        # Common block
        ref = flow.Box(w=2.6, h=1.0).anchor('W').at((0, 0)).label('REFCLK\n100 MHz')
        pll = flow.Box(w=3.2, h=1.6).anchor('W').at((4, 0)).label('LC-PLL\n8 GHz (N=80)\n≤ 200 fs rms')
        elm.Arrow().at(ref.E).to(pll.W)
        flow.Box(w=3.2, h=1.0).anchor('W').at((4, -2.4)).label('Bias / Z-cal\nRCAL, bandgap')
        spl = flow.Box(w=2.8, h=1.6).anchor('W').at((9, 0)).label('CML clock\nsplitter\n(center feed)')
        elm.Arrow().at(pll.E).to(spl.W)
        elm.Arrow().at(spl.N).up(1.6).label('spine →\nlanes 8..15', loc='bottom', fontsize=9)
        elm.Arrow().at(spl.S).down(1.6).label('spine →\nlanes 0..7', loc='bottom', fontsize=9)

        x0 = 16
        elm.Label().at((x0 + 8, 3.4)).label('One lane (×16 instances)', fontsize=12)
        cols = [x0, x0 + 3.6, x0 + 7.2, x0 + 10.6, x0 + 14]
        def box(col, y, w, txt):
            return flow.Box(w=w, h=1.0).anchor('W').at((cols[col], y)).label(txt)
        yt, yr, yc = 1.6, -1.2, -4.0
        t = [box(0, yt, 2.6, 'TX data\n32b @ 500 MHz'), box(1, yt, 2.6, '32:2 SER\n+ FFE taps'),
             box(2, yt, 2.4, '2:1 mux\n@ 8 GHz'), box(3, yt, 2.4, 'SST driver\n3-tap FFE'),
             box(4, yt, 1.6, 'T-coil\n+ ESD')]
        for a, b in zip(t, t[1:]):
            elm.Arrow().at(a.E).to(b.W)
        elm.Arrow().at(t[4].E).right(1.4).label('TXP/N')
        elm.Arrow().at((t[2].S[0], t[2].S[1] - 0.9)).to(t[2].S).label('CK8 (lane clk)', loc='bottom', fontsize=8)
        r = [box(0, yr, 2.6, 'RX data\n32b @ 500 MHz'), box(1, yr, 2.6, '2:32 DES'),
             box(2, yr, 2.4, '4× sampler\n+ 1-tap DFE'), box(3, yr, 2.4, '100 Ω term\nCTLE + VGA'),
             box(4, yr, 1.6, 'T-coil\n+ ESD')]
        for a, b in zip(r[1:], r):
            elm.Arrow().at(a.W).to(b.E)
        elm.Arrow().at((r[4].E[0] + 1.4, r[4].E[1])).to(r[4].E).label('RXP/N')
        c = [None, box(1, yc, 2.6, 'BB-CDR\ndigital LF'), box(2, yc, 2.4, 'PI ×2\n(CK_D, CK_E)'),
             box(3, yc, 2.4, 'ILRO\n4-phase I/Q'), box(4, yc, 2.6, 'Lane clk buf\n+ DCC')]
        elm.Arrow().at((c[4].E[0] + 1.4, c[4].E[1])).to(c[4].E).label('8 GHz\nfrom spine', loc='bottom', fontsize=8)
        elm.Arrow().at(c[4].W).to(c[3].E)
        elm.Arrow().at(c[3].W).to(c[2].E)
        elm.Arrow().at(c[1].E).to(c[2].W).label('code[6:0]', fontsize=8)
        elm.Arrow().at(r[1].S).to(c[1].N).label('D/E samples', loc='bottom', fontsize=8)
        elm.Arrow().at(c[2].N).to(r[2].S).label('I/Q clocks', loc='bottom', fontsize=8)
    save(d, '00_top_level')


# --------------------------------------------------------------------------
# 2. SST driver: one single-ended slice with pre-driver, + output network
# --------------------------------------------------------------------------
def nfet(gate_left, **kw):
    """NFET with drain on top. gate_left=True puts the gate on the left."""
    f = elm.NFet(**kw).right()
    return f.reverse() if gate_left else f


def pfet(gate_left, **kw):
    f = elm.PFet(**kw).right()
    return f.reverse() if gate_left else f


def sst_slice():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=11, unit=2.5)
        elm.Label().at((-0.2, 2.9)).label('DATA_T (from 2:1 mux)', halign='left', fontsize=9)
        b1 = logic.Not().at((0, 2)).right().label('INV1 1×', loc='bottom', fontsize=9)
        b2 = logic.Not().at(b1.out).right().label('INV2 3×', loc='bottom', fontsize=9)
        elm.Line().at(b2.out).right(0.6)
        split = d.here
        elm.Dot()
        elm.Line().up(2.5)
        bp = logic.Not().right().label('INV3P 9×\n(fast rise)', loc='top', fontsize=9)
        elm.Line().at(split).down(2.5)
        bn = logic.Not().right().label('INV3N 9×\n(fast fall)', loc='bottom', fontsize=9)
        xo = bp.out[0] + 2.0
        mp = pfet(True, bulk=True).anchor('gate').at((xo, bp.out[1])).label('MP  2.4 µm + trim 0.4·(1,2,4,8) µm\nL = 30 nm', loc='right', fontsize=9)
        elm.Line().at(bp.out).to(mp.gate)
        elm.Line().at(mp.source).up(0.4)
        elm.Vdd().label('VDDTX 0.9 V')
        mn = nfet(True, bulk=True).anchor('gate').at((xo, bn.out[1])).label('MN  1.2 µm + trim 0.2·(1,2,4,8) µm\nL = 30 nm', loc='right', fontsize=9)
        elm.Line().at(bn.out).to(mn.gate)
        elm.Line().at(mn.source).down(0.4)
        elm.Ground()
        rp = elm.Resistor().at(mp.drain).down(1.6).label('R_P 1.38 kΩ\n(poly)', loc='bottom', fontsize=9)
        mid = rp.end
        elm.Resistor().at(mn.drain).up(mn.drain[1] - mid[1] if False else (mid[1] - mn.drain[1])).label('R_N 1.38 kΩ\n(poly)', loc='bottom', fontsize=9)
        elm.Dot().at(mid)
        elm.Line().at(mid).right(3.0)
        elm.Dot(open=True).label('OUT (one of 30\nslices on TXP)', loc='right', fontsize=10)
        elm.Label().at((xo + 6.2, bp.out[1] + 2.2)).label(
            'Slice output resistance:\n'
            '  R_slice = R_on + R_poly ≈ 120 + 1380 = 1.5 kΩ\n'
            '  30 slices in parallel → 50 Ω\n'
            'R_on trimmed by ZCAL_P[3:0] / ZCAL_N[3:0]\n'
            '(shared code from replica calibration)\n'
            'INV3P/INV3N skewed so MP and MN are never\n'
            'both strongly on (limits crowbar current).', halign='left', fontsize=9)
    save(d, '01_tx_sst_slice')


def sst_array():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=2)
        taps = [('PRE   c₋₁ · d[n+1]', 'N_pre 0..6 slices'),
                ('MAIN  c₀ · d[n]', 'N_main 18..30 slices'),
                ('POST  c₊₁ · d[n−1]', 'N_post 0..9 slices')]
        outs_p, outs_n = [], []
        for i, (lab, n) in enumerate(taps):
            yy = 4 - i * 3.2
            src = flow.Box(w=3.6, h=1.0).anchor('W').at((0, yy)).label(lab)
            mx = flow.Box(w=3.0, h=1.8).anchor('W').at((5, yy)).label('tap-select\nmux (per slice)\n' + n, fontsize=9)
            elm.Arrow().at(src.E).to(mx.W)
            sp = flow.Box(w=2.2, h=0.7).anchor('W').at((10, yy + 0.55)).label('SST slices → P')
            sn = flow.Box(w=2.2, h=0.7).anchor('W').at((10, yy - 0.55)).label('SST slices → N')
            elm.Arrow().at((mx.E[0], yy + 0.55)).to(sp.W).label('D', fontsize=8)
            elm.Arrow().at((mx.E[0], yy - 0.55)).to(sn.W).label('D̄ (inverted)', loc='bottom', fontsize=8)
            outs_p.append(sp.E)
            outs_n.append(sn.E)
        xb, xc = 13.4, 14.4
        for p in outs_p:
            elm.Line().at(p).to((xb, p[1]))
            elm.Dot()
        for n in outs_n:
            elm.Line().at(n).to((xc, n[1]))
            elm.Dot()
        yp, yn = outs_p[0][1] + 1.4, outs_n[-1][1] - 1.4
        elm.Line().at((xb, outs_p[-1][1])).to((xb, yp))
        elm.Line().at((xc, outs_n[0][1])).to((xc, yn))
        for (yy, nm, up) in ((yp, 'TXP', True), (yn, 'TXN', False)):
            elm.Line().at((xb if up else xc, yy)).to((15.8, yy))
            elm.Inductor2(loops=2).right(1.3).label('L2', loc='top', fontsize=8)
            elm.Dot()
            ctap = d.here
            elm.Inductor2(loops=2).right(1.3).label('L1', loc='top', fontsize=8)
            elm.Line().right(0.6)
            elm.Dot(open=True).label(nm + ' pad', loc='right')
            elm.Capacitor().at(ctap).down(1.0).label('ESD ≈ 250 fF', loc='bottom', fontsize=8)
            elm.Ground()
        elm.Label().at((15.6, yp + 1.2)).label('bridged T-coil: L1 = L2 ≈ 0.21 nH, k ≈ 0.5, C_B ≈ 21 fF', halign='left', fontsize=8)
        elm.Label().at((0, -6.4)).label(
            'Every slice is always connected to the pad, driving either high or low → R_out = 50 Ω per side for every FFE setting.\n'
            'Normalized taps: c₋₁ = −N_pre/30, c₀ = N_main/30, c₊₁ = −N_post/30, with N_pre + N_main + N_post = 30.\n'
            'Peak (transition) swing ∝ Σ|c| = 1 ; steady-state (DC) swing ∝ c₀ + c₋₁ + c₊₁  → de-emphasis = 20·log10(Σ|c| / Σc).',
            halign='left', fontsize=9)
    save(d, '02_tx_driver_array')


def final_mux():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=2)
        de = flow.Box(w=2.6, h=1.0).anchor('W').at((0, 2.5)).label('D_EVEN\n8 Gb/s stream')
        do = flow.Box(w=2.6, h=1.0).anchor('W').at((0, -1.5)).label('D_ODD\n8 Gb/s stream')
        ff = flow.Box(w=2.4, h=1.0).anchor('W').at((3.6, -1.5)).label('Latch\n(transp. CK8=1)')
        elm.Arrow().at(do.E).to(ff.W)
        n1 = logic.Nand(inputs=2).anchor('in1').at((8.0, 2.5)).right()
        elm.Line().at(de.E).to(n1.in1)
        elm.Line().at(n1.in2).left(1.2)
        elm.Dot(open=True).label('CK8', loc='left')
        n2 = logic.Nand(inputs=2).anchor('in1').at((8.0, -1.5)).right()
        elm.Line().at(ff.E).to(n2.in1)
        elm.Line().at(n2.in2).left(1.2)
        elm.Dot(open=True).label('CK8B', loc='left')
        n3 = logic.Nand(inputs=2).anchor('in1').at((12.5, 1.0)).right()
        elm.Wire('-|').at(n1.out).to(n3.in1)
        elm.Wire('-|').at(n2.out).to(n3.in2)
        elm.Arrow().at(n3.out).right(1.5).label('DATA_T  16 Gb/s → pre-driver', loc='right')
        elm.Label().at((0, -3.6)).label(
            'OUT = D_EVEN·CK8 + D_ODD·CK8B  (NAND-NAND = AND-OR).  CK8 = 8 GHz, period 125 ps → each half period is one 62.5 ps UI.\n'
            'D_EVEN changes while CK8 = 0; the latch makes D_ODD change only while CK8 = 1 → each input is stable for its whole window.\n'
            'Duty-cycle error of CK8 maps 1:1 into even/odd UI width error → lane DCC keeps |DCD| < 0.5 ps.\n'
            'Three of these muxes per side (PRE, MAIN, POST taps). PRE/POST inputs = MAIN even/odd streams swapped and shifted by one UI.',
            halign='left', fontsize=9)
    save(d, '03_tx_final_mux')


def rx_input_network():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=2)
        for (y, nm, out) in ((3.0, 'RXP', 'VINP'), (-3.0, 'RXN', 'VINN')):
            elm.Dot(open=True).at((0, y)).label(nm + ' pad', loc='left')
            elm.Line().right(0.4)
            elm.Inductor2(loops=2).right(1.4).label('L1', loc='top' if y > 0 else 'bottom', fontsize=8)
            elm.Dot()
            e = d.here
            elm.Diode().at(e).up(1.2).reverse()
            elm.Vdd().label('VDDA', fontsize=8)
            elm.Diode().at(e).down(1.2)
            elm.Ground()
            elm.Inductor2(loops=2).at(e).right(1.4).label('L2', loc='top' if y > 0 else 'bottom', fontsize=8)
            elm.Dot()
            t = d.here
            elm.Line().at(t).right(1.0)
            elm.Dot()
            if y > 0:
                ta = d.here
            else:
                tb = d.here
            elm.Line().right(2.4)
            elm.Capacitor().right(1.6).label('C_AC 1 pF\n(bypass sw.)', loc='top' if y > 0 else 'bottom', fontsize=8)
            elm.Dot()
            g = d.here
            elm.Line().right(2.6)
            elm.Dot(open=True).label(out + ' → CTLE', loc='right')
            if y > 0:
                elm.Resistor().at(g).down(2.2).label('R_B 20 kΩ', loc='bottom', fontsize=8)
                vb1 = d.here
            else:
                elm.Resistor().at(g).up(2.2).label('R_B 20 kΩ', loc='top', fontsize=8)
                vb2 = d.here
        # termination
        elm.ResistorVar().at(ta).down(3.0).label('R_T\n50 Ω', loc='top', fontsize=8)
        elm.Dot()
        ct = d.here
        elm.ResistorVar().to(tb).label('R_T\n50 Ω', loc='top', fontsize=8)
        elm.Line().at(ct).right(1.0)
        elm.Capacitor().down(1.0).label('C_CM 2 pF', loc='bottom', fontsize=8)
        elm.Ground()
        elm.Line().at(vb1).to(vb2)
        elm.Dot().at((vb1[0], 0))
        elm.Line().at((vb1[0], 0)).right(1.4)
        elm.Dot(open=True).label('VCM_RX = 0.65 V\n(from replica bias)', loc='right', fontsize=9)
        elm.Label().at((0, -6.2)).label(
            'Bridged T-coil (L1 = L2 ≈ 0.21 nH, k ≈ 0.5, bridge C_B ≈ 21 fF not drawn): ESD diodes (~250 fF incl. pad) sit on the centre tap,\n'
            'so the pad sees a constant ≈ 50 Ω up to well beyond 8 GHz (S11 below −10 dB). Supply clamp not drawn.\n'
            'Termination: 2 × 50 Ω poly with 4-bit trim (±12 %), centre tap AC-grounded by C_CM to absorb common-mode noise.\n'
            'On-die AC coupling: C_AC with R_B gives a high-pass corner f = 1/(2π·R_B·C_AC) ≈ 8 MHz — fine for 8b/10b, 64b/66b or\n'
            'scrambled data; bypass when an external AC cap is used or the link is DC coupled (then VCM is set by the TX).',
            halign='left', fontsize=9)
    save(d, '04_rx_input_network')


def rx_ctle():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=2)
        x1, x2 = 0, 7
        m1 = nfet(True).anchor('gate').at((x1, 0)).label('M1', loc='right', fontsize=9)
        m2 = nfet(False).anchor('gate').at((x2, 0)).label('M2', loc='left', fontsize=9)
        elm.Line().at(m1.gate).left(0.8)
        elm.Dot(open=True).label('VINP', loc='left')
        elm.Line().at(m2.gate).right(0.8)
        elm.Dot(open=True).label('VINN', loc='right')
        for m, lbl, side in ((m1, 'OUTN', -1), (m2, 'OUTP', 1)):
            elm.Line().at(m.drain).up(0.4)
            elm.Dot()
            o = d.here
            elm.Resistor().up(1.4).label('R_D 150 Ω', loc='bottom' if side < 0 else 'top', fontsize=8)
            elm.Inductor2(loops=2).up(1.0).label('L_sh 1.1 nH', loc='bottom' if side < 0 else 'top', fontsize=8)
            elm.Vdd().label('VDDA 1.0 V', fontsize=8)
            elm.Line().at(o).right(1.4 * side)
            elm.Dot(open=True).label(lbl, loc='left' if side < 0 else 'right')
        elm.Line().at(m1.source).down(0.6)
        n1 = d.here
        elm.Dot()
        elm.Line().at(m2.source).down(0.6)
        n2 = d.here
        elm.Dot()
        L = n2[0] - n1[0]
        elm.Line().at(n1).right(1.2)
        elm.ResistorVar().right(L - 2.4).label('R_S 0–300 Ω (5b)', fontsize=8)
        elm.Line().to(n2)
        elm.Line().at(n1).down(1.2)
        a = d.here
        elm.Line().right(1.2)
        elm.CapacitorVar().right(L - 2.4).label('C_S 0.1–0.8 pF (4b)', loc='bottom', fontsize=8)
        elm.Line().to((n2[0], a[1]))
        elm.Line().up(1.2)
        for n in (a, (n2[0], a[1])):
            elm.SourceI().at(n).down(2.0).reverse().label('3 mA', loc='bottom', fontsize=8)
            elm.Ground()
        elm.Label().at((-2.0, -6.4)).label(
            'H(s) = (gm·R_D / (1 + gm·R_S/2)) · (1 + s·R_S·C_S) / ((1 + s·R_S·C_S/(1 + gm·R_S/2)) · (1 + s·R_D·C_L))\n'
            'zero  f_z  = 1/(2π·R_S·C_S)          ≈ 0.8–3 GHz\n'
            'pole  f_p1 = (1 + gm·R_S/2)·f_z       (degeneration pole)\n'
            'pole  f_p2 = 1/(2π·R_D·C_L), pushed to ≈ 14 GHz by L_sh\n'
            'peaking = 1 + gm·R_S/2 (gm ≈ 40 mS) → boost at 8 GHz 0 … 13 dB;  DC gain = gm·R_D/(1 + gm·R_S/2);  C_L ≈ 120 fF',
            halign='left', fontsize=9)
    save(d, '05_rx_ctle')


def clock_tree():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=9, unit=1)
        pll = flow.Box(w=2.8, h=1.2).anchor('S').at((0, 2.2)).label('LC-PLL\n8 GHz diff')
        sp = flow.Box(w=2.0, h=0.8).anchor('S').at((0, 0.0)).label('splitter')
        elm.Arrow().at(pll.S).to(sp.N)
        pitch = 2.6
        for side in (-1, 1):
            prev = sp.E if side > 0 else sp.W
            for k in range(8):
                xx = side * (2.4 + k * pitch)
                lane = 8 + k if side > 0 else 7 - k
                tap = (xx, prev[1])
                elm.Line().at(prev).to(tap)
                elm.Dot()
                if k % 2 == 1:
                    r = flow.Box(w=0.9, h=0.6).anchor('W' if side > 0 else 'E').at((xx + 0.35 * side, tap[1])).label('Rep', fontsize=7)
                    elm.Line().at(tap).to(r.W if side > 0 else r.E)
                    prev = r.E if side > 0 else r.W
                else:
                    prev = tap
                lb = flow.Box(w=1.6, h=1.2).anchor('N').at((xx, -1.4)).label('Lane %d\nbuf+DCC' % lane, fontsize=8)
                elm.Arrow().at(tap).to(lb.N)
            elm.Line().at(prev).right(1.4 * side)
            elm.Resistor().down(1.2).label('dummy', fontsize=7)
            elm.Ground()
        elm.Label().at((0, -4.2)).label(
            'Center-fed linear spine, 8 lanes per side, lane pitch ≈ 200 µm (1.6 mm per arm). "Rep" = CML repeater (shunt-peaked) every 2 lanes.\n'
            'Every lane tap is an identical CML buffer → equal loading per segment; a dummy load ends each arm so the last lane sees the same impedance.\n'
            'Routing: differential, shielded (GND–CLKP–CLKN–GND), thick top metal, Z_diff ≈ 100 Ω, ≈ 1.2 dB/mm @ 8 GHz.',
            fontsize=8)
    save(d, '06_clock_tree_spine')


def cml_buffer():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=2)
        m1 = nfet(True).at((0, 0)).anchor('gate').label('M1', loc='right', fontsize=9)
        elm.Line().at(m1.gate).left(0.8)
        elm.Dot(open=True).label('INP', loc='left')
        m2 = nfet(False).at((5, 0)).anchor('gate').label('M2', loc='left', fontsize=9)
        elm.Line().at(m2.gate).right(0.8)
        elm.Dot(open=True).label('INN', loc='right')
        for m, lab, dx in ((m1, 'OUTN', -1.2), (m2, 'OUTP', 1.2)):
            elm.Line().at(m.drain).up(0.3)
            elm.Dot()
            o = d.here
            elm.Resistor().up(1.4).label('R_L 200 Ω', loc='bottom' if dx < 0 else 'top', fontsize=8)
            elm.Inductor2(loops=2).up(1.0).label('L 0.8 nH', loc='bottom' if dx < 0 else 'top', fontsize=8)
            elm.Vdd().label('VDDCK 0.9 V', fontsize=8)
            elm.Line().at(o).right(dx)
            elm.Dot(open=True).label(lab, loc='left' if dx < 0 else 'right')
        elm.Line().at(m1.source).down(0.5)
        s = d.here
        elm.Line().to((m2.source[0], s[1]))
        elm.Line().to(m2.source)
        mid = ((m1.source[0] + m2.source[0]) / 2, s[1])
        elm.Dot().at(mid)
        mt = nfet(True).anchor('drain').at(mid).label('MT', loc='right', fontsize=9)
        elm.Line().at(mt.gate).left(0.6)
        elm.Dot(open=True).label('VBN', loc='left')
        elm.Line().at(mt.source).down(0.3)
        elm.Ground()
        elm.Label().at((-2.0, -4.6)).label(
            'I_tail = 2 mA → swing = 2 mA·200 Ω = 400 mV single-ended (0.8 Vppd).\n'
            'Shunt peaking: m = R²C_L/L ≈ 2.4 (C_L ≈ 50 fF) → ~1.7× bandwidth vs. plain RC load.\n'
            'Tail MT sized for V_DS,sat ≈ 0.15 V; VBN from a constant-gm replica.',
            halign='left', fontsize=9)
    save(d, '07_cml_clock_buffer')


def ilro():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=1)
        inj = flow.Box(w=2.8, h=1.0).anchor('E').at((-1.6, 0)).label('8 GHz from\nlane buffer')
        s1 = flow.Box(w=3.2, h=1.6).anchor('W').at((0, 0)).label('Delay cell 1\nCML + injection\npair M_inj')
        s2 = flow.Box(w=3.2, h=1.6).anchor('W').at((5.2, 0)).label('Delay cell 2\nCML')
        elm.Arrow().at(inj.E).to(s1.W).label('I_inj', fontsize=8)
        elm.Arrow().at(s1.E).to(s2.W)
        elm.Dot().at(((s1.E[0] + s2.W[0]) / 2, 0))
        elm.Line().at(((s1.E[0] + s2.W[0]) / 2, 0)).up(1.8)
        elm.Arrow().right(6.5).label('CK_I  (0° / 180°)', loc='right', fontsize=9)
        elm.Line().at(s2.E).right(1.2)
        elm.Dot()
        o2 = d.here
        elm.Arrow().right(2.0).label('CK_Q  (90° / 270°)', loc='right', fontsize=9)
        elm.Wire('n', k=-1.6, arrow='->').at(o2).to(s1.S).label('feedback with P/N swap (the 180° inversion)', loc='bottom', fontsize=8)
        elm.Label().at((-4.4, -3.6)).label(
            '2-stage differential ring: each stage contributes 90° → free-running f0 ≈ 8 GHz, outputs in quadrature.\n'
            'Injection pulls the ring onto the clean spine clock; lock range ≈ (f0/2Q)·(I_inj/I_osc) ≈ ±600 MHz here.\n'
            'Static phase offset Δφ ≈ asin((f_inj − f0)/f_lock) → a replica-ring FLL trims the stage current so f0 ≈ f_inj,\n'
            'which keeps the I/Q error < 1° and makes both outputs equally delayed. Inside the lock bandwidth the ring\n'
            'tracks the injected (PLL) phase noise; outside it the ring’s own noise dominates (it filters spine-added noise).',
            halign='left', fontsize=9)
    save(d, '08_ilro_quadrature')


def phase_interp():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=2)
        names = [('I', 'CK_I+', 'CK_I−', 'I₀·w_I'), ('Q', 'CK_Q+', 'CK_Q−', 'I₀·w_Q')]
        outs = []
        for i, (nm, p, n, w) in enumerate(names):
            xa = i * 8.5
            ma = nfet(True).anchor('gate').at((xa, 0)).label('Ma' + nm, loc='right', fontsize=9)
            elm.Line().at(ma.gate).left(0.6)
            elm.Dot(open=True).label(p, loc='left')
            mb = nfet(False).anchor('gate').at((xa + 4.5, 0)).label('Mb' + nm, loc='left', fontsize=9)
            elm.Line().at(mb.gate).right(0.6)
            elm.Dot(open=True).label(n, loc='right')
            elm.Line().at(ma.source).down(0.4)
            sa = d.here
            elm.Line().to((mb.source[0], sa[1]))
            elm.Line().to(mb.source)
            mid = ((ma.source[0] + mb.source[0]) / 2, sa[1])
            elm.Dot().at(mid)
            elm.SourceI().at(mid).down(1.6).reverse().label(w + '\n(32-unit DAC)', loc='bottom', fontsize=8)
            elm.Ground()
            outs.append((ma.drain, mb.drain))
        y1, y2 = 2.4, 3.2
        for (da, db) in outs:
            elm.Line().at(da).toy(y1)
            elm.Dot()
            elm.Line().at(db).toy(y2)
            elm.Dot()
        elm.Line().at((outs[0][0][0], y1)).to((outs[1][0][0], y1))
        elm.Line().at((outs[0][1][0], y2)).to((outs[1][1][0], y2))
        elm.Line().at((outs[0][0][0], y1)).left(1.6)
        elm.Dot(open=True).label('OUTN', loc='left')
        elm.Line().at((outs[1][1][0], y2)).right(1.6)
        elm.Dot(open=True).label('OUTP', loc='right')
        elm.Label().at((outs[0][0][0], y2 + 0.8)).label(
            'OUTP/OUTN each loaded by R_L = 250 Ω to VDD and C_L (slew control) — the two pairs share the load (current summing).',
            halign='left', fontsize=9)
        elm.Label().at((-1.5, -4.6)).label(
            'w_I + w_Q = 1 (constant total current → constant amplitude and common mode).  k = 0…31 within a quadrant: w_Q = k/32.\n'
            'Quadrant logic swaps CK_I± / CK_Q± polarity → 4 × 32 = 128 codes over the 125 ps clock period = 0.98 ps/step (1/64 UI).\n'
            'Output phase θ = atan(w_Q / w_I) for sinusoidal inputs, ≈ 90°·k/32 after DAC pre-distortion; C_L slows the edges so the\n'
            'input rise time ≈ the 31 ps quadrant spacing; DNL ≤ 0.5 LSB, INL ≤ 1.5 ps after arctan-compensated DAC weights.',
            halign='left', fontsize=9)
    save(d, '09_phase_interpolator')


def lc_vco():
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10, unit=2)
        xl, xr, yo = 0, 6, 3
        elm.Vdd().at((3, 6.6)).label('VDDVCO 0.9 V (LDO)')
        elm.Line().at((3, 6.6)).down(0.4)
        top = d.here
        elm.Dot()
        elm.Line().at(top).to((xl, top[1]))
        elm.Inductor2(loops=3).down(top[1] - yo).label('L/2', loc='bottom', fontsize=9)
        elm.Line().at(top).to((xr, top[1]))
        elm.Inductor2(loops=3).down(top[1] - yo).label('L/2', loc='top', fontsize=9)
        elm.Label().at((3, 5.6)).label('centre-tapped\nL = 0.45 nH, Q ≈ 15', fontsize=8)
        # tank nodes
        elm.Dot().at((xl, yo))
        elm.Dot().at((xr, yo))
        elm.Line().at((xl, yo)).left(1.4)
        elm.Dot(open=True).label('VCOP', loc='left')
        elm.Line().at((xr, yo)).right(1.4)
        elm.Dot(open=True).label('VCON', loc='right')
        # varactors
        elm.Line().at((xl, yo)).right(0.8)
        elm.Varactor().right(1.4).label('C_var', fontsize=8)
        elm.Dot()
        vt = d.here
        elm.Varactor().right(1.4).reverse()
        elm.Line().to((xr, yo))
        elm.Line().at(vt).up(0.8)
        elm.Dot(open=True).label('VTUNE', loc='top', fontsize=9)
        # cap bank
        cb = flow.Box(w=2.6, h=0.8).anchor('N').at((3, yo - 0.5)).label('5b switched-MIM\ncap bank', fontsize=8)
        elm.Line().at(cb.W).to((xl, cb.W[1]))
        elm.Line().at(cb.E).to((xr, cb.E[1]))
        # cross-coupled pair
        yd = yo - 3.0
        elm.Line().at((xl, yo)).to((xl, yd))
        elm.Line().at((xr, yo)).to((xr, yd))
        m1 = nfet(False).anchor('drain').at((xl, yd)).label('M1', loc='left', fontsize=9)
        m2 = nfet(True).anchor('drain').at((xr, yd)).label('M2', loc='right', fontsize=9)
        # cross connection gate1 <- drain2, gate2 <- drain1
        elm.Line().at(m1.gate).right(0.6)
        g1 = d.here
        elm.Line().at(m2.gate).left(0.6)
        g2 = d.here
        elm.Line().at(g1).to((g1[0], yd + 0.6))
        elm.Line().to((xr, yd + 0.6 + 0.0))
        elm.Dot().at((xr, yd + 0.6))
        elm.Line().at(g2).to((g2[0], yd + 1.1))
        elm.Line().to((xl, yd + 1.1))
        elm.Dot().at((xl, yd + 1.1))
        elm.Line().at(m1.source).down(0.4)
        s1 = d.here
        elm.Line().to((m2.source[0], s1[1]))
        elm.Line().to(m2.source)
        elm.Dot().at((3, s1[1]))
        elm.SourceI().at((3, s1[1])).down(1.6).reverse().label('I_VCO 6 mA\n(+ RC noise filter)', loc='bottom', fontsize=8)
        elm.Ground()
        elm.Label().at((-2, -5.2)).label(
            'f0 = 1/(2π·√(L·C_tot)),  C_tot ≈ 0.88 pF → 8.0 GHz.  Tuning: cap bank 7.2–8.8 GHz coarse, varactor ≈ −500 MHz/V fine (simulated).\n'
            'Start-up: gm(M1,M2)/2 > 1/R_p (R_p = Q·ω·L ≈ 340 Ω) — designed with 3× margin.  Phase noise target: ≤ −112 dBc/Hz @ 1 MHz.',
            halign='left', fontsize=9)
    save(d, '10_lc_vco')


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for f in (top_level, sst_slice, sst_array, final_mux, rx_input_network,
              rx_ctle, clock_tree, cml_buffer, ilro, phase_interp, lc_vco):
        f()
        print('wrote', f.__name__)
