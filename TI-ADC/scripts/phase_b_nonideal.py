"""Phase B: inject one non-ideality at a time and quantify its effect.

For each target (Fs in {56, 72, 100} GS/s, N in {6, 7, 8}) a reference
architecture is chosen ("min_cores": fewest cores whose SAR still meets timing),
then every experiment in ``ti_adc.sweeps.EXPERIMENTS`` is swept with all other
non-idealities off.  Mismatch items are averaged over several Monte-Carlo seeds.

Additional studies: comparator metastability (error rate vs speed), SAR timing
sensitivity, jitter-limited ENOB map, and a realistic combined scenario that
checks the error budget adds up.

Usage:  python scripts/phase_b_nonideal.py [--process 22FDSOI] [--out results/phase_b] [--quick]
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ti_adc import analytic as an  # noqa: E402
from ti_adc import architecture, process  # noqa: E402
from ti_adc import sweeps as S  # noqa: E402
from ti_adc.config import SarCoreParams  # noqa: E402
from ti_adc.reference import ideal_quantize  # noqa: E402
from ti_adc.sar import SarCore, sar_timing  # noqa: E402

FS_LIST = [56e9, 72e9, 100e9]
BITS = [6, 7, 8]
COLORS = {6: "tab:blue", 7: "tab:orange", 8: "tab:green"}


# ----------------------------------------------------------------- workers
def _work(args):
    base, key, x, seed = args
    return S.run_point(base, key, x, seed)


def fmt(v, digits=3):
    if v is None:
        return "-"
    if v == 0 or not math.isfinite(v):
        return f"{v:g}"
    return f"{v:.{digits}g}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--process", default="22FDSOI", choices=list(process.PRESETS))
    ap.add_argument("--out", default=os.path.join("results", "phase_b"))
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--quick", action="store_true", help="fewer points (smoke test)")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    proc = process.get(args.process)

    exps = S.EXPERIMENTS
    if args.quick:
        for e in exps:
            e.values = list(e.values)[::4]
            e.seeds = 1

    # ------------------------------------------------------------ targets
    targets = {}
    for fs in FS_LIST:
        for nb in BITS:
            a = architecture.pick(architecture.candidates(fs, nb, proc), "min_cores")
            targets[(fs, nb)] = (a, architecture.build_params(a, proc))

    # ------------------------------------------------------------ sweeps
    jobs, index = [], []
    for t, (a, base) in targets.items():
        for sd in range(1, 6):
            jobs.append((base, "ktc", None, sd))
            index.append((t, "_ideal", None, sd))
        for e in exps:
            for x in e.values:
                for sd in range(1, e.seeds + 1):
                    jobs.append((base, e.key, x, sd))
                    index.append((t, e.key, x, sd))
    print(f"running {len(jobs)} TI-ADC simulations on {args.workers} workers ...", flush=True)
    with ProcessPoolExecutor(args.workers) as ex:
        res = list(ex.map(_work, jobs, chunksize=8))

    raw: dict = {}
    for (t, key, x, sd), s in zip(index, res):
        raw.setdefault(t, {}).setdefault(key, {}).setdefault(x, []).append(s)

    data: dict = {}    # data[t][key] = dict(x=[], sim=[], an=[])
    for t, (a, base) in targets.items():
        f_in = S.F_IN_FRAC * base.fs  # analytic uses the nominal frequency
        data[t] = {"_ideal": S.mean_sndr(raw[t]["_ideal"][None])}
        for e in exps:
            xs = sorted(raw[t][e.key])
            sims = [S.mean_sndr(raw[t][e.key][x]) for x in xs]
            ans = []
            for x in xs:
                if e.analytic is None:
                    ans.append(None)
                    continue
                p = copy.deepcopy(base)
                e.apply(p, x)
                ans.append(e.analytic(p.synced(), x, f_in))
            data[t][e.key] = {"x": xs, "sim": sims, "an": ans}

    # tolerances
    tol: dict = {}
    for t, (a, base) in targets.items():
        f_in = S.F_IN_FRAC * base.fs
        ideal = data[t]["_ideal"]
        for e in exps:
            d = data[t][e.key]
            loss = [ideal - s for s in d["sim"]]
            lg = not (e.key in ("settle", "settle_red", "hd3", "hd2"))
            t05 = S.crossing(d["x"], loss, 3.01, e.worse_when_larger, log_x=lg)
            t1 = S.crossing(d["x"], loss, 1.0, e.worse_when_larger, log_x=lg)
            ta = None
            if e.analytic is not None:
                grid = (np.geomspace(min(d["x"]), max(d["x"]), 600) if lg
                        else np.linspace(min(d["x"]), max(d["x"]), 600))
                aloss = []
                for x in grid:
                    p = copy.deepcopy(base)
                    e.apply(p, x)
                    aloss.append(S.sqnr(base) - e.analytic(p.synced(), x, f_in))
                ta = S.crossing(list(grid), aloss, 3.01, e.worse_when_larger, log_x=lg)
            tol[(t, e.key)] = (t05, t1, ta)

    # ------------------------------------------------------------ report
    L: list[str] = []
    out = L.append
    out(f"# Phase B - one non-ideality at a time ({proc.name})\n")
    out("Test conditions: sine at -1 dBFS, f_in = 0.49 Fs (coherent), 256 samples per core, "
        "ENOB referred to full scale = (SNDR + 1 dB - 1.76)/6.02. Mismatch results are the "
        "Monte-Carlo ensemble (noise power averaged over seeds). Default sampling mode = "
        "two-level track-and-hold (N1 front-end phases).\n")

    out("## B.0 Reference architectures (fewest cores that meet SAR timing)\n")
    out("| Fs | N | N1 x N2 = M | fs_core | L2 T/H rate | ideal SNDR @ -1 dBFS | ideal ENOB |")
    out("|---|---|---|---|---|---|---|")
    for (fs, nb), (a, base) in targets.items():
        s = data[(fs, nb)]["_ideal"]
        out(f"| {fs/1e9:g} GS/s | {nb} | {a.n1} x {a.n2} = {a.m} | {a.fs_core/1e6:.1f} MS/s | "
            f"{a.subsampler_rate/1e9:.2f} GS/s | {s:.2f} dB | {S.enob_fs(s):.2f} |")
    out("")

    out("## B.1 Tolerance per non-ideality (alone) for 0.5-bit ENOB loss\n")
    out("Each cell: **simulated** value that costs 0.5 bit (SNDR -3 dB) / closed-form prediction "
        "/ value that costs 1 dB SNDR (a realistic per-item budget). '-' = not reached in the "
        "sweep range (i.e. harmless over the whole range).\n")
    for nb in BITS:
        out(f"### {nb}-bit\n")
        out("| Non-ideality | unit | " + " | ".join(f"{fs/1e9:g} GS/s" for fs in FS_LIST) + " |")
        out("|---|---|" + "---|" * len(FS_LIST))
        for e in exps:
            cells = []
            for fs in FS_LIST:
                t05, t1, ta = tol[((fs, nb), e.key)]
                sc = e.scale
                cells.append(f"**{fmt(t05 / sc if t05 else None)}** / "
                             f"{fmt(ta / sc if ta else None)} / {fmt(t1 / sc if t1 else None)}")
            out(f"| {e.title} | {e.unit} | " + " | ".join(cells) + " |")
        out("")
    out("For 'larger is better' items (Cs, settling time constants, L1 bandwidth) the value is the "
        "minimum required.\n")

    # agreement statistics
    errs = []
    for t in targets:
        for e in exps:
            d = data[t][e.key]
            for s, a_ in zip(d["sim"], d["an"]):
                if a_ is not None and s > 15 and data[t]["_ideal"] - s > 0.5:
                    errs.append(s - a_)
    errs = np.array(errs)
    out("## B.2 Simulation vs closed form\n")
    out(f"Over {errs.size} sweep points with a visible effect (>0.5 dB loss), simulated minus "
        f"predicted SNDR: mean {errs.mean():+.2f} dB, std {errs.std():.2f} dB, "
        f"95% within +/-{np.percentile(np.abs(errs), 95):.2f} dB. The residual spread is the "
        f"finite number of random draws (N1 = 4-16 phases for L1 skew/BW).\n")
    out("| Non-ideality | points | mean (sim - closed form) | mean abs |")
    out("|---|---|---|---|")
    for e in exps:
        ee = []
        for t in targets:
            d = data[t][e.key]
            ee += [s - a_ for s, a_ in zip(d["sim"], d["an"])
                   if a_ is not None and s > 15 and data[t]["_ideal"] - s > 0.5]
        if ee:
            out(f"| {e.title} | {len(ee)} | {np.mean(ee):+.2f} dB | {np.mean(np.abs(ee)):.2f} dB |")
    out("")

    # ------------------------------------------------------------ figures: sweeps @ 100G
    fs_plot = FS_LIST[-1]
    groups = {}
    for e in exps:
        groups.setdefault(e.group, []).append(e)
    for g, glist in groups.items():
        n = len(glist)
        cols = 3
        rows = math.ceil(n / cols)
        fig, axs = plt.subplots(rows, cols, figsize=(5 * cols, 3.8 * rows), squeeze=False)
        for ax, e in zip(axs.flat, glist):
            for nb in BITS:
                d = data[(fs_plot, nb)][e.key]
                xd = np.array(d["x"]) / e.scale
                ax.plot(xd, [S.enob_fs(s) for s in d["sim"]], "o", ms=4, color=COLORS[nb],
                        label=f"{nb}b sim")
                if any(v is not None for v in d["an"]):
                    ax.plot(xd, [S.enob_fs(v) if v is not None else np.nan for v in d["an"]], "-",
                            color=COLORS[nb], lw=1, alpha=0.8, label=f"{nb}b closed form")
                ax.axhline(nb - 0.5, color=COLORS[nb], ls=":", lw=0.7)
            if e.key not in ("settle", "settle_red", "hd3", "hd2"):
                ax.set_xscale("log")
            ax.set_title(e.title, fontsize=9)
            ax.set_xlabel(e.unit, fontsize=8)
            ax.set_ylabel("ENOB [bit]", fontsize=8)
            ax.set_ylim(0, 8.5)
            ax.grid(alpha=0.3, which="both")
            ax.tick_params(labelsize=7)
        axs.flat[0].legend(fontsize=6, ncol=2)
        for ax in list(axs.flat)[n:]:
            ax.axis("off")
        fig.suptitle(f"Phase B - {g}: ENOB vs non-ideality, Fs = {fs_plot/1e9:g} GS/s, f_in = 0.49 Fs "
                     f"(dotted: 0.5-bit loss)", fontsize=10)
        fig.tight_layout()
        fname = f"sweep_{g.lower().replace(' ', '_').replace('/', '')}.png"
        fig.savefig(os.path.join(args.out, fname), dpi=110)
        plt.close(fig)

    # tolerance vs Fs for timing-critical items
    fig, axs = plt.subplots(1, 3, figsize=(15, 4))
    for ax, key in zip(axs, ("jitter", "skew_l1", "bw_l2")):
        e = S.BY_KEY[key]
        for nb in BITS:
            ys = [tol[((fs, nb), key)][0] for fs in FS_LIST]
            ys1 = [tol[((fs, nb), key)][1] for fs in FS_LIST]
            ax.plot([fs / 1e9 for fs in FS_LIST], [y / e.scale if y else np.nan for y in ys], "o-",
                    color=COLORS[nb], label=f"{nb}b: 0.5-bit loss")
            ax.plot([fs / 1e9 for fs in FS_LIST], [y / e.scale if y else np.nan for y in ys1], "s--",
                    color=COLORS[nb], ms=3, alpha=0.7, label=f"{nb}b: 1 dB loss")
        ax.set_yscale("log")
        ax.set_xlabel("Fs [GS/s]")
        ax.set_ylabel(e.unit)
        ax.set_title(e.title, fontsize=9)
        ax.grid(alpha=0.3, which="both")
    axs[0].legend(fontsize=7)
    fig.suptitle("Maximum tolerable timing errors vs sampling rate (f_in = 0.49 Fs)")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "timing_tolerance_vs_fs.png"), dpi=110)
    plt.close(fig)

    # ------------------------------------------------------------ jitter map
    fig, ax = plt.subplots(figsize=(8, 5))
    f = np.linspace(1e9, 52e9, 300)
    for j in (10e-15, 25e-15, 50e-15, 100e-15, 200e-15):
        ax.plot(f / 1e9, [an.enob(an.snr_jitter(fi, j)) for fi in f], label=f"{j*1e15:g} fs rms")
    for fs in FS_LIST:
        ax.axvline(fs / 2e9, color="grey", ls=":", lw=0.8)
        ax.text(fs / 2e9, 9.6, f"Nyq. {fs/1e9:g}G", fontsize=7, ha="right", rotation=90)
    for nb in BITS:
        ax.axhline(nb, color=COLORS[nb], ls="--", lw=0.8)
    ax.set_ylim(2, 10)
    ax.set_xlabel("Input frequency [GHz]")
    ax.set_ylabel("Jitter-limited ENOB [bit]")
    ax.set_title("Jitter alone: ENOB ceiling vs input frequency")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "jitter_enob_ceiling.png"), dpi=110)
    plt.close(fig)

    # ------------------------------------------------------------ metastability
    out("## B.3 Comparator metastability: error rate vs speed\n")
    out("Synchronous SAR: each decision gets a fixed regeneration window t_regen; a decision is "
        "metastable if |V_cmp| < V_min = V_out exp(-t_regen / tau). Closed form "
        "P(metastable conversion) = 2 (V_min/LSB)(1 - 2^-N). Simulated on a stand-alone core "
        "with 400k uniformly distributed samples. 'random' mode: unresolved bit takes a random "
        "value (benign, <= ~1 LSB); 'stall' mode: that bit and all later bits are lost "
        "(sparkle code).\n")
    rng = np.random.default_rng(11)
    meta_rows = []
    nb = 8
    v = rng.uniform(-0.5, 0.5, 400_000)
    for k in range(0, 12, 1):
        frac = 2.0 ** -k
        row = {"frac": frac}
        for mode in ("random", "stall"):
            cp = SarCoreParams(n_bits=nb, fs_core=700e6, comp_budget_lsb_frac=frac)
            cp.nonideal.metastability = True
            cp.nonideal.metastability_mode = mode
            core = SarCore(cp, proc, np.random.default_rng(1))
            y = core.convert(v, np.random.default_rng(2))
            err = np.abs(y - ideal_quantize(v, nb, cp.v_ref)) / cp.lsb
            row[mode] = (core.last_meta.mean(), (err > 2.5).mean(), err.max())
        row["an"] = an.metastability_probability(frac * cp.lsb, cp.lsb, nb)
        row["t_comp"] = sar_timing(cp, proc).t_comp
        meta_rows.append(row)
    out("| V_min / LSB | t_comp per bit | P_meta sim | P_meta closed form | P(err > 2.5 LSB) random | "
        "P(err > 2.5 LSB) stall | max err stall |")
    out("|---|---|---|---|---|---|---|")
    for r in meta_rows:
        out(f"| 2^-{int(round(-math.log2(r['frac'])))} | {r['t_comp']*1e12:.0f} ps | {r['random'][0]:.2e} | "
            f"{r['an']:.2e} | {r['random'][1]:.1e} | {r['stall'][1]:.1e} | {r['stall'][2]:.0f} LSB |")
    out("")

    out("### Required comparator time for a target metastability rate\n")
    out("Extrapolated with the (validated) closed form. fs_core,max = synchronous SAR with that "
        "comparator window on every bit; an asynchronous SAR only needs it on the rare slow "
        "decision, which is the standard mitigation.\n")
    out("| Process | N | P_meta / conversion | t_regen / bit | t_comp / bit | SAR fs_core,max | "
        "metastable events per second at 100 GS/s |")
    out("|---|---|---|---|---|---|---|")
    meta_speed = {}
    for pname in process.PRESETS:
        pp = process.get(pname)
        for nb_ in BITS:
            for ptgt in (1e-2, 1e-6, 1e-9, 1e-12):
                cp = SarCoreParams(n_bits=nb_, fs_core=1e9)
                tr = an.regen_time_for_probability(ptgt, cp.lsb, nb_, pp.tau_comp, pp.v_comp_out)
                v_min = pp.v_comp_out * math.exp(-tr / pp.tau_comp)
                cp.comp_budget_lsb_frac = v_min / cp.lsb
                tm = sar_timing(cp, pp)
                meta_speed[(pname, nb_, ptgt)] = tm.fs_max
                out(f"| {pname} | {nb_} | {ptgt:.0e} | {tr*1e12:.0f} ps | {tm.t_comp*1e12:.0f} ps | "
                    f"{tm.fs_max/1e6:.0f} MS/s | {ptgt*100e9:.1e} |")
    out("")

    # metastability figure
    fig, ax = plt.subplots(figsize=(7, 4.5))
    fr = [r["frac"] for r in meta_rows]
    ax.loglog(fr, [r["random"][0] for r in meta_rows], "o", label="P_meta simulated")
    ax.loglog(fr, [r["an"] for r in meta_rows], "-", label="P_meta closed form")
    ax.loglog(fr, [max(r["stall"][1], 1e-7) for r in meta_rows], "s", label="P(|err|>2.5 LSB), stall mode")
    ax.set_xlabel("V_min / LSB (comparator resolves |Vin| >= V_min in its window)")
    ax.set_ylabel("Probability per conversion")
    ax.set_title(f"Comparator metastability, 8-bit SAR ({proc.name})")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "metastability.png"), dpi=110)
    plt.close(fig)

    # ------------------------------------------------------------ timing sensitivity
    out("## B.4 SAR speed sensitivity (8-bit core)\n")
    cp = SarCoreParams(n_bits=8, fs_core=1e9)
    base_fs = sar_timing(cp, proc).fs_max
    out(f"Nominal {proc.name} 8-bit SAR fs_core,max = {base_fs/1e6:.0f} MS/s. Change of max rate "
        f"when one process number moves by -30% / +30%:\n")
    out("| Parameter | -30% | +30% |")
    out("|---|---|---|")
    sens = []
    for name in ("t_logic", "t_comp0", "tau_comp", "tau_dac", "tau_track", "t_reset"):
        r_ = []
        for fct in (0.7, 1.3):
            pp = copy.deepcopy(proc)
            setattr(pp, name, getattr(pp, name) * fct)
            r_.append(sar_timing(cp, pp).fs_max / base_fs - 1)
        sens.append((name, r_))
        out(f"| {name} | {r_[0]*100:+.1f}% | {r_[1]*100:+.1f}% |")
    out("")
    fig, ax = plt.subplots(figsize=(7, 3.5))
    sens.sort(key=lambda s: abs(s[1][0]))
    for i, (name, r_) in enumerate(sens):
        ax.barh(i, r_[0] * 100, color="tab:green")
        ax.barh(i, r_[1] * 100, color="tab:red")
    ax.set_yticks(range(len(sens)))
    ax.set_yticklabels([s[0] for s in sens])
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlabel("Change of max SAR rate [%] (green: parameter -30%, red: +30%)")
    ax.set_title(f"8-bit SAR speed sensitivity ({proc.name})")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "sar_speed_sensitivity.png"), dpi=110)
    plt.close(fig)

    # ------------------------------------------------------------ realistic combined
    out("## B.5 Realistic combined scenario (does the budget add up?)\n")
    scen = {
        "jitter (source 40 fs + L1 30 fs)": "50 fs rms total",
        "L1 phase skew after calibration": "50 fs sigma",
        "core-level skew (no effect in T/H mode)": "1 ps sigma",
        "core gain mismatch after calibration": "0.2 % sigma",
        "comparator / core offset after calibration": "0.25 LSB sigma",
        "L2 T/H bandwidth = Fs, mismatch": "1 % sigma",
        "L1 buffer bandwidth": "1.5 x Fs (attenuation NOT equalised)",
        "buffer HD3 / HD2 at -1 dBFS": "-45 dBc / -55 dBc",
        "sampling cap": "CDAC total (2^N x 1 fF) -> kT/C on",
        "unit-cap mismatch": f"{proc.a_cap*100:g} %",
        "comparator noise": "0.3 LSB rms",
        "DAC settling / metastability": "on, at the design timing budget",
    }
    out("Assumed values (representative of a calibrated state-of-the-art design; all are "
        "parameters):\n")
    out("| Item | Value |")
    out("|---|---|")
    for k, v_ in scen.items():
        out(f"| {k} | {v_} |")
    out("")

    def realistic(p):
        p.clock.jitter_source_rms = 40e-15
        p.clock.jitter_l1_rms = 30e-15
        p.clock.skew_l1_sigma = 50e-15
        p.clock.skew_l2_sigma = 1e-12
        p.core_gain_sigma = 0.002
        p.core.nonideal.comp_offset_sigma = 0.25 * p.core.lsb
        p.buffer_l2.bandwidth = p.fs
        p.buffer_l2.bandwidth_mismatch_sigma = 0.01
        p.buffer_l1.bandwidth = 1.5 * p.fs
        a_ = S.amp(p)
        p.buffer_l1.hd3_coeff = -4 * 10 ** (-45 / 20) / a_ ** 2
        p.buffer_l1.hd2_coeff = 2 * 10 ** (-55 / 20) / a_
        p.core.nonideal.enable_ktc = True
        p.core.nonideal.cap_mismatch_sigma = proc.a_cap
        p.core.nonideal.comp_noise_rms = 0.3 * p.core.lsb
        p.core.nonideal.dac_settling_error = True
        p.core.nonideal.metastability = True
        return p

    def budget(p, f_in):
        """Closed-form budget. Front-end poles attenuate the signal by `att` dB: signal-
        independent noise loses `att` of SNR, signal-proportional errors (jitter, skew, gain /
        BW mismatch) are unaffected, and buffer harmonics (poles precede the nonlinearity)
        improve by 2*att (HD3) and 1*att (HD2)."""
        lsb, a_ = p.core.lsb, S.amp(p)
        cs = p.core.sampling_cap(p.process)
        att = -(an.buffer_attenuation_db(f_in, 1.5 * p.fs) + an.buffer_attenuation_db(f_in, p.fs))
        items = {
            "quantisation": S.sqnr(p) - att,
            "jitter": an.snr_jitter(f_in, 50e-15),
            "L1 skew": an.snr_skew(f_in, 50e-15, p.n1),
            "L2 BW mismatch": an.snr_bandwidth_mismatch(f_in, p.fs, 0.01, p.n1),
            "gain mismatch": an.snr_gain_mismatch(0.002, p.m),
            "offset mismatch": an.snr_offset_mismatch(0.25 * lsb, a_, p.m) - att,
            "HD3": 45.0 + 2 * att,
            "HD2": 55.0 + att,
            "kT/C": an.snr_white_noise(an.ktc_noise_rms(cs, p.process.temperature), a_) - att,
            "cap mismatch": an.snr_white_noise(an.cap_mismatch_noise_rms(proc.a_cap, p.core.n_bits, lsb), a_)
            - att,
            "comparator noise": an.snr_white_noise(0.3 * lsb, a_) - att,
        }
        return items, an.combine_db(*items.values())

    out("| Fs | N | f_in | simulated SNDR | ENOB | closed-form budget | top-3 contributors (SNR each) |")
    out("|---|---|---|---|---|---|---|")
    combined = {}
    for (fs, nb_), (a, base) in targets.items():
        for frac in (0.1, 0.49):
            p = realistic(copy.deepcopy(base))
            sims = []
            for sd in range(1, 6):
                q = copy.deepcopy(p)
                q.seed = sd
                from ti_adc.experiments import ti_sine
                sims.append(ti_sine(q.synced(), frac * fs, S.SAMPLES_PER_CORE, -S.BACKOFF_DB,
                                    seed=sd + 99).metrics.sndr_db)
            s = S.mean_sndr(sims)
            items, tot = budget(p, frac * fs)
            top = sorted(items.items(), key=lambda kv: kv[1])[:3]
            combined[(fs, nb_, frac)] = (s, tot, items)
            out(f"| {fs/1e9:g} GS/s | {nb_} | {frac:.2f} Fs | {s:.1f} dB | {S.enob_fs(s):.2f} | {tot:.1f} dB | "
                + ", ".join(f"{k} {v:.0f} dB" for k, v in top) + " |")
    out("")
    gaps = np.array([s_ - t_ for (s_, t_, _) in combined.values()])
    out(f"Simulated minus closed-form budget over all {gaps.size} cases: mean {gaps.mean():+.2f} dB, "
        f"max |gap| {np.abs(gaps).max():.2f} dB. DAC settling and metastability (random mode) are in "
        f"the simulation only; the rest of the gap is the finite random draw of N1 L1 phases.\n")

    # budget bar chart at Nyquist
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    for ax, fs in zip(axs, FS_LIST):
        labels = list(combined[(fs, 6, 0.49)][2].keys())
        w = 0.27
        for k_, nb_ in enumerate(BITS):
            items = combined[(fs, nb_, 0.49)][2]
            ax.bar(np.arange(len(labels)) + (k_ - 1) * w, [items[l_] for l_ in labels], w,
                   color=COLORS[nb_], label=f"{nb_}b")
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=8)
        ax.set_title(f"{fs/1e9:g} GS/s, f_in = 0.49 Fs", fontsize=9)
        ax.set_ylim(20, 90)
        ax.grid(alpha=0.3, axis="y")
    axs[0].set_ylabel("SNR of each error term [dB] (lower = worse)")
    axs[0].legend(fontsize=8)
    fig.suptitle("Error budget, realistic scenario (closed form)")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "error_budget_realistic.png"), dpi=110)
    plt.close(fig)

    out("## Figures\n")
    for fn in sorted(os.listdir(args.out)):
        if fn.endswith(".png"):
            out(f"- `{fn}`")
    out("")

    with open(os.path.join(args.out, "RESULTS.md"), "w") as fh:
        fh.write("\n".join(L))

    # machine-readable summary for the hand-written report
    summ = {
        "targets": {f"{fs/1e9:g}G_{nb}b": {"n1": a.n1, "n2": a.n2, "m": a.m, "fs_core": a.fs_core,
                                           "ideal_sndr": data[(fs, nb)]["_ideal"]}
                    for (fs, nb), (a, _) in targets.items()},
        "tolerance_05bit": {f"{fs/1e9:g}G_{nb}b:{k}": tol[((fs, nb), k)][0]
                            for (fs, nb) in targets for k in S.BY_KEY},
        "tolerance_1dB": {f"{fs/1e9:g}G_{nb}b:{k}": tol[((fs, nb), k)][1]
                          for (fs, nb) in targets for k in S.BY_KEY},
        "combined": {f"{fs/1e9:g}G_{nb}b_{fr}": {"sim": s, "budget": tot}
                     for (fs, nb, fr), (s, tot, _) in combined.items()},
        "meta_speed": {f"{k[0]}_{k[1]}b_{k[2]:.0e}": v for k, v in meta_speed.items()},
        "sim_vs_closed_form": {"mean": float(errs.mean()), "std": float(errs.std())},
    }
    with open(os.path.join(args.out, "summary.json"), "w") as fh:
        json.dump(summ, fh, indent=1)
    print("\n".join(L))


if __name__ == "__main__":
    main()
