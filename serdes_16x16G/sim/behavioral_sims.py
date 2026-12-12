#!/usr/bin/env python3
"""Behavioural (system-level) simulations for the 16 x 16 Gb/s SerDes.

These complement the transistor-level ngspice runs in spice_sims.py:
  1. link: TX FFE + 20 dB channel + CTLE + 1-tap DFE, eye diagrams, equalizer search
  2. PLL: loop gain, phase-noise budget, integrated jitter, lock transient
  3. CDR: bang-bang loop acquisition with +300 ppm, jitter tolerance
  4. ILRO: injection-locking (Adler) phase offset; QEC convergence
  5. DCC: duty-cycle correction loop convergence

All models are idealised (documented inline). Results -> sim/out/behav_results.json.
"""
import json
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.special import erf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
os.makedirs(OUT, exist_ok=True)
RES = {}
BLUE, BLUE2, BLUE3, ORANGE, GRAY = '#2370cd', '#84b9f3', '#0f4a96', '#e07b1f', '#888888'
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.6})
rng = np.random.default_rng(1)

UI = 62.5e-12
OS = 64                      # samples per UI
DT = UI / OS


def savefig(fig, name):
    fig.savefig(os.path.join(OUT, name + '.svg'), dpi=220)
    if os.environ.get('PREVIEW'):
        fig.savefig(os.path.join(os.environ['PREVIEW'], name + '.png'), dpi=100)
    plt.close(fig)


def prbs(order, n):
    taps = {7: (7, 6), 9: (9, 5), 15: (15, 14)}[order]
    s = [1] * order
    out = []
    for _ in range(n):
        b = s[taps[0] - 1] ^ s[taps[1] - 1]
        out.append(s[-1])
        s = [b] + s[:-1]
    return np.array(out)


# ===========================================================================
# 1. Link simulation
# ===========================================================================
FFE = {'P0': (0, 30, 0), 'P1': (0, 26, 4), 'P2': (2, 24, 4), 'P3': (3, 22, 5), 'P4': (3, 20, 7)}


def channel_H(f, loss_nyq=20.0):
    """Lossy channel: skin (sqrt f) + dielectric (f) loss, 35/65 % split at 8 GHz,
    minimum-phase (causal) response, plus TX and RX pad/package poles at 25 GHz."""
    fg = np.abs(f) / 1e9
    a = 0.35 * loss_nyq / np.sqrt(8.0)
    b = 0.65 * loss_nyq / 8.0
    mag_db = -(a * np.sqrt(fg) + b * fg)
    logmag = mag_db / 20 * np.log(10)
    # minimum phase via the real cepstrum (two-sided FFT grid)
    c = np.fft.ifft(logmag).real
    n = len(c)
    w = np.zeros(n)
    w[0] = 1
    w[1:n // 2] = 2
    if n % 2 == 0:
        w[n // 2] = 1
    hmin = np.exp(np.fft.fft(c * w))
    pole = 1 / (1 + 1j * f / 25e9) ** 2
    return hmin * pole


def ctle_H(f, rs, cs, gm=39e-3, rd=150.0, cl=120e-15, lsh=1.1e-9):
    s = 2j * np.pi * f
    zl = (rd + s * lsh) / (1 + s * rd * cl + s ** 2 * lsh * cl)
    zs = rs / (1 + s * rs * cs) if rs > 0 else 0 * s
    return gm * zl / (1 + gm * zs / 2)


def tx_wave_clean(bits, preset, swing=0.9, t2080=12e-12, rj=0.27e-12, dcd=0.25e-12):
    npre, nmain, npost = FFE[preset]
    d = 2 * bits - 1
    y = (-npre * np.roll(d, -1) + nmain * d - npost * np.roll(d, 1)) / 30 * swing / 2
    n = len(bits)
    N = n * OS
    sig = t2080 / 1.683
    w = int(6 * sig / DT) + 2
    # build derivative (sum of gaussians at edge times), then integrate (periodic)
    dv = np.zeros(N)
    for k in range(n):
        dy = y[k] - y[k - 1]
        if dy == 0:
            continue
        tk = k * UI + rj * rng.standard_normal() + (dcd if k % 2 else -dcd)
        i0 = int(round(tk / DT))
        idx = np.arange(i0 - w, i0 + w + 1)
        g = np.exp(-0.5 * ((idx * DT - tk) / sig) ** 2)
        g *= dy / g.sum()
        dv[idx % N] += g
    v = np.cumsum(dv)
    v += y[0] - v[0]            # anchor level
    v -= np.mean(v) - np.mean(y)
    return np.arange(N) * DT, v, y


def apply(v, H):
    return np.fft.ifft(np.fft.fft(v) * H).real


def eye_metrics(v, bits, delay_samples, thr=0.020):
    """Eye height (V) at the best phase and eye width (ps) where height > thr."""
    n = len(bits)
    N = len(v)
    d = bits.astype(bool)
    eh = []
    for ph in range(OS):
        idx = (np.arange(n) * OS + delay_samples + ph - OS // 2) % N
        s = v[idx]
        eh.append(s[d].min() - s[~d].max())
    eh = np.array(eh)
    best = int(np.argmax(eh))
    width = float(np.sum(eh > thr) * DT * 1e12)
    return float(eh[best]), width, best - OS // 2, eh


def pulse_delay(Htot):
    """sample index of the pulse-response peak (single-bit pulse, OS samples wide)"""
    N = len(Htot)
    p = np.zeros(N)
    p[:OS] = 1.0
    pr = np.fft.ifft(np.fft.fft(p) * Htot).real
    return int(np.argmax(pr)), pr


def dfe_apply(v, bits, delay, h1):
    """1-tap DFE: subtract h1 * d[n-1] over each UI window centred on the sample point."""
    n = len(bits)
    N = len(v)
    d = 2 * bits - 1
    out = v.copy()
    for k in range(n):
        idx = (np.arange(-OS // 2, OS // 2) + k * OS + delay) % N
        out[idx] -= h1 * d[k - 1]
    return out


def plot_eye(ax, v, delay, title, scale=1e3, ylim=None, color=BLUE, half=OS):
    N = len(v)
    nUI = N // OS
    tt = (np.arange(2 * half) - half) * DT * 1e12
    for k in range(2, nUI - 2, 1):
        i0 = k * OS + delay
        seg = v[(np.arange(i0 - half, i0 + half)) % N]
        ax.plot(tt, seg * scale, color=color, lw=0.35, alpha=0.35, rasterized=True)
    ax.set_title(title, fontsize=8.5)
    ax.set_xlabel('time from sample point (ps)', fontsize=8)
    if ylim:
        ax.set_ylim(*ylim)


def link():
    print('link')
    bits = np.tile(prbs(9, 511), 3)
    n = len(bits)
    N = n * OS
    f = np.fft.fftfreq(N, DT)
    Hch = channel_H(f)
    i8 = np.argmin(abs(f - 8e9))
    RES['link'] = {'channel_loss_8g_db': float(-20 * np.log10(abs(Hch[i8])))}
    sig_noise = 1.0e-3        # input-referred noise at the CTLE input (rms)

    # --- equalizer search (deterministic waveforms, no RJ) -----------------
    search = []
    for preset in FFE:
        _, vtx, _ = tx_wave_clean(bits, preset, rj=0, dcd=0)
        vch = apply(vtx, Hch)
        for rs in (0.0, 150.0, 225.0, 300.0):
            for cs in (0.2e-12, 0.4e-12, 0.6e-12):
                Hc = ctle_H(f, rs, cs)
                vc = apply(vch, Hc)
                prf = np.fft.ifft(np.fft.fft(pulse_ffe(preset, N)) * Hch * Hc).real
                k0 = int(np.argmax(prf))
                h1 = prf[(k0 + OS) % N]
                eh0, ew0, _, _ = eye_metrics(vc, bits, k0)
                vd = dfe_apply(vc, bits, k0, h1)
                eh1, ew1, _, _ = eye_metrics(vd, bits, k0)
                nrms = sig_noise * np.sqrt(np.mean(np.abs(Hc[np.abs(f) < 12e9]) ** 2))
                search.append(dict(preset=preset, rs=rs, cs=cs, eh_ctle=eh0, ew_ctle=ew0,
                                   eh_dfe=eh1, ew_dfe=ew1, h1=float(h1),
                                   snr=eh1 / nrms))
    best = max(search, key=lambda r: r['snr'])
    RES['link']['search_best'] = best
    RES['link']['search_top'] = sorted(search, key=lambda r: -r['snr'])[:6]
    RES['link']['search_noffe'] = max([r for r in search if r['preset'] == 'P0'], key=lambda r: r['snr'])
    RES['link']['search_noctle'] = max([r for r in search if r['rs'] == 0.0], key=lambda r: r['snr'])

    # --- full run with jitter and noise at the chosen setting --------------
    preset, rs, cs = best['preset'], best['rs'], best['cs']
    _, vtx, _ = tx_wave_clean(bits, preset)
    vch = apply(vtx, Hch)
    Hc = ctle_H(f, rs, cs)
    nrms = sig_noise * np.sqrt(np.mean(np.abs(Hc[np.abs(f) < 12e9]) ** 2))
    vc = apply(vch, Hc) + rng.normal(0, nrms, N)        # noise referred to the CTLE output (approx.)
    prf = np.fft.ifft(np.fft.fft(pulse_ffe(preset, N)) * Hch * Hc).real
    dly = int(np.argmax(prf))
    h1 = prf[(dly + OS) % N]
    vd = dfe_apply(vc, bits, dly, h1)
    vch_only = apply(vtx, Hch)
    dch = int(np.argmax(np.fft.ifft(np.fft.fft(pulse_ffe(preset, N)) * Hch).real))
    res = {}
    for nm, v, dl in (('tx', vtx, OS // 2), ('ch', vch_only, dch), ('ctle', vc, dly), ('dfe', vd, dly)):
        eh, ew, _, _ = eye_metrics(v, bits, dl)
        res[nm] = {'eh_mV': eh * 1e3, 'ew_ps': ew}
    RES['link']['final'] = res
    _, _, bo, _ = eye_metrics(vd, bits, dly)
    pdly = dly + bo               # plot centred on the best sampling phase
    RES['link']['best_phase_offset_ps'] = float(bo * DT * 1e12)
    RES['link']['h1_mV'] = float(h1 * 1e3)
    RES['link']['noise_rms_mV_ctle_out'] = float(nrms * 1e3)

    fig, axs = plt.subplots(1, 4, figsize=(7.4, 2.6))
    plot_eye(axs[0], vtx, OS // 2, 'TX pad (%s, with RJ/DCD)' % preset)
    plot_eye(axs[1], vch_only, dch, 'after 20 dB channel')
    plot_eye(axs[2], vc, pdly, 'after CTLE (R_S=%d Ω)' % rs)
    plot_eye(axs[3], vd, pdly, 'after 1-tap DFE (1 UI)', half=OS // 2)
    axs[3].set_xlim(-UI * 1e12, UI * 1e12)
    axs[0].set_ylabel('mV differential')
    for a in axs[1:]:
        a.set_xlabel('')
    fig.suptitle('Link simulation, PRBS9 @ 16 Gb/s: eye at each stage (behavioural)', fontsize=10)
    fig.tight_layout()
    savefig(fig, 'link_eyes')

    # pulse responses
    Nn = 64 * OS
    ff = np.fft.fftfreq(Nn, DT)
    Hch_s = channel_H(ff)
    Hc_s = ctle_H(ff, rs, cs)
    p = np.zeros(Nn)
    p[:OS] = 0.45
    p3 = pulse_ffe('P3', Nn)
    curves = [('channel only', np.fft.ifft(np.fft.fft(p) * Hch_s).real, GRAY),
              ('TX FFE P3 + channel', np.fft.ifft(np.fft.fft(p3) * Hch_s).real, BLUE2),
              ('channel + CTLE (R_S=%d Ω, C_S=%.1f pF)' % (rs, cs * 1e12),
               np.fft.ifft(np.fft.fft(pulse_ffe(preset, Nn)) * Hch_s * Hc_s).real, BLUE)]
    fig, ax = plt.subplots(figsize=(7.0, 2.7))
    for lbl, pr, c in curves:
        k0 = int(np.argmax(pr))
        t = (np.arange(Nn) - k0) * DT / UI
        m = (t > -3) & (t < 8)
        ax.plot(t[m], pr[m] / pr[k0], color=c, lw=1.8, label=lbl)
        cur = k0 + np.arange(-2, 8) * OS
        ax.plot((cur - k0) * DT / UI, pr[cur] / pr[k0], 'o', color=c, ms=3)
    ax.axhline(0, color=GRAY, lw=0.8)
    ax.set_xlabel('time (UI) from main cursor')
    ax.set_ylabel('normalised pulse response')
    ax.set_title('Single-bit pulse response; dots = cursors (h₋₁, h₀, h₁ …)')
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    savefig(fig, 'link_pulse')

    # bathtub-like: eye height vs sampling phase after DFE (no noise) for best and alternatives
    fig, ax = plt.subplots(figsize=(7.0, 2.5))
    for (lbl, r), c in zip((('best: %s, R_S=%d Ω' % (best['preset'], best['rs']), best),
                           ('best CTLE with TX FFE P3', max([r for r in search if r['preset'] == 'P3'], key=lambda r: r['snr'])),
                           ('CTLE off (R_S=0), best FFE', RES['link']['search_noctle'])), (BLUE, ORANGE, GRAY)):
        _, vt, _ = tx_wave_clean(bits, r['preset'], rj=0, dcd=0)
        Hcx = ctle_H(f, r['rs'], r['cs'])
        vcx = apply(apply(vt, Hch), Hcx)
        prx = np.fft.ifft(np.fft.fft(pulse_ffe(r['preset'], N)) * Hch * Hcx).real
        kx = int(np.argmax(prx))
        vdx = dfe_apply(vcx, bits, kx, prx[(kx + OS) % N])
        _, _, _, ehp = eye_metrics(vdx, bits, kx)
        ehp = ehp / abs(Hcx[0]) * 1e3  # refer to CTLE input
        ax.plot((np.arange(OS) - OS // 2) * DT * 1e12, ehp, color=c, lw=2, label=lbl)
    ax.axhline(0, color=GRAY, lw=0.8)
    ax.set_xlabel('sampling phase offset (ps)')
    ax.set_ylabel('eye height (mV, CTLE-input referred)')
    ax.set_title('Eye height vs sampling phase after DFE (no noise)')
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    savefig(fig, 'link_eh_phase')


def pulse_ffe(preset, N):
    npre, nmain, npost = FFE[preset]
    p = np.zeros(N)
    p[:OS] = nmain / 30
    p[OS:2 * OS] = -npost / 30
    p[-OS:] = -npre / 30
    return p


# ===========================================================================
# 2. PLL
# ===========================================================================
def pll():
    print('pll')
    f0, N, Icp, Kvco = 8e9, 80, 400e-6, 500e6
    R, C1, C2 = 5e3, 64e-12, 6.4e-12
    f = np.logspace(3, 9, 3000)
    s = 2j * np.pi * f
    Cs = C1 * C2 / (C1 + C2)
    Z = (1 + s * R * C1) / (s * (C1 + C2) * (1 + s * R * Cs))
    G = Icp / (2 * np.pi) * Z * (2 * np.pi * Kvco) / s / N
    i_c = np.argmin(abs(abs(G) - 1))
    fc = f[i_c]
    pm = 180 + np.degrees(np.angle(G[i_c]))
    H = N * G / (1 + G)
    E = 1 / (1 + G)
    L_vco = -112 - 20 * np.log10(f / 1e6) + 10 * np.log10(1 + 200e3 / f)
    L_vco = 10 * np.log10(10 ** (L_vco / 10) + 10 ** (-155 / 10))
    m = (f >= 1e4) & (f <= 1e8)
    out_vco = L_vco + 20 * np.log10(abs(E))
    totals = {}
    for tag, floor in (('baseline', -103.0), ('improved', -110.0)):
        L_inb = floor + 10 * np.log10(1 + 10e3 / f)    # ref+PFD+CP+divider, referred to the 8 GHz output
        out_inb = L_inb + 20 * np.log10(abs(H) / N)
        out = 10 * np.log10(10 ** (out_vco / 10) + 10 ** (out_inb / 10))
        jit = np.sqrt(2 * np.trapezoid(10 ** (out[m] / 10), f[m])) / (2 * np.pi * f0)
        totals[tag] = (out_inb, out, jit)
    out_inb, out, jit = totals['baseline']
    RES['pll'] = {'fc_MHz': float(fc / 1e6), 'pm_deg': float(pm), 'jitter_fs': float(jit * 1e15),
                  'jitter_fs_improved': float(totals['improved'][2] * 1e15),
                  'L_1MHz': float(np.interp(1e6, f, out)), 'peaking_db': float(20 * np.log10(abs(H).max() / N))}
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 2.9))
    axs[0].semilogx(f, 20 * np.log10(abs(G)), color=BLUE, lw=2, label='|G| (open loop)')
    axs[0].semilogx(f, 20 * np.log10(abs(H) / N), color=ORANGE, lw=2, label='|H|/N (closed loop)')
    axs[0].axhline(0, color=GRAY, lw=0.8)
    axs[0].axvline(fc, color=GRAY, lw=0.8, ls='--')
    axs[0].set_ylim(-60, 80)
    axs[0].set_xlabel('offset frequency (Hz)')
    axs[0].set_ylabel('dB')
    axs[0].set_title('loop: f_c = %.2f MHz, PM = %.0f°' % (fc / 1e6, pm), fontsize=9)
    axs[0].legend(frameon=False, fontsize=7)
    axs[1].semilogx(f, L_vco, color=GRAY, lw=1, ls=':', label='free-running VCO')
    axs[1].semilogx(f, out_vco, color=BLUE2, lw=1.5, label='VCO contribution')
    axs[1].semilogx(f, out_inb, color=ORANGE, lw=1.5, label='ref/PFD/CP/div (−103 in-band)')
    axs[1].semilogx(f, out, color=BLUE3, lw=2, label='total, baseline: %.0f fs' % (jit * 1e15))
    axs[1].semilogx(f, totals['improved'][1], color=BLUE3, lw=1.5, ls='--',
                    label='total, −110 in-band: %.0f fs' % (totals['improved'][2] * 1e15))
    axs[1].set_ylim(-170, -70)
    axs[1].set_xlabel('offset frequency (Hz)')
    axs[1].set_ylabel('L(f) (dBc/Hz)')
    axs[1].set_title('8 GHz output phase noise (jitter 10 kHz–100 MHz)', fontsize=9)
    axs[1].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    savefig(fig, 'pll_pn')

    # lock transient (continuous-time averaged CP-PLL model), VCO starts 40 MHz low
    dt = 1e-10
    tt = np.arange(0, 6e-6, dt)
    v1 = vc = 0.0
    th_e = 0.0
    fvco0 = f0 - 40e6
    fv = np.zeros_like(tt)
    vcs = np.zeros_like(tt)
    for i in range(len(tt)):
        fvco = fvco0 + Kvco * vc
        th_e += 2 * np.pi * (f0 / N - fvco / N) * dt
        icp = Icp * np.clip(th_e / (2 * np.pi), -1, 1)
        ir = (vc - v1) / R
        v1 += ir / C1 * dt
        vc += (icp - ir) / C2 * dt
        fv[i] = fvco
        vcs[i] = vc
    settle = tt[np.where(abs(fv - f0) > 8e3)[0][-1]] if np.any(abs(fv - f0) > 8e3) else 0
    RES['pll']['lock_time_us_1ppm'] = float(settle * 1e6)
    fig, ax = plt.subplots(figsize=(7.0, 2.4))
    ax.plot(tt * 1e6, (fv - f0) / 1e6, color=BLUE, lw=1.5)
    ax.axhline(0, color=GRAY, lw=0.8)
    ax.set_xlabel('time (µs)')
    ax.set_ylabel('f_VCO − 8 GHz (MHz)')
    ax.set_title('PLL lock transient after band select (start 40 MHz low): within 1 ppm in %.1f µs' % (settle * 1e6))
    fig.tight_layout()
    savefig(fig, 'pll_lock')


# ===========================================================================
# 3. CDR
# ===========================================================================
def cdr_run(n_upd, ppm=300.0, sj_uipp=0.0, f_sj=1e6, sig_edge=0.03, kp=1, ki=1 / 256, lat=3,
            upd_ui=64, phase0=0.37, ret=False):
    step = 1 / 64
    code = 0.0
    integ = 0.0
    pipe = [0] * lat
    errs = np.zeros(n_upd)
    codes = np.zeros(n_upd)
    for u in range(n_upd):
        n0 = u * upd_ui
        nn = n0 + np.arange(upd_ui)
        phin = phase0 + ppm * 1e-6 * nn + sj_uipp / 2 * np.sin(2 * np.pi * f_sj * nn * UI)
        e = phin - code * step
        e = (e + 0.5) % 1 - 0.5
        trans = rng.random(upd_ui) < 0.5
        votes = np.sign(e[trans] + sig_edge * rng.standard_normal(trans.sum()))
        v = int(np.sign(votes.sum()))
        pipe.append(v)
        vv = pipe.pop(0)
        integ += ki * vv
        code += kp * vv + integ
        errs[u] = np.max(np.abs(e))
        codes[u] = code
    if ret:
        return errs, codes
    return errs


def cdr():
    print('cdr')
    n_upd = 6000
    errs, codes = cdr_run(n_upd, ret=True)
    t = np.arange(n_upd) * 64 * UI
    RES['cdr'] = {'lock_ns': float(t[np.argmax(errs < 0.1)] * 1e9),
                  'steady_err_pp_UI': float(errs[n_upd // 2:].max())}
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 2.7))
    axs[0].plot(t * 1e6, (codes % 128), color=BLUE, lw=0.8)
    axs[0].set_xlabel('time (µs)')
    axs[0].set_ylabel('PI code (mod 128)')
    axs[0].set_title('+300 ppm: PI code ramps & wraps', fontsize=9)
    axs[1].plot(t * 1e6, errs, color=BLUE, lw=0.6)
    axs[1].set_xlabel('time (µs)')
    axs[1].set_ylabel('|phase error| max per update (UI)')
    axs[1].set_title('acquisition from a random phase', fontsize=9)
    fig.tight_layout()
    savefig(fig, 'cdr_acq')

    # jitter tolerance: max SJ (UIpp) with phase error < 0.25 UI (eye half-width margin)
    freqs = [1e5, 3e5, 1e6, 3e6, 1e7, 3e7, 1e8]
    jt = []
    for fsj in freqs:
        n = int(max(4 / fsj / (64 * UI), 1500)) + 600
        lo, hi = 0.0, 64.0
        for _ in range(12):
            mid = (lo + hi) / 2
            e = cdr_run(n, sj_uipp=mid, f_sj=fsj, phase0=0.0)
            ok = e[600:].max() < 0.25
            lo, hi = (mid, hi) if ok else (lo, mid)
        jt.append(lo)
    RES['cdr']['jtol'] = dict(zip([str(x) for x in freqs], jt))
    fig, ax = plt.subplots(figsize=(7.0, 2.6))
    ax.loglog(freqs, jt, 'o-', color=BLUE, lw=2, ms=4, label='simulated (BB-CDR model, +300 ppm)')
    ax.axhline(0.3, color=GRAY, lw=1, ls='--', label='design target: ≥ 0.3 UIpp at high frequency')
    ax.set_xlabel('sinusoidal jitter frequency (Hz)')
    ax.set_ylabel('tolerated SJ (UIpp)')
    ax.set_title('CDR jitter tolerance')
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    savefig(fig, 'cdr_jtol')


# ===========================================================================
# 4. ILRO and 5. DCC
# ===========================================================================
def ilro_dcc():
    print('ilro_dcc')
    f0, Q = 8e9, 1.2
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 2.7))
    for r, c in ((0.1, BLUE2), (0.2, BLUE), (0.3, BLUE3)):
        fl = f0 / (2 * Q) * r / np.sqrt(1 - r ** 2)
        df = np.linspace(-0.999 * fl, 0.999 * fl, 300)
        axs[0].plot(df / 1e6, np.degrees(np.arcsin(df / fl)), color=c, lw=2, label='I_inj/I_osc = %.1f (±%.0f MHz)' % (r, fl / 1e6))
    axs[0].set_xlabel('f_inj − f0 (MHz)')
    axs[0].set_ylabel('static phase offset (°)')
    axs[0].set_title('ILRO lock range and phase offset (Adler)', fontsize=9)
    axs[0].legend(frameon=False, fontsize=7)
    RES['ilro'] = {'lock_range_MHz_r0.2': float(f0 / (2 * Q) * 0.2 / np.sqrt(1 - 0.04) / 1e6)}
    # QEC loop: 5-bit current trim, 40 MHz/LSB; I/Q error ~ half the Adler offset (assumption)
    fl = f0 / (2 * Q) * 0.2 / np.sqrt(0.96)
    det = 260e6
    hist = []
    for _ in range(25):
        iq = 0.5 * np.degrees(np.arcsin(np.clip(det / fl, -1, 1)))
        hist.append(iq)
        det -= np.sign(iq + 0.05 * rng.standard_normal()) * 40e6 * (abs(iq) > 0.2)
    RES['ilro']['qec_final_deg'] = float(abs(hist[-1]))
    # DCC loop: duty starts +3 % (3.75 ps), 0.2 ps steps, comparator noise
    dcd = 3.75
    dh = []
    for _ in range(40):
        dh.append(dcd)
        dcd -= 0.2 * np.sign(dcd + 0.05 * rng.standard_normal())
    RES['dcc'] = {'final_ps': float(np.max(np.abs(dh[-10:])))}
    ax = axs[1]
    ax.plot(range(len(hist)), hist, 'o-', color=BLUE, ms=3, lw=1.5, label='ILRO QEC: I/Q error (°)')
    ax.plot(range(len(dh)), dh, 's-', color=ORANGE, ms=3, lw=1.5, label='DCC: duty error (ps)')
    ax.axhline(0, color=GRAY, lw=0.8)
    ax.set_xlabel('calibration step')
    ax.set_title('calibration loop convergence', fontsize=9)
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout()
    savefig(fig, 'ilro_dcc')


if __name__ == '__main__':
    link()
    pll()
    cdr()
    ilro_dcc()
    with open(os.path.join(OUT, 'behav_results.json'), 'w') as fo:
        json.dump(RES, fo, indent=1, default=float)
    print(json.dumps(RES, indent=1, default=float)[:3000])
