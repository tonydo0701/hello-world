"""Cycles and on-chip buffer traffic of WS / IS / OS arrays on GateFormer-T GEMMs.

C[M x N] = A[M x K] x B[K x N], INT8 operands, INT32 partial sums, R x C PE array,
with the tiling the RTL in rtl/ supports:

  WS : B tile (R x C) stationary; rows of A stream (M per tile); tiles over K and N.
       Partial sums leave the array after every K tile -> read-modify-write in the
       accumulator SRAM when K > R.
  IS : A tile (C rows x R) stationary; columns of B stream (N per tile); tiles over K and M.
       Same partial-sum traffic as WS, but along N.
  OS : C tile (R x C) stationary; K streams; tiles over M and N. Partial sums never
       leave the array; each output is written once. Needs K >= 2R-1 per tile or stalls.

Loads of the next stationary tile overlap the current tile (double buffering), so a
tile costs max(stream length, R) cycles for WS/IS and max(K, 2R-1) for OS, plus one
pipeline fill/drain (R + C) per GEMM. Traffic is in bytes: INT8 operands, 4-byte partial sums.
"""
from math import ceil

LAYERS = [  # (name, M, K, N, count per frame) for GateFormer-T (1201 tokens, d=192)
    ("QKV projection", 1201, 192, 576, 6),
    ("Q.K^T per head", 1201, 64, 301, 18),
    ("A.V per head", 1201, 301, 64, 18),
    ("Out projection", 1201, 192, 192, 6),
    ("FC1", 1201, 192, 768, 6),
    ("FC2", 1201, 768, 192, 6),
]


def ws(M, K, N, R, C):
    kt, nt = ceil(K / R), ceil(N / C)
    cyc = kt * nt * max(M, R) + R + C
    a = kt * nt * M * R                   # A re-read for every N tile
    b = K * N                             # each weight loaded once
    ps = (kt - 1) * nt * M * C * 4 * 2    # partial-sum read + write between K tiles
    out = nt * M * C * 4                  # final write
    return cyc, a + b + ps + out


def is_(M, K, N, R, C):
    kt, mt = ceil(K / R), ceil(M / C)
    cyc = kt * mt * max(N, R) + R + C
    a = M * K                             # each input loaded once
    b = kt * mt * N * R                   # B re-read for every M tile
    ps = (kt - 1) * mt * N * C * 4 * 2
    out = mt * N * C * 4
    return cyc, a + b + ps + out


def os_(M, K, N, R, C):
    mt, nt = ceil(M / R), ceil(N / C)
    cyc = mt * nt * max(K, 2 * R - 1) + R + C
    a = nt * M * K                        # A re-read for every N tile
    b = mt * K * N                        # B re-read for every M tile
    out = M * N * 4                       # written once, never read back
    return cyc, a + b + out


def main():
    for R in (16, 32):
        C = R
        print(f"\n=== {R}x{C} array, GateFormer-T, one frame (all 6 layers) ===")
        print(f"{'GEMM':16s} {'MACs':>9s} | {'WS util':>7s} {'IS util':>7s} {'OS util':>7s} |"
              f" {'WS MB':>6s} {'IS MB':>6s} {'OS MB':>6s}")
        tot = {"ws": [0, 0], "is": [0, 0], "os": [0, 0]}
        macs_all = 0
        for name, M, K, N, n in LAYERS:
            macs = M * K * N
            res = {"ws": ws(M, K, N, R, C), "is": is_(M, K, N, R, C), "os": os_(M, K, N, R, C)}
            u = {k: macs / (R * C * v[0]) for k, v in res.items()}
            print(f"{name:16s} {macs*n/1e6:8.1f}M | {u['ws']:7.0%} {u['is']:7.0%} {u['os']:7.0%} |"
                  f" {res['ws'][1]*n/2**20:6.1f} {res['is'][1]*n/2**20:6.1f} {res['os'][1]*n/2**20:6.1f}")
            for k in tot:
                tot[k][0] += res[k][0] * n
                tot[k][1] += res[k][1] * n
            macs_all += macs * n
        print(f"{'TOTAL':16s} {macs_all/1e6:8.1f}M | " +
              " ".join(f"{macs_all/(R*C*tot[k][0]):7.0%}" for k in ("ws", "is", "os")) + " | " +
              " ".join(f"{tot[k][1]/2**20:6.1f}" for k in ("ws", "is", "os")))
        print("time at 1 GHz (ms):  " +
              "  ".join(f"{k.upper()} {tot[k][0]/1e6:.2f}" for k in ("ws", "is", "os")))


if __name__ == "__main__":
    main()
