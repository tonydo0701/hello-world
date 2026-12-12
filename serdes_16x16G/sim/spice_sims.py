#!/usr/bin/env python3
"""Transistor-level (ngspice) testbenches for the 16 x 16 Gb/s SerDes blocks.

Each function writes a deck to sim/decks/, runs `ngspice -b`, and plots into sim/out/.
Results are summarised in sim/out/spice_results.json for the report.

IMPORTANT: devices use the placeholder square-law models in netlists/models_placeholder.inc
(no foundry PDK was available). Waveforms show circuit behaviour and topology checks,
not sign-off performance.

    python3 sim/spice_sims.py            # runs everything (~1-3 min)
"""
import json
import os
import subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
DECKS = os.path.join(HERE, 'decks')
OUT = os.path.join(HERE, 'out')
NET = os.path.abspath(os.path.join(HERE, '..', 'netlists'))
os.makedirs(DECKS, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
RES = {}

BLUE, BLUE2, ORANGE, GRAY = '#2370cd', '#84b9f3', '#e07b1f', '#888888'
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.6})

UI = 62.5e-12


def savefig(fig, name):
    fig.savefig(os.path.join(OUT, name + '.svg'), dpi=220)
    if os.environ.get('PREVIEW'):           # optional PNG previews for quick review
        fig.savefig(os.path.join(os.environ['PREVIEW'], name + '.png'), dpi=100)


def run(name, deck):
    path = os.path.join(DECKS, name + '.sp')
    deck = deck.replace('@NET@', '../../netlists')
    with open(path, 'w') as f:
        f.write(deck)
    r = subprocess.run(['ngspice', '-b', name + '.sp'], cwd=DECKS, capture_output=True, text=True, timeout=900)
    log = r.stdout + r.stderr
    with open(os.path.join(DECKS, name + '.log'), 'w') as f:
        f.write(log)
    if r.returncode != 0 or 'error' in log.lower() and 'no error' not in log.lower():
        bad = [l for l in log.splitlines() if 'error' in l.lower()]
        if bad:
            print('  !! ngspice reported:', bad[:5])
    return log


def load(name):
    """wrdata output: x y x y ... -> (x, [y...])"""
    d = np.loadtxt(os.path.join(OUT, name + '.dat'))
    return d[:, 0], [d[:, i] for i in range(1, d.shape[1], 2)]


def loadc(name):
    """wrdata of complex AC vectors: x re im x re im ..."""
    d = np.loadtxt(os.path.join(OUT, name + '.dat'))
    f = d[:, 0]
    ys = [d[:, i] + 1j * d[:, i + 1] for i in range(1, d.shape[1], 3)]
    return f, ys


def prbs7(n):
    s = [1] * 7
    out = []
    for _ in range(n):
        b = s[6] ^ s[5]
        out.append(s[6])
        s = [b] + s[:6]
    return np.array(out)


def pwl(bits, t_ui, v0, v1, tr, delay=0.0):
    pts = []
    prev = bits[0]
    pts.append((0, v1 if prev else v0))
    for i, b in enumerate(bits):
        t = delay + i * t_ui
        if b != prev:
            pts.append((t, v1 if prev else v0))
            pts.append((t + tr, v1 if b else v0))
            prev = b
    pts.append((delay + len(bits) * t_ui, v1 if prev else v0))
    return 'PWL(' + ' '.join('%.4e %.4f' % p for p in pts) + ')'


def crossings(t, v, level=0.0, rising=True):
    s = np.sign(v - level)
    idx = np.where((s[:-1] < 0) & (s[1:] > 0))[0] if rising else np.where((s[:-1] > 0) & (s[1:] < 0))[0]
    return np.array([t[i] + (level - v[i]) * (t[i + 1] - t[i]) / (v[i + 1] - v[i]) for i in idx])


def eye(ax, t, v, t0, period=2 * UI, color=BLUE, label=None):
    t = np.asarray(t)
    m = t > t0
    tt = (t[m] - t0) % period
    order = np.argsort(t[m])
    tt, vv = tt[order], np.asarray(v)[m][order]
    breaks = np.where(np.diff(tt) < 0)[0] + 1
    for seg_t, seg_v in zip(np.split(tt, breaks), np.split(vv, breaks)):
        ax.plot(seg_t * 1e12, seg_v * 1e3, color=color, lw=0.5, alpha=0.5, rasterized=True)
    ax.set_xlabel('time (ps)')
    ax.set_ylabel('mV (differential)')
    if label:
        ax.set_title(label, fontsize=9)


# ---------------------------------------------------------------------------
# 1. RX: input network S11 (with / without T-coil) and CTLE AC response
# ---------------------------------------------------------------------------
def rx_ac():
    print('rx_ac')
    deck = f'''* RX input network S11 + CTLE/VGA AC response
.include @NET@/models_placeholder.inc
.include @NET@/rx_afe.sp
vdda vdda 0 1.0
vcm vcm 0 0.65
iref vdda vbn 3m
mref vbn vbn 0 0 nch w=60u l=0.1u
irefv vdda vbnv 2m
mrefv vbnv vbnv 0 0 nch w=40u l=0.1u
* ---- port A: input network WITH T-coil, loaded by one CTLE (pad + bump 130 fF per side)
vsp sp 0 dc 0 ac 1
vsn sn 0 dc 0 ac -1
rsp sp padp 50
rsn sn padn 50
cpadp padp 0 130f
cpadn padn 0 130f
xin padp padn ap an vcm vdda 0 rx_input
xca ap an cap can vdda 0 vbn ctle rs=150 cs=0.4p
* ---- port B: same network with the T-coil removed (inductors ~ 0, no bridge cap)
vqp qp 0 dc 0 ac 1
vqn qn 0 dc 0 ac -1
rqp qp padq 50
rqn qn padqn 50
cqp padq 0 130f
cqn padqn 0 130f
xpl padq padqn bp bn vcm vdda 0 rx_input lt=1p cb=0.001f
xcb bp bn cbp cbn vdda 0 vbn ctle rs=150 cs=0.4p
* ---- CTLE codes, driven directly (ideal differential source at the CTLE gates)
vgp vinp vcm dc 0 ac 0.5
vgn vinn vcm dc 0 ac -0.5
xct1 vinp vinn o1p o1n vdda 0 vbn ctle rs=0.001 cs=0.4p
xct2 vinp vinn o2p o2n vdda 0 vbn ctle rs=75 cs=0.4p
xct3 vinp vinn o3p o3n vdda 0 vbn ctle rs=150 cs=0.4p
xct4 vinp vinn o4p o4n vdda 0 vbn ctle rs=225 cs=0.4p
xct5 vinp vinn o5p o5n vdda 0 vbn ctle rs=300 cs=0.4p
xvg o5p o5n gp gn vdda 0 vbnv vga
cg1 gp 0 40f
cg2 gn 0 40f
cl1 o1p 0 80f
cl2 o1n 0 80f
cl3 o2p 0 80f
cl4 o2n 0 80f
cl5 o3p 0 80f
cl6 o3n 0 80f
cl7 o4p 0 80f
cl8 o4n 0 80f
.control
op
print v(xct3.s1) v(o3p) v(vinp) @m.xct3.m1[id] @m.xct3.mt1[id] v(vbn)
ac dec 60 100meg 40g
let s11 = v(padp)-v(padn)-1
let s11p = v(padq)-v(padqn)-1
let h1 = (v(o1p)-v(o1n))/(v(vinp)-v(vinn))
let h2 = (v(o2p)-v(o2n))/(v(vinp)-v(vinn))
let h3 = (v(o3p)-v(o3n))/(v(vinp)-v(vinn))
let h4 = (v(o4p)-v(o4n))/(v(vinp)-v(vinn))
let h5 = (v(o5p)-v(o5n))/(v(vinp)-v(vinn))
let hv = (v(gp)-v(gn))/(v(vinp)-v(vinn))
wrdata ../out/rx_ac.dat s11 s11p h1 h2 h3 h4 h5 hv
.endc
.end
'''
    log = run('rx_ac', deck)
    op = [l for l in log.splitlines() if '=' in l and ('v(' in l or '@m' in l)]
    f, ys = loadc('rx_ac')
    s11, s11p, hs, hv = ys[0], ys[1], ys[2:7], ys[7]
    rs = [0, 75, 150, 225, 300]
    i8 = np.argmin(abs(f - 8e9))
    RES['rx_ac'] = {
        'op': op,
        's11_8g_tcoil_db': float(20 * np.log10(abs(s11[i8]))),
        's11_8g_plain_db': float(20 * np.log10(abs(s11p[i8]))),
        'ctle': [{'rs': r, 'dc_db': float(20 * np.log10(abs(h[0]))), 'g8_db': float(20 * np.log10(abs(h[i8]))),
                  'boost_db': float(20 * np.log10(abs(h[i8]) / abs(h[0])))} for r, h in zip(rs, hs)],
        'ctle_vga_boost_db': float(20 * np.log10(abs(hv[i8]) / abs(hv[0]))),
    }
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.semilogx(f / 1e9, 20 * np.log10(abs(s11)), color=BLUE, lw=2, label='with T-coil')
    ax.semilogx(f / 1e9, 20 * np.log10(abs(s11p)), color=ORANGE, lw=2, ls='--', label='same network, T-coil removed')
    ax.axhline(-10, color=GRAY, lw=1, ls=':')
    ax.axvline(8, color=GRAY, lw=1, ls='--')
    ax.set_xlim(0.1, 40)
    ax.set_ylim(-40, 0)
    ax.set_xlabel('frequency (GHz)')
    ax.set_ylabel('S11 differential (dB)')
    ax.set_title('RX input return loss (pad+bump 130 fF, ESD diodes, 100 Ω term, CTLE load)')
    ax.legend(frameon=False)
    fig.tight_layout()
    savefig(fig, 'rx_s11')
    plt.close(fig)

    cols = ['#84b9f3', '#519ced', '#257de0', '#1b64be', '#0f4a96']
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    for r, h, c in zip(rs, hs, cols):
        ax.semilogx(f / 1e9, 20 * np.log10(abs(h)), color=c, lw=2, label='R_S = %d Ω' % r)
    ax.semilogx(f / 1e9, 20 * np.log10(abs(hv)), color=ORANGE, lw=1.5, ls='--', label='CTLE(300 Ω) + VGA')
    ax.axvline(8, color=GRAY, lw=1, ls='--')
    ax.set_xlim(0.1, 40)
    ax.set_xlabel('frequency (GHz)')
    ax.set_ylabel('gain (dB)')
    ax.set_title('CTLE transistor-level AC response (C_S = 0.4 pF)')
    ax.legend(frameon=False, fontsize=8, loc='upper left', bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    savefig(fig, 'rx_ctle_ac')
    plt.close(fig)


# ---------------------------------------------------------------------------
# 2. TX: impedance-calibration sweep (R_out vs ZCAL code)
# ---------------------------------------------------------------------------
def tx_zcal():
    print('tx_zcal')
    lines = []
    for k in range(16):
        zn = ['vdd' if (k >> b) & 1 else '0' for b in range(4)]
        zp = ['0' if (k >> b) & 1 else 'vdd' for b in range(4)]
        z = ' '.join(zp + zn)
        lines.append(f'xdn{k} 0   pdn{k} vddtx vdd 0 {z} sst_unit mult=30\nvdn{k} pdn{k} 0 0.225')
        lines.append(f'xup{k} vdd pup{k} vddtx vdd 0 {z} sst_unit mult=30\nvup{k} pup{k} 0 0.675')
    deck = '''* SST driver output resistance vs ZCAL code (30 slices per side)
.include @NET@/models_placeholder.inc
.include @NET@/tx_driver.sp
vddtx vddtx 0 0.9
vdd vdd 0 0.9
''' + '\n'.join(lines) + '''
.control
op
''' + '\n'.join(f'print i(vdn{k}) i(vup{k})' for k in range(16)) + '''
.endc
.end
'''
    log = run('tx_zcal', deck)
    vals = {}
    for l in log.splitlines():
        l = l.strip()
        if l.startswith('i(v'):
            nm, v = l.split('=')
            vals[nm.strip()] = float(v)
    rdn = [0.225 / abs(vals['i(vdn%d)' % k]) for k in range(16)]
    rup = [(0.9 - 0.675) / abs(vals['i(vup%d)' % k]) for k in range(16)]
    kn = int(np.argmin(abs(np.array(rdn) - 50)))
    kp = int(np.argmin(abs(np.array(rup) - 50)))
    RES['tx_zcal'] = {'rdn': rdn, 'rup': rup, 'code_n': kn, 'code_p': kp, 'r_n': rdn[kn], 'r_p': rup[kp]}
    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    ax.plot(range(16), rdn, 'o-', color=BLUE, lw=2, ms=4, label='pull-down (ZCAL_N)')
    ax.plot(range(16), rup, 's-', color=ORANGE, lw=2, ms=4, label='pull-up (ZCAL_P)')
    ax.axhspan(47.5, 52.5, color='#efefef')
    ax.axhline(50, color=GRAY, lw=1, ls='--')
    ax.set_xlabel('ZCAL code')
    ax.set_ylabel('R_out per side (Ω)')
    ax.set_title('TX output resistance vs calibration code (pad at 0.225 V / 0.675 V)')
    ax.legend(frameon=False)
    fig.tight_layout()
    savefig(fig, 'tx_zcal')
    plt.close(fig)
    return kn, kp


# ---------------------------------------------------------------------------
# 3. TX: driver transient eye, presets P0 and P3
# ---------------------------------------------------------------------------
def tx_tran(kn, kp):
    print('tx_tran')
    zn = ['vdd' if (kn >> b) & 1 else '0' for b in range(4)]
    zp = ['0' if (kp >> b) & 1 else 'vdd' for b in range(4)]
    z = ' '.join(zp + zn)
    bits = np.tile(prbs7(127), 2)
    n = len(bits)
    d = bits
    dpre = 1 - np.roll(d, -1)   # inverted d[n+1]
    dpost = 1 - np.roll(d, 1)   # inverted d[n-1]
    tr = 12e-12
    src = lambda b: pwl(b, UI, 0.0, 0.9, tr, delay=100e-12)
    srcb = lambda b: pwl(1 - b, UI, 0.0, 0.9, tr, delay=100e-12)
    results = {}
    for preset, (pre, post) in (('P0', (d, d)), ('P3', (dpre, dpost))):
        deck = f'''* TX SST driver transient, preset {preset}, PRBS7 @ 16 Gb/s
.include @NET@/models_placeholder.inc
.include @NET@/tx_driver.sp
vddtx vddtx 0 0.9
vdd vdd 0 0.9
vpre  dpre  0 {src(pre)}
vmain dmain 0 {src(d)}
vpost dpost 0 {src(post)}
vpreb  dpreb  0 {srcb(pre)}
vmainb dmainb 0 {srcb(d)}
vpostb dpostb 0 {srcb(post)}
xp dpre  dmain  dpost  txp vddtx vdd 0 {z} tx_side
xn dpreb dmainb dpostb txn vddtx vdd 0 {z} tx_side
* far-end: ideal 100 ohm differential termination, AC-grounded centre tap
rtp txp ct 50
rtn txn ct 50
cct ct 0 5p
.tran 0.5p {n * UI + 150e-12:.4e}
.control
run
let vd = v(txp)-v(txn)
let itx = -i(vddtx)
wrdata ../out/tx_{preset}.dat vd itx
.endc
.end
'''
        run('tx_' + preset, deck)
        t, (vd, itx) = load('tx_' + preset)
        m = t > 100e-12 + 20 * UI
        results[preset] = (t, vd, itx)
        RES.setdefault('tx_tran', {})[preset] = {
            'vppd_max_mV': float((vd[m].max() - vd[m].min()) * 1e3),
            'i_avg_mA': float(np.mean(itx[m]) * 1e3)}
    # rise time (20-80 %) from the P0 waveform
    t, vd, _ = results['P0']
    hi, lo = np.percentile(vd, 95), np.percentile(vd, 5)
    a, b = lo + 0.2 * (hi - lo), lo + 0.8 * (hi - lo)
    c20, c80 = crossings(t, vd, a), crossings(t, vd, b)
    rts = [x2 - x1 for x1 in c20 for x2 in c80 if 0 < x2 - x1 < 40e-12]
    RES['tx_tran']['P0']['t20_80_ps'] = float(np.median(rts) * 1e12) if rts else None

    fig, axs = plt.subplots(1, 2, figsize=(7.0, 2.8), sharey=True)
    for ax, p in zip(axs, ('P0', 'P3')):
        t, vd, _ = results[p]
        eye(ax, t, vd, 100e-12 + 20 * UI + 0.5 * UI, color=BLUE,
            label='%s: %s' % (p, 'no FFE' if p == 'P0' else 'c = −0.10 / 0.73 / −0.17'))
    axs[1].set_ylabel('')
    fig.suptitle('TX output eye at an ideal 100 Ω load (transistor-level, 2-UI window)', fontsize=10)
    fig.tight_layout()
    savefig(fig, 'tx_eye')
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.0, 2.4))
    for p, c in (('P0', BLUE2), ('P3', BLUE)):
        t, vd, _ = results[p]
        m = (t > 100e-12 + 30 * UI) & (t < 100e-12 + 62 * UI)
        ax.plot(t[m] * 1e9, vd[m] * 1e3, color=c, lw=1.4, label=p)
    ax.set_xlabel('time (ns)')
    ax.set_ylabel('mV diff')
    ax.set_title('TX output waveform, PRBS7 segment (P3 shows the de-emphasized steady level)')
    ax.legend(frameon=False, ncol=2)
    fig.tight_layout()
    savefig(fig, 'tx_wave')
    plt.close(fig)


# ---------------------------------------------------------------------------
# 4. TX: half-rate 2:1 final mux
# ---------------------------------------------------------------------------
def tx_mux():
    print('tx_mux')
    bits = prbs7(64)
    ev, od = bits[0::2], bits[1::2]
    T = 2 * UI
    # CK8 is high in [T/2, T] of each period: EVEN changes at 5 ps (CK=0, not selected),
    # ODD changes at T/2 + 5 ps (CK=1, not selected)
    deck = f'''* half-rate 2:1 mux, 8 GHz clock
.include @NET@/models_placeholder.inc
.include @NET@/tx_driver.sp
vdd vdd 0 0.9
vck  ck  0 PULSE(0 0.9 {T/2:.4e} 8p 8p {T/2-8e-12:.4e} {T:.4e})
vckb ckb 0 PULSE(0.9 0 {T/2:.4e} 8p 8p {T/2-8e-12:.4e} {T:.4e})
ve even 0 {pwl(ev, T, 0, 0.9, 8e-12, delay=5e-12)}
vo odd  0 {pwl(od, T, 0, 0.9, 8e-12, delay=T/2 + 5e-12)}
xm even odd ck ckb out vdd 0 mux21
cl out 0 8f
.tran 0.2p {len(ev) * T:.4e}
.control
run
wrdata ../out/tx_mux.dat v(ck) v(even) v(odd) v(out)
.endc
.end
'''
    run('tx_mux', deck)
    t, (ck, e, o, out) = load('tx_mux')
    # check: OUT carries ev0, od0, ev1, od1, ... (sample 3/4 into each UI)
    errs = 0
    for k in range(2, len(ev) - 1):
        for b, ts in ((ev[k], T / 2 + k * T + 0.75 * UI), (od[k], T + k * T + 0.75 * UI)):
            errs += int((np.interp(ts, t, out) > 0.45) != bool(b))
    RES['tx_mux'] = {'bits_checked': 2 * (len(ev) - 3), 'bit_errors': errs}
    m = (t > 4 * T) & (t < 14 * T)
    fig, axs = plt.subplots(4, 1, figsize=(7.0, 3.8), sharex=True)
    for ax, y, nm, c in zip(axs, (ck, e, o, out), ('CK8', 'D_EVEN', 'D_ODD', 'OUT 16 Gb/s'), (GRAY, BLUE2, BLUE2, BLUE)):
        ax.plot(t[m] * 1e9, y[m], color=c, lw=1.3)
        ax.set_ylabel(nm, rotation=0, ha='right', va='center', fontsize=8)
        ax.set_yticks([])
    axs[-1].set_xlabel('time (ns)')
    axs[0].set_title('Half-rate final mux: OUT = D_EVEN·CK8 + D_ODD·CK8B (transistor-level)')
    fig.tight_layout()
    savefig(fig, 'tx_mux')
    plt.close(fig)


# ---------------------------------------------------------------------------
# 5. Clock: CML repeater chain at 8 GHz, with / without shunt peaking
# ---------------------------------------------------------------------------
def cml_chain():
    print('cml_chain')
    deck = '''* 3-stage CML repeater chain at 8 GHz, shunt-peaked vs plain RC load
.include @NET@/models_placeholder.inc
.include @NET@/clocking.sp
.subckt cml_plain inp inn outp outn vdd vss vbn
m1 outn inp s vss nch_lvt w=8u l=30n
m2 outp inn s vss nch_lvt w=8u l=30n
rl1 vdd outn 200
rl2 vdd outp 200
mt s vbn vss vss nch w=10u l=0.1u
.ends
.subckt wire a b
* 400 um of shielded line ~ R 20 ohm, C 80 fF (pi model)
c1 a 0 40f
r1 a b 20
c2 b 0 40f
.ends
vdd vdd 0 0.9
iref vdd vbn 2m
mref vbn vbn 0 0 nch w=10u l=0.1u
vip ip 0 SIN(0.7 0.2 8g)
vin in 0 SIN(0.7 -0.2 8g)
x1 ip in a1p a1n vdd 0 vbn cml_buf
xw1 a1p b1p wire
xw2 a1n b1n wire
x2 b1p b1n a2p a2n vdd 0 vbn cml_buf
xw3 a2p b2p wire
xw4 a2n b2n wire
x3 b2p b2n a3p a3n vdd 0 vbn cml_buf
c3p a3p 0 40f
c3n a3n 0 40f
xq1 ip in q1p q1n vdd 0 vbn cml_plain
xw5 q1p r1p wire
xw6 q1n r1n wire
xq2 r1p r1n q2p q2n vdd 0 vbn cml_plain
xw7 q2p r2p wire
xw8 q2n r2n wire
xq3 r2p r2n q3p q3n vdd 0 vbn cml_plain
c4p q3p 0 40f
c4n q3n 0 40f
.tran 0.2p 2n
.control
run
let vi = v(ip)-v(in)
let vpk = v(a3p)-v(a3n)
let vpl = v(q3p)-v(q3n)
let idd = 0-i(vdd)
wrdata ../out/cml.dat vi vpk vpl idd
.endc
.end
'''
    run('cml', deck)
    t, (vi, vpk, vpl, idd) = load('cml')
    m = t > 1.2e-9
    sw = lambda v: float((v[m].max() - v[m].min()) * 1e3)
    slope = lambda v: float(np.max(np.abs(np.diff(v[m]) / np.diff(t[m]))) * 1e-9 * 1e3)  # mV/ps
    RES['cml'] = {'swing_peaked_mVppd': sw(vpk), 'swing_plain_mVppd': sw(vpl),
                  'slew_peaked_mV_per_ps': slope(vpk), 'slew_plain_mV_per_ps': slope(vpl),
                  'i_total_mA': float(np.mean(idd[m]) * 1e3)}
    fig, ax = plt.subplots(figsize=(7.0, 2.6))
    m2 = (t > 1.2e-9) & (t < 1.7e-9)
    ax.plot(t[m2] * 1e12, vi[m2] * 1e3, color=GRAY, lw=1, label='input (400 mVppd sine)')
    ax.plot(t[m2] * 1e12, vpk[m2] * 1e3, color=BLUE, lw=2, label='after 3 shunt-peaked stages')
    ax.plot(t[m2] * 1e12, vpl[m2] * 1e3, color=ORANGE, lw=1.6, ls='--', label='after 3 plain RC stages')
    ax.set_xlabel('time (ps)')
    ax.set_ylabel('mV diff')
    ax.set_title('Clock spine: 8 GHz through 3 repeaters + 400 µm wire segments')
    ax.legend(frameon=False, fontsize=8, loc='upper left', bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    savefig(fig, 'cml_chain')
    plt.close(fig)


# ---------------------------------------------------------------------------
# 6. Clock: LC-VCO start-up and tuning curves
# ---------------------------------------------------------------------------
def vco():
    print('vco')
    runs = []
    for cb in (0.75e-12, 0.60e-12, 0.45e-12):
        for vt in (0.0, 0.3, 0.6, 0.9):
            runs.append((cb, vt))
    blocks = []
    for i, (cb, vt) in enumerate(runs):
        blocks.append(f'''vt{i} vtune{i} 0 {vt}
x{i} p{i} n{i} vtune{i} vddvco 0 vbn lc_vco cbank={cb:.3e}
ik{i} p{i} 0 PULSE(0 100u 10p 5p 5p 20p 1)''')
    deck = '''* LC-VCO: start-up and tuning (cap-bank bands x VTUNE)
.include @NET@/models_placeholder.inc
.include @NET@/clocking.sp
vddvco vddvco 0 0.9
iref vddvco vbn 6m
mref vbn vbn 0 0 nch w=40u l=0.1u
''' + '\n'.join(blocks) + '''
.tran 0.2p 6n
.control
run
wrdata ../out/vco.dat ''' + ' '.join(f'v(p{i})-v(n{i})' for i in range(len(runs))) + '''
.endc
.end
'''
    run('vco', deck)
    t, ys = load('vco')
    freqs = []
    for y in ys:
        m = t > 3e-9
        c = crossings(t[m], y[m])
        freqs.append(float((len(c) - 1) / (c[-1] - c[0])) if len(c) > 3 else float('nan'))
    curves = {}
    for (cb, vt), f in zip(runs, freqs):
        curves.setdefault(cb, []).append((vt, f))
    amp = float(np.max(ys[5][t > 4e-9]) - np.min(ys[5][t > 4e-9]))
    RES['vco'] = {'curves': {('%.2fp' % (k * 1e12)): v for k, v in curves.items()}, 'amp_vppd': amp}
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8))
    i = 5
    axs[0].plot(t * 1e9, ys[i] * 1e3, color=BLUE, lw=0.5)
    axs[0].set_xlabel('time (ns)')
    axs[0].set_ylabel('VCOP − VCON (mV)')
    axs[0].set_title('start-up (mid band, VTUNE = 0.3 V)', fontsize=9)
    cols = ['#84b9f3', '#257de0', '#0f4a96']
    for (cb, pts), c in zip(curves.items(), cols):
        pts = np.array(pts)
        axs[1].plot(pts[:, 0], pts[:, 1] / 1e9, 'o-', color=c, lw=2, ms=4, label='C_bank = %.2f pF' % (cb * 1e12))
    axs[1].axhline(8, color=GRAY, lw=1, ls='--')
    axs[1].set_xlabel('VTUNE (V)')
    axs[1].set_ylabel('f_osc (GHz)')
    axs[1].set_title('tuning curves (3 of 32 bands)', fontsize=9)
    axs[1].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    savefig(fig, 'vco')
    plt.close(fig)


# ---------------------------------------------------------------------------
# 7. Clock: phase interpolator transfer (phase vs code), two input edge rates
# ---------------------------------------------------------------------------
def pi_sweep():
    print('pi_sweep')
    T = 125e-12
    out = {}

    def sim(tag, tr, wq):
        blk = []
        for k, w in enumerate(wq):
            blk.append(f"""x{k} ip in qp qn op{k} on{k} vdd 0 si{k} sq{k} pi_core
ii{k} si{k} 0 {1.5e-3 * (1 - w):.6e}
iq{k} sq{k} 0 {1.5e-3 * w:.6e}""")
        q = T / 4
        deck = f"""* phase interpolator: output phase vs code ({tag})
.include @NET@/models_placeholder.inc
.include @NET@/clocking.sp
vdd vdd 0 0.9
vip ip 0 PULSE(0.45 0.85 0 {tr:.3e} {tr:.3e} {T/2-tr:.4e} {T:.4e})
vin in 0 PULSE(0.85 0.45 0 {tr:.3e} {tr:.3e} {T/2-tr:.4e} {T:.4e})
vqp qp 0 PULSE(0.45 0.85 {q:.4e} {tr:.3e} {tr:.3e} {T/2-tr:.4e} {T:.4e})
vqn qn 0 PULSE(0.85 0.45 {q:.4e} {tr:.3e} {tr:.3e} {T/2-tr:.4e} {T:.4e})
""" + '\n'.join(blk) + f"""
.tran 0.05p {6*T:.4e}
.control
run
""" + '\n'.join(f'let d{k} = v(op{k})-v(on{k})' for k in range(len(wq))) + f"""
wrdata ../out/pi_{tag}.dat """ + ' '.join(f'd{k}' for k in range(len(wq))) + """
.endc
.end
"""
        run('pi_' + tag, deck)
        t, ys = load('pi_' + tag)
        m = t > 3 * T
        c0 = crossings(t[m], ys[0][m])[0]
        ph = []
        for y in ys:
            c = crossings(t[m], y[m])
            ph.append((c[c >= c0 - 1e-12][0] - c0) * 1e12)
        ph = np.array(ph)
        ideal = np.linspace(0, ph[-1], len(ph))
        inl = ph - ideal
        dnl = np.diff(ph) - ph[-1] / 32
        out[tag] = (ph, inl)
        RES.setdefault('pi', {})[tag] = {'span_ps': float(ph[-1]), 'inl_pp_ps': float(inl.max() - inl.min()),
                                         'dnl_max_lsb': float(np.max(np.abs(dnl)) / (ph[-1] / 32))}
        return ph

    wlin = np.arange(33) / 32
    sim('fast', 8e-12, wlin)
    ph = sim('slow', 31e-12, wlin)
    # pre-distorted weights: invert the measured phase(w) curve, quantised to a 128-unit DAC
    target = np.linspace(0, ph[-1], 33)
    wcomp = np.round(np.interp(target, ph, wlin) * 128) / 128
    RES['pi']['w_comp_units'] = [int(round(w * 128)) for w in wcomp]
    sim('slow_comp', 31e-12, wcomp)

    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8))
    labels = {'fast': ('input edges 8 ps, linear DAC', ORANGE), 'slow': ('input edges 31 ps, linear DAC', BLUE2),
              'slow_comp': ('31 ps, pre-distorted DAC', BLUE)}
    for tag, (ph, inl) in out.items():
        lbl, c = labels[tag]
        axs[0].plot(range(33), ph, 'o-', color=c, ms=3, lw=1.5, label=lbl)
        axs[1].plot(range(33), inl, 'o-', color=c, ms=3, lw=1.5, label=lbl)
    axs[0].set_xlabel('code k (quadrant 0)')
    axs[0].set_ylabel('output delay (ps)')
    axs[0].set_title('phase vs code', fontsize=9)
    axs[1].set_xlabel('code k')
    axs[1].set_ylabel('INL (ps)')
    axs[1].set_title('integral non-linearity', fontsize=9)
    axs[1].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    savefig(fig, 'pi')
    plt.close(fig)


if __name__ == '__main__':
    rx_ac()
    kn, kp = tx_zcal()
    tx_tran(kn, kp)
    tx_mux()
    cml_chain()
    vco()
    pi_sweep()
    with open(os.path.join(OUT, 'spice_results.json'), 'w') as f:
        json.dump(RES, f, indent=1, default=str)
    print(json.dumps(RES, indent=1, default=str)[:4000])
