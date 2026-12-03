#!/usr/bin/env python3
"""ρ 判决器：把章程 §2 的验收逻辑写成可执行代码。

两个比值，一个防自欺闸门：
    rho30 = S(composed) / S(dense 30B)       用户目标 ≥ 0.50
    rho_eq = S(composed) / S(equal-compute 3.87B)   真闸门 ≥ 1.15

判决矩阵（这是本项目的核心政治判断，不是统计学）：

    rho_eq ≥ 1.15        rho30 ≥ 0.5
    ──────────────────────────────────────────────────────────
    ✓                    ✓        ACCEPT（双达标，可以对外讲）
    ✓                    ✗        ACCEPT-WEAK（科学上成立，故事没讲够）
    ✗                    ✓        REJECT-SELF-DECEPTION（打不过本来就能买到的模型）
    ✗                    ✗        REJECT

为什么 REJECT-SELF-DECEPTION 必须存在：见 docs/00-charter.md §4。

用法：
    python3 src/metric/rho.py --selftest
    python3 src/metric/rho.py --composed 58.0 --dense30 78.0 --dense-eq 49.0
"""
import argparse
import json
import sys

THR_30 = 0.50
THR_EQ = 1.15


def rho(score_composed, score_baseline):
    if score_baseline <= 0:
        raise ValueError("baseline score must be > 0")
    return score_composed / score_baseline


def verdict(s_c, s30, s_eq, thr30=THR_30, threq=THR_EQ):
    r30 = rho(s_c, s30)
    req = rho(s_c, s_eq)
    ok30, okeq = r30 >= thr30, req >= threq
    if ok30 and okeq:
        tag = "ACCEPT"
    elif okeq:
        tag = "ACCEPT-WEAK"
    elif ok30:
        tag = "REJECT-SELF-DECEPTION"
    else:
        tag = "REJECT"
    return {
        "composed": s_c, "dense30": s30, "dense_eq": s_eq,
        "rho30": r30, "rho_eq": req,
        "pass_rho30": ok30, "pass_rho_eq": okeq,
        "verdict": tag,
    }


def _selftest():
    ok = True

    def exp(name, args, want_tag, want_r=None, want_req=None):
        nonlocal ok
        r = verdict(*args)
        good = r["verdict"] == want_tag
        if want_r is not None:
            good = good and abs(r["rho30"] - want_r) < 1e-9
        if want_req is not None:
            good = good and abs(r["rho_eq"] - want_req) < 1e-9
        ok = ok and good
        print(f"  [{'PASS' if good else 'FAIL'}] {name}: {r['verdict']} "
              f"(rho30={r['rho30']:.3f}, rho_eq={r['rho_eq']:.3f})")

    print("selftest: 判决矩阵四个格子都必须可达")
    exp("双达标",      (60, 80, 45), "ACCEPT", 0.75, 60 / 45)
    exp("科学成立故事不够", (40, 82, 30), "ACCEPT-WEAK", 40 / 82, 40 / 30)
    exp("自欺（打不过等算力基线）", (40, 70, 48), "REJECT-SELF-DECEPTION", 40 / 70, 40 / 48)
    exp("双不达标",    (30, 80, 50), "REJECT", 0.375, 0.6)

    print("selftest: 边界值必须按 >= 收紧，不许四舍五入放过")
    r = verdict(0.5 * 80, 80, 1.0)          # rho30 恰好 0.5
    good = r["pass_rho30"] is True
    ok = ok and good
    print(f"  [{'PASS' if good else 'FAIL'}] rho30==0.50 判过")
    r = verdict(1.149 * 50, 200, 50)        # rho_eq 恰好 1.149
    good = r["pass_rho_eq"] is False
    ok = ok and good
    print(f"  [{'PASS' if good else 'FAIL'}] rho_eq==1.149 判不过")

    print("selftest: 除零必须显式报错，不许静默 inf")
    try:
        rho(10, 0)
        ok = False
        print("  [FAIL] baseline=0 未报错")
    except ValueError:
        print("  [PASS] baseline=0 → ValueError")

    print(("SELFTEST OK" if ok else "SELFTEST FAILED"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--composed", type=float)
    ap.add_argument("--dense30", type=float, default=78.0)
    ap.add_argument("--dense-eq", type=float, default=49.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return _selftest()
    if a.composed is None:
        ap.print_help()
        return 2

    r = verdict(a.composed, a.dense30, a.dense_eq)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"S(composed)={r['composed']:.1f}  S(dense30)={r['dense30']:.1f}  S(eq)={r['dense_eq']:.1f}")
        print(f"rho30 = {r['rho30']:.3f}  (>= {THR_30}) {'PASS' if r['pass_rho30'] else 'FAIL'}")
        print(f"rho_eq= {r['rho_eq']:.3f}  (>= {THR_EQ}) {'PASS' if r['pass_rho_eq'] else 'FAIL'}")
        print(f"VERDICT: {r['verdict']}")
    return 0 if r["verdict"].startswith("ACCEPT") else 1


if __name__ == "__main__":
    sys.exit(main())
