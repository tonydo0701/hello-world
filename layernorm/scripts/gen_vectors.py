"""Golden vectors for the LayerNorm unit, from gateformer/int_ops.py.
Usage: python3 scripts/gen_vectors.py OUTDIR [--rows N] [--seed S]"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "gateformer"))
from int_ops import i_layernorm, requant, dyadic, quantize, scale_for, LN_FRAC

D, LANES, B_W = 192, 4, 24


def edge_rows():
    r = [np.zeros(D), np.full(D, 5), np.full(D, -128), np.full(D, 127),
         np.tile([127, -128], D // 2), np.zeros(D), np.zeros(D), np.full(D, 3)]
    r[5][17] = 127                      # single spike
    r[6][::2] = 1                       # tiny variance
    r[7][0] = 4                         # variance from one element
    return [np.asarray(x, dtype=np.int64) for x in r]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--rows", type=int, default=120)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--peak", type=float, default=120.0, help="output value of the largest |acc|; >127 forces clipping")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    rows = edge_rows()
    while len(rows) < a.rows:
        std = rng.choice([0.5, 3, 20, 60, 200])
        rows.append(np.clip(np.round(rng.normal(rng.uniform(-40, 40), std, D)), -128, 127).astype(np.int64))
    x = np.stack(rows)

    g = 1 + rng.normal(0, 0.2, D); b = rng.normal(0, 0.3, D)
    sg = scale_for(np.abs(g).max())
    gq = quantize(g, sg)
    bq = quantize(b, sg * 2 ** -LN_FRAC, bits=32)
    assert np.abs(bq).max() < 2 ** (B_W - 1)

    # identity used by the hardware: sum(c^2) // D == D*sum(x^2) - sum(x)^2
    c = D * x - x.sum(1, keepdims=True)
    assert np.array_equal((c * c).sum(1) // D, D * (x * x).sum(1) - x.sum(1) ** 2)

    acc = i_layernorm(x, gq, bq)
    m = a.peak / np.abs(acc).max()
    M, sh = dyadic(m)
    assert 1 <= sh <= 40, sh
    exp = requant(acc, m)

    os.makedirs(a.out, exist_ok=True)
    pack = lambda v, w: "".join(format(int(e) & (2 ** w - 1), f"0{w // 4}x") for e in reversed(v))
    with open(f"{a.out}/in.hex", "w") as f:
        for row in x:
            for k in range(0, D, LANES):
                f.write(pack(row[k:k + LANES], 8) + "\n")
    with open(f"{a.out}/exp.hex", "w") as f:
        for row in exp:
            for k in range(0, D, LANES):
                f.write(pack(row[k:k + LANES], 8) + "\n")
    with open(f"{a.out}/g.hex", "w") as f:
        for k in range(0, D, LANES):
            f.write(pack(gq[k:k + LANES], 8) + "\n")
    with open(f"{a.out}/b.hex", "w") as f:
        for k in range(0, D, LANES):
            f.write(pack(bq[k:k + LANES], B_W) + "\n")
    with open(f"{a.out}/cfg.hex", "w") as f:
        f.write(f"{len(rows):x}\n{M:x}\n{sh:x}\n")
    clipped = int(((exp == 127) | (exp == -128)).sum())
    print(f"{len(rows)} rows, M={M} sh={sh}, output range [{exp.min()}, {exp.max()}], {clipped} clipped values")


if __name__ == "__main__":
    main()
