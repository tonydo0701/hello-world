#!/usr/bin/env python3
"""Assemble the 16 x 16 Gb/s SerDes design report (HTML -> PDF).

Inputs: docs/*.md, schematics/*.svg, sim/out/*.svg + *.json, layout/img/*.svg, netlists/*.
    python3 report/build_report.py          # writes report/serdes_16x16G_report.html
    node report/print_pdf.js                # writes report/serdes_16x16G_report.pdf
"""
import datetime
import html
import json
import os
import re
import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
S = json.load(open(os.path.join(ROOT, 'sim', 'out', 'spice_results.json')))
B = json.load(open(os.path.join(ROOT, 'sim', 'out', 'behav_results.json')))


def md(path, extra_sections=''):
    txt = open(os.path.join(ROOT, path)).read()
    txt = re.sub(r'\[([^\]]+)\]\((?!http)[^)]*\.md[^)]*\)', r'\1', txt)          # drop cross-doc links
    txt = re.sub(r'\[`?([^\]]+?)`?\]\(\.\./tools/[^)]*\)', r'`\1`', txt)
    txt = txt.replace('](img/', '](../docs/img/')
    h = markdown.markdown(txt, extensions=['tables', 'fenced_code'])
    h = re.sub(r'<p><img alt="([^"]*)" src="([^"]+)" /></p>',
               r'<figure><img src="\2"><figcaption>\1</figcaption></figure>', h)
    return '<section class="chapter">' + h + extra_sections + '</section>'


def fig(src, cap, width=None, cls=''):
    st = ' style="width:%s"' % width if width else ''
    return f'<figure class="{cls}"><img src="{src}"{st}><figcaption>{cap}</figcaption></figure>'


def table(head, rows, cls=''):
    h = '<table class="%s"><thead><tr>' % cls + ''.join('<th>%s</th>' % c for c in head) + '</tr></thead><tbody>'
    for r in rows:
        h += '<tr>' + ''.join('<td>%s</td>' % c for c in r) + '</tr>'
    return h + '</tbody></table>'


def badge(s):
    cls = {'Pass': 'ok', 'Open': 'open', 'Marginal': 'warn', 'Pass*': 'warn'}.get(s, '')
    return f'<span class="badge {cls}">{s}</span>'


def f1(x):
    return '%.1f' % x


# ---------------------------------------------------------------------------
ctle = S['rx_ac']['ctle']
pi = S['pi']
vco = S['vco']['curves']
vmin = min(f for c in vco.values() for _, f in c) / 1e9
vmax = max(f for c in vco.values() for _, f in c) / 1e9
L = B['link']
jt = B['cdr']['jtol']
results = [
    ['TX swing (no FFE)', '900 mVppd', '≈ 900 mVppd settled (±450 mV levels); 20–80 %% rise %.1f ps' % S['tx_tran']['P0']['t20_80_ps'], 'SPICE', 'Pass'],
    ['TX output resistance', '50 Ω ± 5 %', '%.1f Ω / %.1f Ω (N/P) at ZCAL codes %d / %d; trim range 49–55 Ω' % (
        S['tx_zcal']['r_n'], S['tx_zcal']['r_p'], S['tx_zcal']['code_n'], S['tx_zcal']['code_p']), 'SPICE', 'Pass*'],
    ['TX half-rate 2:1 mux', 'correct 16 Gb/s interleave', '%d / %d bits correct, no glitches' % (
        S['tx_mux']['bits_checked'] - S['tx_mux']['bit_errors'], S['tx_mux']['bits_checked']), 'SPICE', 'Pass'],
    ['RX return loss @ 8 GHz', '≤ −10 dB', '%.1f dB with T-coil (%.1f dB without)' % (
        S['rx_ac']['s11_8g_tcoil_db'], S['rx_ac']['s11_8g_plain_db']), 'SPICE', 'Pass'],
    ['CTLE boost @ 8 GHz', '0 … ≈ 13 dB', '%.1f … %.1f dB over R_S = 0 … 300 Ω' % (ctle[0]['boost_db'], ctle[-1]['boost_db']), 'SPICE', 'Pass'],
    ['Clock spine repeaters', 'keep swing ≥ 600 mVppd', '%.0f mVppd after 3 stages (%.0f mVppd without peaking)' % (
        S['cml']['swing_peaked_mVppd'], S['cml']['swing_plain_mVppd']), 'SPICE', 'Pass'],
    ['LC-VCO tuning', 'covers 8.0 GHz', '%.2f – %.2f GHz over the 3 simulated bands' % (vmin, vmax), 'SPICE', 'Pass'],
    ['Phase interpolator INL', '≤ 1.5 ps', '%.2f ps pp with pre-distorted DAC (%.1f ps linear)' % (
        pi['slow_comp']['inl_pp_ps'], pi['slow']['inl_pp_ps']), 'SPICE', 'Pass'],
    ['PLL loop', 'f_c ≈ 2 MHz, PM ≥ 50°', '%.2f MHz, %.0f°, lock to 1 ppm in %.1f µs' % (
        B['pll']['fc_MHz'], B['pll']['pm_deg'], B['pll']['lock_time_us_1ppm']), 'Behavioural', 'Pass'],
    ['PLL integrated jitter', '≤ 200 fs rms', '%.0f fs (in-band −103 dBc/Hz); %.0f fs needs −110 dBc/Hz' % (
        B['pll']['jitter_fs'], B['pll']['jitter_fs_improved']), 'Behavioural', 'Open'],
    ['Link eye, 20 dB channel', 'open eye ≥ 40 mV', '%.0f mV / %.0f ps after CTLE + DFE (closed before EQ)' % (
        L['final']['dfe']['eh_mV'], L['final']['dfe']['ew_ps']), 'Behavioural', 'Pass'],
    ['CDR frequency tracking', '±300 ppm', 'locks in %.0f ns; steady error ≤ %.2f UI' % (
        B['cdr']['lock_ns'], B['cdr']['steady_err_pp_UI']), 'Behavioural', 'Pass'],
    ['CDR jitter tolerance', '≥ 0.3 UIpp (high f)', '%.2f UIpp @ 10 MHz, %.2f @ 30 MHz, %.2f @ 100 MHz' % (
        jt['10000000.0'], jt['30000000.0'], jt['100000000.0']), 'Behavioural', 'Marginal'],
    ['ILRO quadrature (after QEC)', '≤ 1°', '%.2f°; lock range ±%.0f MHz' % (B['ilro']['qec_final_deg'], B['ilro']['lock_range_MHz_r0.2']), 'Behavioural', 'Pass'],
    ['DCC residual', '≤ 0.5 ps', '±%.2f ps (bang-bang dither)' % B['dcc']['final_ps'], 'Behavioural', 'Pass'],
]
results_tbl = table(['Item', 'Target', 'Result', 'Method', 'Status'],
                    [r[:4] + [badge(r[4])] for r in results], 'results')

# ---------------------------------------------------------------------------
tx_sim = f'''
<h2>2.8 Simulation results (transistor level)</h2>
<p>All runs use ngspice-42 with the placeholder level-3 models in <code>netlists/models_placeholder.inc</code>.
These models include velocity saturation and mobility degradation, and were fitted so a 2.4 µm NMOS has
R<sub>on</sub> ≈ 140 Ω. They are <b>not</b> foundry models. Decks are in <code>sim/decks/</code>.</p>
<h3>Impedance calibration</h3>
<p>One side of the driver (30 slices with pre-drivers) is held at a DC output level of 0.225 V (pull-down) or
0.675 V (pull-up), and R<sub>out</sub> is computed from the current. The 4-bit trim covers 49–55 Ω. Codes
{S['tx_zcal']['code_n']} (N) and {S['tx_zcal']['code_p']} (P) give {S['tx_zcal']['r_n']:.1f} Ω and
{S['tx_zcal']['r_p']:.1f} Ω, and those codes are used for the transient runs below.
<i>Design iteration:</i> with the first sizing (R<sub>on</sub> = 300 Ω intended, 1.2 kΩ poly), the
velocity-saturated model gave R<sub>on</sub> ≈ 50 Ω and R<sub>out</sub> stuck at 41.5 Ω for every code. The slice was
resized to MN 1.2 µm / MP 2.4 µm base plus larger legs, with 1.38 kΩ poly.</p>
{fig('../sim/out/tx_zcal.svg', 'Fig. 2.4: R_out per side vs ZCAL code (SPICE).')}
<h3>Half-rate final multiplexer</h3>
{fig('../sim/out/tx_mux.svg', 'Fig. 2.5: NAND-NAND 2:1 mux with an 8 GHz clock; D_EVEN/D_ODD change only while not selected. All %d checked bits are correct.' % S['tx_mux']['bits_checked'])}
<h3>Driver transient, PRBS7 at 16 Gb/s</h3>
<p>The full differential driver (2 × 30 slices, pre-drivers, bridged T-coil, 250 fF ESD) drives an ideal 100 Ω
termination. Without FFE (P0), the settled levels are ±450 mV (900 mVppd) and the 20–80 % edge is
{S['tx_tran']['P0']['t20_80_ps']:.1f} ps. Average VDDTX current is {S['tx_tran']['P0']['i_avg_mA']:.1f} mA (P0) and
{S['tx_tran']['P3']['i_avg_mA']:.1f} mA (P3), against 4.5 mA for the output network alone; the rest is pre-driver
current. P3 shows the expected four FFE levels. The narrow ≈ 150 mV spikes just before each edge are gate–drain
feedthrough in the output devices (the pre-driver edge arrives before the channel switches). In silicon, the
T-coil bridge capacitor and the pre-driver skew would be tuned to reduce them.</p>
{fig('../sim/out/tx_wave.svg', 'Fig. 2.6: TX differential output, PRBS7 segment, presets P0 and P3.')}
{fig('../sim/out/tx_eye.svg', 'Fig. 2.7: TX eye diagrams at an ideal load (2-UI window).')}
'''

ctle_rows = [[f"{c['rs']} Ω", f1(c['dc_db']) + ' dB', f1(c['g8_db']) + ' dB', '<b>' + f1(c['boost_db']) + ' dB</b>'] for c in ctle]
rx_sim = f'''
<h2>3.9 Simulation results (transistor level)</h2>
<h3>Input return loss</h3>
<p>Differential S11 of the full input network: pad + bump (130 fF per side), T-coil, ESD diodes, 2 × 50 Ω termination,
AC coupling, loaded by one CTLE. The same network with the T-coil removed is shown for comparison.</p>
{fig('../sim/out/rx_s11.svg', 'Fig. 3.3: S11 (SPICE). At 8 GHz: %.1f dB with the T-coil, %.1f dB without.' % (S['rx_ac']['s11_8g_tcoil_db'], S['rx_ac']['s11_8g_plain_db']))}
<h3>CTLE AC response</h3>
<p>Operating point (R<sub>S</sub> = 150 Ω): I<sub>D</sub> = 3.0 mA per side, source node 0.30 V, output CM 0.55 V.
<i>Design iteration:</i> with the original 16 µm input pair, the velocity-saturated model gave gm ≈ 11 mS and pushed
the tail into triode (source node at 0.11 V), so boost fell to ≈ 5 dB. Widening the pair to 64 µm restored
gm ≈ 39 mS. The transistor-level result now agrees with the hand model (12.9 dB) to within 0.1 dB.</p>
{table(['R_S', 'DC gain', 'Gain @ 8 GHz', 'Boost @ 8 GHz'], ctle_rows)}
{fig('../sim/out/rx_ctle_ac.svg', 'Fig. 3.4: CTLE gain for five R_S codes and CTLE(300 Ω) + VGA (SPICE). CTLE + VGA boost: %.1f dB.' % S['rx_ac']['ctle_vga_boost_db'])}
'''

clk_sim = f'''
<h2>4.9 Simulation results</h2>
<h3>PLL loop and phase noise (behavioural)</h3>
<p>Linear model of the CP-PLL: I<sub>CP</sub> = 400 µA, K<sub>VCO</sub> = 500 MHz/V (from the VCO simulation below),
R = 5 kΩ, C1 = 64 pF, C2 = 6.4 pF, N = 80. VCO noise: −112 dBc/Hz at 1 MHz, 1/f³ corner 200 kHz, −155 dBc/Hz floor.
Reference/PFD/CP/divider noise is modelled as a flat in-band floor referred to the 8 GHz output.</p>
{fig('../sim/out/pll_pn.svg', 'Fig. 4.1: Loop gain and output phase noise. Baseline (−103 dBc/Hz in-band): %.0f fs rms; −110 dBc/Hz in-band: %.0f fs.' % (B['pll']['jitter_fs'], B['pll']['jitter_fs_improved']))}
{fig('../sim/out/pll_lock.svg', 'Fig. 4.2: Lock transient after band select (averaged CP-PLL model).')}
<h3>LC-VCO (transistor level)</h3>
<p>Cross-coupled NMOS VCO with a 0.45 nH centre-tapped tank (two coupled halves, k = 0.5), lumped Q ≈ 15, junction
varactors, and three cap-bank settings. The VCO starts up in ≈ 4 ns and settles at ≈ {S['vco']['amp_vppd']:.1f} Vppd
differential. K<sub>VCO</sub> is negative (C rises with VTUNE) and ≈ −500 MHz/V, twice the first estimate. The PLL loop filter
was re-scaled for it.</p>
{fig('../sim/out/vco.svg', 'Fig. 4.3: VCO start-up and tuning curves (SPICE).')}
<h3>Clock spine repeaters (transistor level)</h3>
{fig('../sim/out/cml_chain.svg', 'Fig. 4.4: 8 GHz through three CML repeaters and 400 µm wire segments (RC π-model). Shunt peaking keeps %.0f mVppd, against %.0f mVppd with plain RC loads.' % (S['cml']['swing_peaked_mVppd'], S['cml']['swing_plain_mVppd']))}
<h3>Phase interpolator (transistor level)</h3>
<p>33 PI cores (one per code in quadrant 0) are driven in parallel by I/Q clocks with 31 ps or 8 ps edges. Slow edges halve
the INL. Inverting the measured phase(weight) curve gives a pre-distortion table for a 128-unit DAC, which reduces INL to
{pi['slow_comp']['inl_pp_ps']:.2f} ps pp (DNL {pi['slow_comp']['dnl_max_lsb']:.2f} LSB).</p>
{fig('../sim/out/pi.svg', 'Fig. 4.5: PI output delay and INL vs code (SPICE).')}
<h3>CDR (behavioural)</h3>
<p>Bang-bang CDR model: per-update majority vote over 64 UI, K<sub>p</sub> = 1 step, K<sub>i</sub> = 1/256, 3-update
latency, 1/64-UI PI steps, edge noise 0.03 UI rms, +300 ppm offset.</p>
{fig('../sim/out/cdr_acq.svg', 'Fig. 4.6: Acquisition with +300 ppm. The PI code ramps and wraps continuously; lock in %.0f ns.' % B['cdr']['lock_ns'])}
{fig('../sim/out/cdr_jtol.svg', 'Fig. 4.7: Jitter tolerance (max SJ with |phase error| < 0.25 UI). %.2f UIpp at 10 MHz is just below the 0.3 UIpp target.' % jt['10000000.0'])}
<h3>ILRO and DCC calibration loops (behavioural)</h3>
{fig('../sim/out/ilro_dcc.svg', 'Fig. 4.8: Left: Adler lock range and static phase. Right: QEC and DCC convergence; residual %.2f° and ±%.2f ps.' % (B['ilro']['qec_final_deg'], B['dcc']['final_ps']))}
'''

top = L['search_top']
eq_rows = [[r['preset'], '%d Ω' % r['rs'], '%.1f pF' % (r['cs'] * 1e12), '%.0f mV' % (r['eh_dfe'] * 1e3),
            '%.0f ps' % r['ew_dfe'], '%.0f' % r['snr']] for r in top]
nc = L['search_noctle']
eq_rows.append([nc['preset'], '0 Ω (CTLE off)', '—', '%.0f mV' % (nc['eh_dfe'] * 1e3), '%.0f ps' % nc['ew_dfe'], '%.0f' % nc['snr']])
link_ch = f'''
<section class="chapter">
<h1>5. Link-level simulation</h1>
<p>A behavioural end-to-end model (<code>sim/behavioral_sims.py</code>). It runs PRBS9 at 16 Gb/s with 64 samples per UI,
circular convolution and these stages:</p>
<ul>
<li><b>TX:</b> 3-tap FFE quantised to 1/30, 12 ps 20–80 % edges, 0.27 ps rms RJ, ±0.25 ps DCD.</li>
<li><b>Channel:</b> {L['channel_loss_8g_db']:.1f} dB at 8 GHz (35 % skin-effect, 65 % dielectric loss, minimum phase, plus pad poles at 25 GHz).
It has no reflections or crosstalk.</li>
<li><b>RX:</b> the CTLE transfer function verified in Fig. 3.4, and a 1-tap DFE. Noise is 1 mV rms input-referred.</li>
</ul>
{fig('../sim/out/link_pulse.svg', 'Fig. 5.1: Single-bit pulse responses. The CTLE removes most post-cursor ISI; h1 is left for the DFE.')}
{fig('../sim/out/link_eyes.svg', 'Fig. 5.2: Eye diagrams through the link. After CTLE: %.0f mV / %.0f ps. After DFE (h1 = %.0f mV): %.0f mV / %.0f ps (width at > 20 mV).' % (
    L['final']['ctle']['eh_mV'], L['final']['ctle']['ew_ps'], L['h1_mV'], L['final']['dfe']['eh_mV'], L['final']['dfe']['ew_ps']))}
<h3>Equalizer search</h3>
<p>All 5 FFE presets × 4 R<sub>S</sub> × 3 C<sub>S</sub> settings were swept. They are ranked by eye height after the DFE divided by the
CTLE-output noise, which models what an adaptive RX optimises. <b>Finding:</b> for this smooth (reflection-free) channel, the best
setting uses <b>no TX de-emphasis</b>. The CTLE + DFE equalise it alone, and FFE only costs low-frequency amplitude. TX FFE is
still needed for channels with more loss, reflections, or a weaker CTLE corner. With the CTLE off, the best FFE + DFE result
leaves a {nc['eh_dfe'] * 1e3:.0f} mV eye at 3× lower SNR.</p>
{table(['FFE', 'R_S', 'C_S', 'Eye height (DFE)', 'Eye width', 'SNR'], eq_rows)}
{fig('../sim/out/link_eh_phase.svg', 'Fig. 5.3: Eye height vs sampling phase after the DFE (no noise), referred to the CTLE input.')}
</section>'''

layout_ch = f'''
<section class="chapter">
<h1>6. Layout</h1>
<p class="note">The views below are generated as GDSII with gdstk (<code>layout/gen_layout.py</code>, output
<code>layout/serdes_16x16G.gds</code>) on a <b>generic layer set</b>. They are floorplans and device-placement views that
fix area, adjacency and the inductor geometry. They are not DRC/LVS-clean mask layout, which requires the foundry PDK
and its rule deck.</p>
<h2>6.1 Macro floorplan</h2>
{fig('../layout/img/L1_macro_floorplan.svg', 'Fig. 6.1: 3.65 mm macro: 16 lanes at 200 µm pitch, centre common block (PLL, bias, ZCAL), clock spine, and four C4 bumps per lane.')}
<p>Rules applied: the PLL inductor gets a keep-out with guard ring and sits away from the TX drivers (the main aggressors).
The spine runs on the thickest metal, shielded on both sides. Each lane is a mirrored copy, so TX/RX bump routing is
identical across lanes.</p>
<h2>6.2 Lane floorplan</h2>
<div class="twocol"><div>{fig('../layout/img/L2_lane_floorplan.svg', 'Fig. 6.2: One lane (196 × 1000 µm).', cls='tall')}</div>
<div><p>The order along the lane follows the signal flow and keeps the two noisiest circuits (TX driver and lane digital)
away from the RX front end:</p>
<ul><li>TX T-coil and driver sit under the TX bumps, so the 50 Ω path is as short as possible.</li>
<li>The clock tap enters at the TX clock buffer. The RX clock blocks (ILRO, PIs) sit next to the samplers.</li>
<li>The RX T-coil, termination and CTLE sit at the RX bumps. The two CTLE peaking inductors take the largest area.</li>
<li>The lane digital block (FIFO, CDR loop filter, control) is in the middle as a buffer zone, on a separate supply.</li>
<li>Decap fills the gaps (target ≥ 200 pF per supply per lane).</li></ul></div></div>
<h2>6.3 Inductors</h2>
{fig('../layout/img/L3_inductors.svg', 'Fig. 6.3: Top-metal inductors. The values come from the modified Wheeler formula for the drawn geometry.')}
<p>CTLE L<sub>sh</sub>: 3 turns, 84 µm, giving 1.09 nH (target 1.1 nH). T-coil: 2 turns with centre tap, giving 0.59 nH end to end
(target L1 + L2 + 2M = 0.63 nH). VCO: 1 turn, 200 µm, 15 µm wide, centre-tapped, giving 0.44 nH (target 0.45 nH). Final values
need an EM solver run and include the patterned ground shield.</p>
<h2>6.4 Device placement</h2>
{fig('../layout/img/L4_sst_slice.svg', 'Fig. 6.4: One SST slice: multi-finger PMOS (N-well) and NMOS with ZCAL legs, two folded 1.38 kΩ unsilicided poly resistors (RPO), output strap to the pad bus. 60 of these tile under the TX bumps.')}
{fig('../layout/img/L5_ctle_pair.svg', 'Fig. 6.5: CTLE input pair, two-row common centroid with end dummies (cancels linear gradients in V_th and current factor).')}
</section>'''

issues = '''
<section class="chapter">
<h1>7. Verification status and open issues</h1>
<h2>7.1 What has and has not been verified</h2>
<table><thead><tr><th>Level</th><th>Done</th><th>Not done (needs a PDK / tools)</th></tr></thead><tbody>
<tr><td>Circuit</td><td>Transistor-level DC/AC/transient for the driver, mux, RX AFE, CML repeaters, VCO and PI, with placeholder models</td>
<td>Foundry models, PVT corners, Monte Carlo, noise analysis, samplers/DFE, dividers and serializer at transistor level</td></tr>
<tr><td>System</td><td>Behavioural link (FFE/CTLE/DFE), PLL noise and lock, CDR acquisition and JTOL, ILRO and DCC loops</td>
<td>Channel S-parameters with reflections/crosstalk, IBIS-AMI model, statistical BER contours</td></tr>
<tr><td>Layout</td><td>Floorplans, inductor geometry, key device placement (GDS)</td>
<td>Full layout, DRC/LVS, parasitic extraction, EM/IR, inductor EM simulation, ESD sign-off</td></tr>
</tbody></table>
<h2>7.2 Findings from this simulation pass</h2>
<ol>
<li><b>PLL jitter (open).</b> With a realistic −103 dBc/Hz in-band floor, the PLL gives ≈ 409 fs rms, against a 200 fs target.
Options: a 200 MHz reference (N = 40, −6 dB in-band), a sub-sampling phase detector, or a lower-noise CP. Any one of these
reaches about −110 dBc/Hz and ≈ 200 fs. Until then, the TX jitter budget (chapter 1.5) is optimistic by ≈ 0.2 ps rms.</li>
<li><b>ZCAL range (open).</b> The leg trim covers only 49–55 Ω, because R<sub>on</sub> is ≈ 8 % of the slice resistance.
Poly sheet resistance spreads ±15 % in a real process, so R<sub>P</sub>/R<sub>N</sub> need their own segmented trim.</li>
<li><b>JTOL (marginal).</b> 0.28 UIpp at 10 MHz with a 0.25 UI error criterion. Mitigations: a slightly higher K<sub>p</sub>
during tracking, lower loop latency (3 → 2 updates), or 32-UI updates.</li>
<li><b>TX feedthrough spikes.</b> ≈ 150 mV spikes before edges from output-device C<sub>gd</sub>. To check with real models; tune
the pre-driver P/N skew and the T-coil bridge capacitor.</li>
<li><b>Fixed during this pass:</b>
  <ul>
  <li>TX slice sizing (R<sub>out</sub> was 41.5 Ω);</li>
  <li>CTLE input pair 16 → 64 µm (boost had dropped to 5 dB);</li>
  <li>VCO inductor polarity in the netlist (VCO ran at 15 GHz);</li>
  <li>PI DAC resolution 32 → 128 units (needed for the pre-distortion);</li>
  <li>loop filter re-scaled for the measured K<sub>VCO</sub>.</li>
  </ul></li>
</ol>
<h2>7.3 Next steps</h2>
<ol><li>Port the netlists to the target PDK, then re-run the decks in <code>sim/decks/</code> across corners and Monte Carlo.</li>
<li>Add transistor-level StrongARM samplers, the DFE summer and CML/TSPC dividers. Simulate the full RX slice with the CTLE.</li>
<li>Use channel S-parameters (with package) for the link model, and build an IBIS-AMI model for system teams.</li>
<li>Run EM simulation on the inductors and T-coils. Then do full layout with extraction, post-layout sims and DRC/LVS/ERC.</li></ol>
</section>'''


def netlist_block(name):
    return '<h3>%s</h3><pre class="net">%s</pre>' % (name, html.escape(open(os.path.join(ROOT, 'netlists', name)).read()))


appendix = '''
<section class="chapter">
<h1>Appendix A: Simulation setup</h1>
<table><thead><tr><th>Run</th><th>Tool</th><th>File</th><th>Notes</th></tr></thead><tbody>
<tr><td>RX S11, CTLE/VGA AC</td><td>ngspice-42</td><td>sim/decks/rx_ac.sp</td><td>.op + .ac 100 MHz–40 GHz</td></tr>
<tr><td>TX ZCAL sweep</td><td>ngspice-42</td><td>sim/decks/tx_zcal.sp</td><td>16 codes × pull-up/down, .op</td></tr>
<tr><td>TX transient P0/P3</td><td>ngspice-42</td><td>sim/decks/tx_P0.sp, tx_P3.sp</td><td>PRBS7 × 2, 0.5 ps step</td></tr>
<tr><td>Final mux</td><td>ngspice-42</td><td>sim/decks/tx_mux.sp</td><td>8 GHz clock, automatic bit check</td></tr>
<tr><td>CML chain</td><td>ngspice-42</td><td>sim/decks/cml.sp</td><td>peaked vs plain, RC wire model</td></tr>
<tr><td>LC-VCO</td><td>ngspice-42</td><td>sim/decks/vco.sp</td><td>12 instances (3 bands × 4 VTUNE)</td></tr>
<tr><td>Phase interpolator</td><td>ngspice-42</td><td>sim/decks/pi_*.sp</td><td>33 codes in parallel, 3 cases</td></tr>
<tr><td>Link, PLL, CDR, ILRO, DCC</td><td>Python/NumPy</td><td>sim/behavioral_sims.py</td><td>behavioural models, seed = 1</td></tr>
<tr><td>Layout views</td><td>gdstk</td><td>layout/gen_layout.py</td><td>generic layers, GDS output</td></tr>
</tbody></table>
<p>Regenerate everything with: <code>python3 sim/spice_sims.py; python3 sim/behavioral_sims.py; python3 layout/gen_layout.py;
python3 tools/gen_schematics.py; python3 report/build_report.py; node report/print_pdf.js</code></p>
</section>
<section class="chapter">
<h1>Appendix B: Netlists</h1>
''' + ''.join(netlist_block(n) for n in ('models_placeholder.inc', 'tx_driver.sp', 'rx_afe.sp', 'clocking.sp')) + '</section>'

# ---------------------------------------------------------------------------
today = datetime.date.today().isoformat()
cover = f'''
<section class="cover">
<div class="kicker">Design report</div>
<h1 class="title">16 × 16 Gb/s Wireline Transceiver</h1>
<div class="subtitle">Architecture, schematics, layout and simulation, for 16 lanes of TX + RX at 16 Gb/s NRZ</div>
<div class="meta">{today} · generic 28 nm-class CMOS · revision 1</div>
<div class="status"><b>Status of this document.</b> The design, schematics and budgets are complete at the architecture and
circuit level. Simulations are transistor-level (ngspice) with <b>placeholder device models</b>, plus behavioural system
models. Layout views are floorplans and key-device placement on a generic layer set. Nothing here is foundry-verified.
Section 7 lists exactly what remains.</div>
<h2>Summary of results</h2>
{results_tbl}
<p class="small">Pass* = meets target at nominal; process-spread trim still to be added (section 7.2).</p>
</section>
<section class="toc">
<h1>Contents</h1>
<ol class="toc">
<li>Architecture: rates, floorplan, link, jitter and power budgets</li>
<li>Transmitter and output driver (+ 2.8 simulation results)</li>
<li>Receiver input buffer (+ 3.9 simulation results)</li>
<li>Clock generation and distribution (+ 4.9 simulation results)</li>
<li>Link-level simulation</li>
<li>Layout</li>
<li>Verification status and open issues</li>
</ol>
<p>Appendix A: Simulation setup · Appendix B: Netlists</p>
<h2>Top-level block diagram</h2>
{fig('../schematics/00_top_level.svg', 'Fig. 0.1: Macro (left) and one of the 16 lanes (right).')}
</section>'''

CSS = '''
@page { size: A4; margin: 16mm 15mm 18mm 15mm; }
body { font-family: "Inter", "Helvetica Neue", Arial, sans-serif; font-size: 9.6pt; line-height: 1.45; color: #1d1d1f; }
h1 { font-size: 19pt; margin: 0 0 8pt; color: #0f2f57; border-bottom: 2px solid #2370cd; padding-bottom: 4pt; }
h2 { font-size: 13pt; margin: 14pt 0 5pt; color: #0f2f57; break-after: avoid; }
h3 { font-size: 10.8pt; margin: 10pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
section.chapter, section.toc { break-before: page; }
figure { margin: 8pt 0 10pt; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; max-height: 225mm; }
figure.tall img { max-height: 200mm; }
figcaption { font-size: 8.3pt; color: #444; margin-top: 3pt; text-align: left; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 8.4pt; break-inside: auto; }
th { background: #eef3fa; text-align: left; font-weight: 600; }
th, td { border: 1px solid #d0d7e2; padding: 3pt 5pt; vertical-align: top; }
tr { break-inside: avoid; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.2pt; background: #f4f6f9; padding: 0 2pt; }
pre { font-family: "DejaVu Sans Mono", monospace; font-size: 6.9pt; line-height: 1.25; background: #f7f9fc;
      border: 1px solid #e1e6ee; padding: 6pt; white-space: pre; overflow: hidden; break-inside: avoid; }
pre.net { font-size: 6.6pt; break-inside: auto; white-space: pre-wrap; }
pre code { background: none; padding: 0; font-size: inherit; }
.cover .kicker { margin-top: 18mm; font-size: 10pt; letter-spacing: 2px; text-transform: uppercase; color: #2370cd; }
.cover .title { font-size: 28pt; border: none; margin: 4pt 0; }
.cover .subtitle { font-size: 12pt; color: #333; }
.cover .meta { margin: 6pt 0 12pt; color: #666; }
.status { background: #fff7ec; border-left: 4px solid #e07b1f; padding: 7pt 9pt; font-size: 8.8pt; margin-bottom: 10pt; }
.note { background: #f3f6fb; border-left: 4px solid #2370cd; padding: 6pt 9pt; font-size: 8.8pt; }
.badge { display: inline-block; padding: 0 5pt; border-radius: 3pt; font-weight: 600; font-size: 7.8pt; }
.badge.ok { background: #e3f3e3; color: #1d6b1d; }
.badge.open { background: #fde5e5; color: #a01c1c; }
.badge.warn { background: #fff1d6; color: #8a5a00; }
table.results td:nth-child(3) { width: 42%; }
.cover table { font-size: 7.8pt; } .cover th, .cover td { padding: 2pt 4pt; } .cover .kicker { margin-top: 8mm !important; }
.small { font-size: 8pt; color: #555; }
ol.toc li { margin: 3pt 0; font-size: 10.5pt; }
.twocol { display: flex; gap: 10pt; align-items: flex-start; }
.twocol > div:first-child { flex: 0 0 42%; }
'''

body = (cover
        + md('docs/01_architecture.md')
        + md('docs/02_tx_driver.md', tx_sim)
        + md('docs/03_rx_input_buffer.md', rx_sim)
        + md('docs/04_clock_tree.md', clk_sim)
        + link_ch + layout_ch + issues + appendix)
# number figures inside the design-doc chapters lightly: keep their alt text as captions
doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>16 x 16 Gb/s SerDes design report</title><style>{CSS}</style></head><body>{body}</body></html>'
out = os.path.join(HERE, 'serdes_16x16G_report.html')
open(out, 'w').write(doc)
print('wrote', out)
