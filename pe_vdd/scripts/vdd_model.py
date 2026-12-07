"""First-order VDD scaling of the INT4 / INT8 PE from the measured TT (0.70 V) point.

Model (as requested):
  dynamic power  P_dyn  = C_eff * V^2 * f       (quadratic in V at fixed f)
  leakage power  P_leak = I_leak * V            (linear in V)
  speed          f_max  proportional to V

Measured at TT, 0.70 V, 1 GHz, gate-level activity (pe_vdd/build/so{4,8}_TT.rpt):
"""
V0 = 0.70
PE = {  # bits: (dynamic W at 1 GHz, leakage W, setup slack ps at 1 GHz)
    4: (1.289e-04 + 4.616e-05, 3.428e-08, 470.7),
    8: (2.240e-04 + 1.217e-04, 7.026e-08, 259.4),
}


def point(bits, v, f_rule):
    dyn0, leak0, slack = PE[bits]
    fmax0 = 1e3 / (1000.0 - slack)               # GHz at 0.70 V
    f = (fmax0 if f_rule == "fmax" else 1.0) * v / V0   # GHz, linear in V
    p_dyn = dyn0 * (v / V0) ** 2 * f              # dyn0 was measured at 1 GHz
    p_leak = leak0 * v / V0
    e_mac = (p_dyn + p_leak) / (f * 1e9)          # J per MAC (one MAC per cycle)
    return f, p_dyn + p_leak, p_leak, e_mac


def main():
    vs = [0.80, 0.75, 0.70, 0.65, 0.60, 0.55, 0.50, 0.45, 0.40]
    for rule, title in (("1g", "clock scaled from 1 GHz at 0.70 V"),
                        ("fmax", "clock scaled from each PE's own Fmax at 0.70 V")):
        print(f"\n=== {title} ===")
        print(f"{'VDD':>5} | {'f4 GHz':>6} {'P4 uW':>7} {'E4 pJ':>6} {'TOPS/W':>6} | "
              f"{'f8 GHz':>6} {'P8 uW':>7} {'E8 pJ':>6} {'TOPS/W':>6} | {'E8/E4':>5} {'E/E(0.7)':>8}")
        for v in vs:
            r4, r8 = point(4, v, rule), point(8, v, rule)
            e_ref = point(8, V0, rule)[3]
            print(f"{v:5.2f} | {r4[0]:6.2f} {r4[1]*1e6:7.1f} {r4[3]*1e12:6.3f} {2/(r4[3]*1e12):6.1f} | "
                  f"{r8[0]:6.2f} {r8[1]*1e6:7.1f} {r8[3]*1e12:6.3f} {2/(r8[3]*1e12):6.1f} | "
                  f"{r8[3]/r4[3]:5.2f} {r8[3]/e_ref:8.3f}")


if __name__ == "__main__":
    main()
