"""Phase A: ideal SAR core and ideal TI-ADC sanity check.

For every (Fs, N) target the architecture (N1, N2, fs_core) is picked from the
feasible set (seeded random, as agreed), then with ALL non-idealities off:

1. the stand-alone SAR core is tested at its own fs_core,
2. the full TI-ADC is tested near Nyquist and across input frequency,
3. outputs are compared bit-for-bit with a textbook ideal quantiser,
4. every core inside the TI-ADC is analysed separately.

Usage:  PYTHONPATH=src python scripts/phase_a_ideal.py [--process 22FDSOI] [--out results/phase_a]
"""

from __future__ import annotations

import argparse
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ti_adc import analytic, architecture, metrics, process  # noqa: E402
from ti_adc.config import SarCoreParams  # noqa: E402
from ti_adc.experiments import core_sine, per_core_metrics, ti_sine  # noqa: E402

FS_LIST = [56e9, 72e9, 100e9]
BITS = [6, 7, 8]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--process", default="22FDSOI", choices=list(process.PRESETS))
    ap.add_argument("--out", default=os.path.join("results", "phase_a"))
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--samples-per-core", type=int, default=256)
    ap.add_argument("--n-freq", type=int, default=24)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    proc = process.get(args.process)

    lines: list[str] = []
    out = lines.append
    out(f"# Phase A - ideal model sanity check ({proc.name})\n")
    out("All non-idealities disabled. Expected: SNDR = 6.02N + 1.76 dB (ENOB = N) for the core "
        "and for the TI-ADC at every input frequency, outputs bit-identical to an ideal quantiser, "
        "and no interleaving spurs.\n")

    # ------------------------------------------------------------ architectures
    out("## 1. Architecture selection (seeded random pick from the feasible set)\n")
    out("| Fs | N | feasible splits | N1 x N2 = M | fs_core | L2 sub-sampler | SAR max rate | timing slack |")
    out("|---|---|---|---|---|---|---|---|")
    archs = {}
    for i, fs in enumerate(FS_LIST):
        for j, nb in enumerate(BITS):
            cands = architecture.candidates(fs, nb, proc)
            a = architecture.pick(cands, "random", args.seed + 10 * i + j)
            archs[(fs, nb)] = a
            out(f"| {fs/1e9:g} GS/s | {nb} | {len(cands)} | {a.n1} x {a.n2} = {a.m} | "
                f"{a.fs_core/1e6:.1f} MS/s | {a.subsampler_rate/1e9:.2f} GS/s | "
                f"{a.timing.fs_max/1e6:.0f} MS/s | {a.timing.slack*1e12:.0f} ps |")
    out("\nConstraints: 0.5 <= fs_core <= 1 GS/s, N1 in {2,4,8,16}, L2 sub-sampler <= 16 GS/s, "
        "synchronous SAR conversion must fit in 1/fs_core.\n")

    # ------------------------------------------------------------ SAR timing budget
    out("## 2. SAR core timing budget (per conversion)\n")
    out("| N | t_track | t_DAC/bit | t_comp/bit | t_logic/bit | t_bit | t_conv | max fs_core |")
    out("|---|---|---|---|---|---|---|---|")
    timings = {}
    for nb in BITS:
        t = architecture.sar_timing(SarCoreParams(n_bits=nb, fs_core=1e9), proc)
        timings[nb] = t
        out(f"| {nb} | {t.t_track*1e12:.0f} ps | {t.t_dac*1e12:.0f} ps | {t.t_comp*1e12:.0f} ps | "
            f"{t.t_logic*1e12:.0f} ps | {t.t_bit*1e12:.0f} ps | {t.t_conv*1e12:.0f} ps | "
            f"{t.fs_max/1e6:.0f} MS/s |")
    out("")

    # ------------------------------------------------------------ single core
    out("## 3. Stand-alone SAR core (ideal)\n")
    out("| N | fs_core | f_in | SNDR | ENOB | SFDR | ideal 6.02N+1.76 | bit-exact vs ideal quantiser |")
    out("|---|---|---|---|---|---|---|---|")
    core_sweeps = {}
    for nb in BITS:
        a = archs[(FS_LIST[-1], nb)]
        cp = SarCoreParams(n_bits=nb, fs_core=a.fs_core)
        for frac in (0.11, 0.49):
            r = core_sine(cp, proc, frac * cp.fs_core)
            out(f"| {nb} | {cp.fs_core/1e6:.1f} MS/s | {r.f_in/1e6:.1f} MHz | {r.metrics.sndr_db:.2f} dB | "
                f"{r.metrics.enob:.3f} | {r.metrics.sfdr_db:.1f} dB | {analytic.sqnr_ideal(nb):.2f} dB | "
                f"{'yes' if r.bit_exact else 'NO'} |")
        fr = np.linspace(0.01, 0.499, args.n_freq) * cp.fs_core
        core_sweeps[nb] = (cp.fs_core, [core_sine(cp, proc, f) for f in fr])
    out("")

    # ------------------------------------------------------------ TI-ADC
    out("## 4. Full TI-ADC (ideal), f_in near Nyquist\n")
    out("| Fs | N | M | f_in | SNDR | ENOB | SFDR | worst interleave spur | per-core ENOB (min/max) | bit-exact |")
    out("|---|---|---|---|---|---|---|---|---|---|")
    ti_nyq, ti_sweeps, all_exact, max_aerr = {}, {}, True, 0.0
    for (fs, nb), a in archs.items():
        p = architecture.build_params(a, proc, seed=args.seed)
        r = ti_sine(p, 0.49 * fs, args.samples_per_core)
        pcm = per_core_metrics(r, p)
        en = [c.enob for c in pcm]
        all_exact &= r.bit_exact
        ti_nyq[(fs, nb)] = (p, r)
        il = r.metrics.interleave_spur_dbc
        out(f"| {fs/1e9:g} GS/s | {nb} | {p.m} | {r.f_in/1e9:.3f} GHz | {r.metrics.sndr_db:.2f} dB | "
            f"{r.metrics.enob:.3f} | {r.metrics.sfdr_db:.1f} dB | {il:.1f} dBc | "
            f"{min(en):.2f} / {max(en):.2f} | {'yes' if r.bit_exact else 'NO'} |")
        fr = np.linspace(0.005, 0.499, args.n_freq) * fs
        sw = [ti_sine(p, f, args.samples_per_core) for f in fr]
        all_exact &= all(s.bit_exact for s in sw)
        max_aerr = max([max_aerr, r.analog_err] + [s.analog_err for s in sw])
        ti_sweeps[(fs, nb)] = sw
    out("")
    out("Interleave spurs are bins at k*Fs/M and k*Fs/M +/- f_in; with ideal channels they hold only "
        "quantisation noise (no tones).\n")

    out("## 5. ENOB across input frequency (DC to Nyquist)\n")
    out("| Fs | N | ENOB min | ENOB max | SNDR spread |")
    out("|---|---|---|---|---|")
    for (fs, nb), sw in ti_sweeps.items():
        e = [s.metrics.enob for s in sw]
        s_ = [s.metrics.sndr_db for s in sw]
        out(f"| {fs/1e9:g} GS/s | {nb} | {min(e):.3f} | {max(e):.3f} | {max(s_)-min(s_):.2f} dB |")
    out("")
    out(f"**All TI-ADC outputs bit-identical to the ideal quantiser: {'YES' if all_exact else 'NO'}** "
        f"(every sample of every run above).\n")
    out(f"Largest difference between the sampled analogue input and the ideal sine: "
        f"{max_aerr:.1e} V (floating-point rounding only; 1 LSB at 8 bit = {1/256:.1e} V).\n")
    out("Note: a full-scale sine through an ideal N-bit quantiser measures ~0.1-0.2 dB below "
        "6.02N+1.76 because the formula assumes the quantisation error is uniform; the bit-exact "
        "match shows this is the quantiser itself, not a modelling error.\n")

    # ------------------------------------------------------------ figures
    fig, axs = plt.subplots(3, 3, figsize=(14, 10), sharey=True)
    for ax, ((fs, nb), (p, r)) in zip(axs.flat, ti_nyq.items()):
        spec = metrics.spectrum_dbfs(r.output, p.core.v_ref)
        f = np.arange(spec.size) * fs / r.output.size
        ax.plot(f / 1e9, spec, lw=0.6)
        ax.set_title(f"Fs={fs/1e9:g} GS/s, N={nb}, M={p.m}\nSNDR={r.metrics.sndr_db:.2f} dB, "
                     f"ENOB={r.metrics.enob:.2f}", fontsize=9)
        ax.set_ylim(-140, 5)
        ax.grid(alpha=0.3)
    for ax in axs[-1]:
        ax.set_xlabel("Frequency [GHz]")
    for ax in axs[:, 0]:
        ax.set_ylabel("Power [dBFS]")
    fig.suptitle(f"Phase A: ideal TI-ADC output spectra, f_in ~ 0.49 Fs ({proc.name})")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "spectra_ti_ideal.png"), dpi=110)
    plt.close(fig)

    fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
    for nb, (fsc, sw) in core_sweeps.items():
        axs[0].plot([s.f_in / fsc for s in sw], [s.metrics.enob for s in sw], "o-", ms=3,
                    label=f"N={nb} core @ {fsc/1e6:.0f} MS/s")
    for (fs, nb), sw in ti_sweeps.items():
        axs[1].plot([s.f_in / fs for s in sw], [s.metrics.enob for s in sw], "o-", ms=3,
                    label=f"{fs/1e9:g} GS/s, N={nb}")
    for ax, title in zip(axs, ("Stand-alone SAR core", "TI-ADC")):
        for nb in BITS:
            ax.axhline(nb, color="k", lw=0.5, ls=":")
        ax.set_xlabel("f_in / f_s")
        ax.set_ylabel("ENOB [bit]")
        ax.set_ylim(5.5, 8.5)
        ax.set_title(title)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, ncol=2)
    fig.suptitle(f"Phase A: ENOB vs input frequency, all ideal ({proc.name})")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "enob_vs_fin_ideal.png"), dpi=110)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    parts = [("track", lambda t: t.t_track), ("DAC settle", lambda t: t.n_cycles * t.t_dac),
             ("comparator", lambda t: t.n_cycles * t.t_comp), ("logic", lambda t: t.n_cycles * t.t_logic),
             ("reset", lambda t: t.t_reset)]
    bottom = np.zeros(len(BITS))
    for name, fn in parts:
        v = np.array([fn(timings[nb]) for nb in BITS]) * 1e12
        ax.bar([str(nb) for nb in BITS], v, bottom=bottom, label=name)
        bottom += v
    for k, nb in enumerate(BITS):
        ax.text(k, bottom[k] + 15, f"{timings[nb].fs_max/1e6:.0f} MS/s max", ha="center", fontsize=8)
    ax.set_xlabel("Resolution N [bit]")
    ax.set_ylabel("Conversion time [ps]")
    ax.set_title(f"SAR core timing budget ({proc.name})")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "sar_timing_budget.png"), dpi=110)
    plt.close(fig)

    out("## Figures\n")
    out("- `spectra_ti_ideal.png` - TI-ADC spectra for all 9 targets")
    out("- `enob_vs_fin_ideal.png` - ENOB vs input frequency, core and TI-ADC")
    out("- `sar_timing_budget.png` - SAR conversion-time breakdown\n")

    with open(os.path.join(args.out, "REPORT.md"), "w") as fh:
        fh.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
