#!/usr/bin/env python3
"""
Tiller — compute ledger.  EVERY number quoted in docs/ must come from here.

Convention (Kaplan/Chinchilla):  C [FLOPs] = 6 * N [params] * D [tokens]
Dense-Chinchilla reference:      D = 20 * N   ->  C_dense(N) = 120 * N^2

Three quantities matter and are constantly confused:
  target   C_t  = k * 6 * n0 * d0        (linear-cost composition: k modules of n0 params, d0 tokens each)
  dense    C_d  = 120 * N^2              (dense model of the SAME final size N, Chinchilla-optimal)
  equal    C_e  = C_t                    (the dense model you could have bought with the same money)
                 -> N_e = sqrt(C_t / 120)
The third one is the honest baseline. Report against it or the result is unfalsifiable.

Usage:  python3 scripts/compute_budget.py [--json]
"""
import json
import math
import sys

FLOPS_PER_PARAM_TOKEN = 6.0
TOKENS_PER_PARAM = 20.0          # Chinchilla-optimal
H100_PEAK_BF16 = 989e12          # dense bf16 TFLOPS ~989
DEFAULT_MFU = 0.40
USD_PER_H100_HOUR = 2.2


def c_train(params, tokens):
    return FLOPS_PER_PARAM_TOKEN * params * tokens


def c_dense_chinchilla(n_final, tpp=TOKENS_PER_PARAM):
    return FLOPS_PER_PARAM_TOKEN * n_final * (tpp * n_final)


def equal_compute_dense(c_budget, tpp=TOKENS_PER_PARAM):
    """Dense model (Chinchilla-optimal) purchasable with the same FLOPs."""
    n = math.sqrt(c_budget / (FLOPS_PER_PARAM_TOKEN * tpp))
    return n, tpp * n


def gpu_hours(flops, mfu=DEFAULT_MFU, peak=H100_PEAK_BF16):
    return flops / (peak * mfu) / 3600.0


def human(flops):
    for unit, exp in (("e24", 24), ("e21", 21), ("e18", 18), ("e15", 15), ("e12", 12)):
        if flops >= 10 ** exp:
            return f"{flops / 10 ** exp:.2f}x10^{exp}"
    return f"{flops:.2e}"


def main():
    k = 60                # number of independently trained modules
    n0 = 0.5e9            # params per module
    d0 = 20.0 * n0        # tokens per module (10B)  -> each module is a Chinchilla-optimal 0.5B run
    N = k * n0            # final working size = 30B

    C_module = c_train(n0, d0)
    C_target = k * C_module
    C_dense30 = c_dense_chinchilla(N)
    N_e, D_e = equal_compute_dense(C_target)

    # ---- overheads: what actually gets spent on top of the 60 module runs ----
    over = {}
    over["ancestor_init"] = c_train(n0, d0)                 # 0.5B once, all modules branch from it
    over["router"] = c_train(20e6, 200e9)                   # ~20M router, 200B routing tokens
    over["glue_seam_1pct"] = c_train(0.01 * N, 1.5e9)       # 300M connective tissue, ~1.5B seam tokens
    gov_calls, gov_tok_per_call, gov_params = 1_000_000, 2_000, 8e9
    over["governor_inference"] = c_train(gov_params, gov_calls * gov_tok_per_call)
    over["ablations_and_reruns"] = 0.5 * C_target           # you WILL rerun; budget half again
    C_total = C_target + sum(over.values())

    # ---- prototype ladder ----
    ladder = []
    for name, kk, nn, dd in [
        ("L0 local  6 x 20M  x 0.2B tok", 6, 20e6, 0.2e9),
        ("L1 local  6 x 50M  x 1.0B tok", 6, 50e6, 1.0e9),
        ("L2 cloud  6 x 0.5B x 10B tok ", 6, 0.5e9, 10e9),
        ("L3 cloud 60 x 0.5B x 10B tok ", 60, 0.5e9, 10e9),
    ]:
        c = kk * c_train(nn, dd)
        ladder.append({
            "name": name, "k": kk, "params_total": kk * nn, "tokens_total": kk * dd,
            "flops": c, "h100_hours": gpu_hours(c),
            "usd": gpu_hours(c) * USD_PER_H100_HOUR,
        })

    # ---- linearity certificate: d log C / d log N must be ~1.0 ----
    lci = []
    for kk in (6, 20, 60):
        n = kk * n0
        c = kk * C_module                      # linear family: C = 120 * N * n0
        c_de = 120 * n * n                     # dense family
        lci.append({"k": kk, "N": n, "C_linear": c, "C_dense": c_de, "ratio": c_de / c})

    out = {
        "assumptions": {
            "flops_per_param_token": FLOPS_PER_PARAM_TOKEN,
            "tokens_per_param": TOKENS_PER_PARAM,
            "module_params": n0, "module_tokens": d0, "k": k, "final_params": N,
            "h100_peak_bf16": H100_PEAK_BF16, "mfu": DEFAULT_MFU, "usd_per_h100_hour": USD_PER_H100_HOUR,
        },
        "module_train_flops": C_module,
        "target_flops": C_target,
        "overheads": over,
        "total_flops": C_total,
        "dense_30b_chinchilla_flops": C_dense30,
        "saving_vs_dense30": C_dense30 / C_target,
        "equal_compute_dense_params": N_e,
        "equal_compute_dense_tokens": D_e,
        "total_h100_hours": gpu_hours(C_total),
        "total_usd": gpu_hours(C_total) * USD_PER_H100_HOUR,
        "wallclock_hours_at_32_gpu": gpu_hours(C_total) / 32,
        "wallclock_hours_at_64_gpu": gpu_hours(C_total) / 64,
        "dense30_h100_hours": gpu_hours(C_dense30),
        "dense30_usd": gpu_hours(C_dense30) * USD_PER_H100_HOUR,
        "inference_bf16_gb": N * 2 / 1e9,
        "active_params_per_token": n0,
        "ladder": ladder,
        "linearity_certificate": lci,
    }

    if "--json" in sys.argv:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return

    w = 30
    print("=" * 74)
    print("TILLER COMPUTE LEDGER")
    print("=" * 74)
    print(f"{'per-module run (0.5B x 10B)':<{w}} {human(C_module):>14} FLOPs")
    print(f"{'target: 60 modules':<{w}} {human(C_target):>14} FLOPs   <-- 0.5B x 60")
    print("-" * 74)
    for kk, v in over.items():
        print(f"  + {kk:<26} {human(v):>14} FLOPs  ({100 * v / C_target:5.1f}% of target)")
    print(f"{'TOTAL (with overheads)':<{w}} {human(C_total):>14} FLOPs")
    print("=" * 74)
    print(f"{'dense 30B Chinchilla':<{w}} {human(C_dense30):>14} FLOPs")
    print(f"{'saving vs dense 30B':<{w}} {C_dense30 / C_target:>13.1f}x")
    print(f"{'EQUAL-COMPUTE dense baseline':<{w}} {N_e / 1e9:>13.2f}B params x {D_e / 1e9:.1f}B tokens")
    print("-" * 74)
    print(f"{'total H100-hours':<{w}} {gpu_hours(C_total):>14.0f}  (@MFU {DEFAULT_MFU:.0%})")
    print(f"{'total USD':<{w}} {'$' + format(gpu_hours(C_total) * USD_PER_H100_HOUR, ',.0f'):>14}")
    print(f"{'wall clock @32 / @64 GPU':<{w}} {gpu_hours(C_total) / 32:>10.1f}h / {gpu_hours(C_total) / 64:.1f}h")
    print(f"{'dense 30B for comparison':<{w}} {gpu_hours(C_dense30):>10.0f}h  ${gpu_hours(C_dense30) * USD_PER_H100_HOUR:,.0f}")
    print(f"{'inference (bf16)':<{w}} {N * 2 / 1e9:>13.0f} GB   active/token {n0 / 1e9:.1f}B")
    print("=" * 74)
    print("PROTOTYPE LADDER")
    for r in ladder:
        print(f"  {r['name']}  C={human(r['flops']):>10}  {r['h100_hours']:>7.1f} H100-h  ${r['usd']:>7,.0f}")
    print("=" * 74)
    print("LINEARITY CERTIFICATE  (ratio must grow like k, not like k^2)")
    for r in lci:
        print(f"  k={r['k']:>2}  N={r['N'] / 1e9:>5.1f}B  C_lin={human(r['C_linear']):>9}  "
              f"C_dense={human(r['C_dense']):>9}  dense/linear={r['ratio']:>5.1f}x")


if __name__ == "__main__":
    main()
