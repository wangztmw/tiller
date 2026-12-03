#!/usr/bin/env python3
"""线性性证书（LCI）估计器。

本项目唯一的硬指标之一：边际算力弹性
    LCI = Δlog C_marg / Δlog N     期望 ∈ [0.95, 1.15]

为什么必须用边际而不是总量：固定开销（祖先、路由器、治理推理）摊薄后
会让 total 曲线看起来更线性。用边际曲线才能暴露"overhead 随 k 超线性"的假线性。

用法：
    python3 src/metric/lci.py --selftest
    python3 src/metric/lci.py --points "6:1.8e20,20:6.0e20,60:1.8e21"
"""
import argparse
import json
import math
import sys

LINEAR_BAND = (0.95, 1.15)
DENSE_EXPECTED = 2.0


def elasticity(points):
    """最小二乘斜率 d(log C)/d(log N)。points: [(N, C)]，至少 2 点。"""
    if len(points) < 2:
        raise ValueError("need >= 2 points")
    xs = [math.log(n) for n, _ in points]
    ys = [math.log(c) for _, c in points]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        raise ValueError("duplicate N values")
    return num / den


def marginal(points):
    """相邻点之间的局部弹性，用于发现曲率（哪一段开始超线性）。"""
    out = []
    for (n1, c1), (n2, c2) in zip(points, points[1:]):
        out.append({
            "from_N": n1, "to_N": n2,
            "elasticity": elasticity([(n1, c1), (n2, c2)]),
        })
    return out


def verdict(slope, band=LINEAR_BAND):
    lo, hi = band
    if slope < lo:
        return "SUB-LINEAR（比线性更省，检查是否漏算了开销，多半是算力账错）"
    if slope > hi:
        return "SUPER-LINEAR（线性是假的：固定开销随 k 超线性增长，先砍 overhead 再加 k）"
    return "LINEAR（通过）"


# 线性族 C = 120·N·n0 ；稠密族 C = 120·N²
def linear_family(n0=0.5e9, ks=(6, 20, 60)):
    return [(k * n0, 120.0 * (k * n0) * n0) for k in ks]


def dense_family(n0=0.5e9, ks=(6, 20, 60)):
    return [(k * n0, 120.0 * (k * n0) ** 2) for k in ks]


def _selftest():
    ok = True

    def check(name, got, want, tol=1e-6):
        nonlocal ok
        good = abs(got - want) <= tol
        ok = ok and good
        print(f"  [{'PASS' if good else 'FAIL'}] {name}: got {got:.6f}, want {want:.6f}")

    print("selftest: 估计器必须能把'已知线性'判为 1、'已知二次'判为 2")
    check("linear family elasticity", elasticity(linear_family()), 1.0)
    check("dense family elasticity", elasticity(dense_family()), DENSE_EXPECTED)

    print("selftest: 局部弹性应全部落在容差内（线性族无曲率）")
    for row in marginal(linear_family()):
        check(f"local {row['from_N']/1e9:.0f}B->{row['to_N']/1e9:.0f}B",
              row["elasticity"], 1.0)

    print("selftest: 判决逻辑")
    cases = [(0.7, "SUB"), (1.0, "LINEAR"), (1.6, "SUPER")]
    for slope, want in cases:
        got = verdict(slope)
        good = got.startswith(want)
        ok = ok and good
        print(f"  [{'PASS' if good else 'FAIL'}] verdict({slope}) = {got}")

    print("selftest: 假线性检测（overhead 随 k 二次增长时必须被抓住）")
    n0 = 0.5e9
    fake = []
    for k in (6, 20, 60):
        base = 120.0 * (k * n0) * n0
        fake.append((k * n0, base + 1e-9 * (k * n0) ** 2 * 1e30))  # 二次污染项
    slope = elasticity(fake)
    good = slope > LINEAR_BAND[1]
    ok = ok and good
    print(f"  [{'PASS' if good else 'FAIL'}] 污染后斜率 {slope:.3f} > {LINEAR_BAND[1]} → 应判 SUPER-LINEAR")

    print(("SELFTEST OK" if ok else "SELFTEST FAILED"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--points", help='逗号分隔的 N:C，如 "6:1.8e20,20:6e20,60:1.8e21"')
    ap.add_argument("--n0", type=float, default=0.5e9)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return _selftest()

    if a.points:
        pts = []
        for chunk in a.points.split(","):
            n_str, c_str = chunk.split(":")
            pts.append((float(n_str) * a.n0 if float(n_str) < 1000 else float(n_str), float(c_str)))
        slope = elasticity(pts)
    else:
        pts = linear_family(a.n0)
        slope = elasticity(pts)

    result = {
        "points": pts,
        "elasticity": slope,
        "marginal": marginal(pts),
        "verdict": verdict(slope),
        "band": LINEAR_BAND,
    }
    if a.json:
        print(json.dumps(result, indent=2))
        return 0 if LINEAR_BAND[0] <= slope <= LINEAR_BAND[1] else 1
    for p in pts:
        print(f"  N={p[0]/1e9:6.2f}B  C={p[1]:.3e}")
    print(f"LCI = {slope:.4f}  {verdict(slope)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
