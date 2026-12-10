#!/usr/bin/env python3
"""CTLE small-signal response for the R_S settings, plus a summary table.

Model: degenerated diff pair with shunt-peaked load
  H(s) = gm*Z_L(s) / (1 + gm*Z_S(s)/2),  Z_S = R_S || 1/(s*C_S)
  Z_L(s) = (R_D + s*L) / (1 + s*R_D*C_L + s^2*L*C_L)
Writes ../docs/img/ctle_response.svg and prints peaking numbers.
"""
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

GM, RD, CL, L, CS = 40e-3, 150.0, 120e-15, 1.1e-9, 0.4e-12
RS_SET = [0, 75, 150, 225, 300]
COLORS = ['#84b9f3', '#519ced', '#257de0', '#1b64be', '#0f4a96']   # one-hue ordinal ramp

f = np.logspace(7, 10.5, 800)
s = 2j * np.pi * f


def H(rs):
    zl = (RD + s * L) / (1 + s * RD * CL + s ** 2 * L * CL)
    zs = rs / (1 + s * rs * CS) if rs > 0 else 0 * s
    return GM * zl / (1 + GM * zs / 2)


out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'img')
os.makedirs(out, exist_ok=True)
fig, ax = plt.subplots(figsize=(8.4, 4.2))
i8 = np.argmin(abs(f - 8e9))
print('R_S[ohm]  DC[dB]  @8GHz[dB]  boost@8G[dB]  peak[dB]@f[GHz]')
for rs, c in zip(RS_SET, COLORS):
    g = 20 * np.log10(abs(H(rs)))
    ax.plot(f / 1e9, g, color=c, lw=2, label='R_S = %d Ω' % rs)
    k = np.argmax(g)
    print('%6d   %6.1f   %7.1f     %7.1f      %5.1f @ %.1f' % (rs, g[0], g[i8], g[i8] - g[0], g[k], f[k] / 1e9))
ax.axvline(8, color='#888888', lw=1, ls='--')
ax.text(8.3, ax.get_ylim()[0] + 1, 'Nyquist\n8 GHz', color='#444444', fontsize=9)
ax.set_xscale('log')
ax.set_xlim(0.01, 30)
ax.set_xlabel('Frequency (GHz)')
ax.set_ylabel('Gain (dB)')
ax.set_title('CTLE gain vs. frequency for five R_S codes (C_S = 0.4 pF)', fontsize=11)
ax.grid(True, which='both', color='#e6e6e6', lw=0.6)
for sp in ('top', 'right'):
    ax.spines[sp].set_visible(False)
ax.legend(frameon=False, fontsize=9, loc='upper left', bbox_to_anchor=(1.01, 1.0))
fig.text(0.01, 0.01, 'Small-signal model (gm = 40 mS, R_D = 150 Ω, L = 1.1 nH, C_L = 120 fF); not a transistor-level simulation.',
         fontsize=7.5, color='#555555')
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(os.path.join(out, 'ctle_response.svg'))
fig.savefig(os.path.join(out, 'ctle_response.png'), dpi=110)
