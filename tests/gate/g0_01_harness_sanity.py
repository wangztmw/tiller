#!/usr/bin/env python3
"""G0-01 harness 判别力闸门 —— 零模型、零 GPU、<2 秒。

判据（每条都是一句"若失败则 harness 不可信"）：

  A. oracle = 100%           → 题库可解 + 判分口径与 gold 一致
  B. random ≈ 1/k 且落 CI    → 没有免费午餐
  C. always_first ≈ 1/k      → 题库位置无偏（均分答案），且位置偏置可观测
  D. empty = 0                → 空答案不给分
  E. garbage 解析失败率=100%  → 解析器不被自然语言胡说骗
  F. near_miss / letter_leak = 0 → 越界字母不被误当选项
  G. permute 后 oracle 不变    → 位置打乱不动摇正确性
  H. permute 后 always_first 不变、oracle(noise) 变化 → 位置偏置确实可测
  I. bootstrap CI 随 n 收缩    → CI 是真 CI，不是常数
  J. 两次评分逐字节相同        → 确定性（G4 跨模块对比的前提）

铁律：**A 不过时，先怀疑 harness，不是怀疑模型。**
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from harness import bench, policies  # noqa: E402

K = 4
N = 400
TOL = 0.045          # 1/k = 0.25，400 样本的 95% CI 半宽约 0.043


def main():
    fails = []

    def ck(name, cond, detail=""):
        if not cond:
            fails.append(name)
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{('  ' + detail) if detail else ''}")

    bank = bench.make_bank(n=N, k=K, seed=0)
    print(f"bank: n={N} k={K} hash={bench.bank_hash(bank)}  chance=1/{K}={1/K:.3f}")

    print("\nA–F 判别力矩阵（六种策略必须被分到六个不同的分数带）")
    got = {}
    for name in ("oracle", "random", "always_first", "empty", "garbage", "near_miss", "letter_leak"):
        resp = policies.ALL[name](bank) if name != "random" else policies.random_policy(bank)
        s = bench.summarize(bank, resp, n_boot=200)
        got[name] = s
        print(f"    {name:<13} acc={s['accuracy']:.3f}  ci=[{s['ci95'][0]:.3f},{s['ci95'][1]:.3f}]"
              f"  parse_fail={s['parse_fail_rate']:.0%}")

    ck("A oracle == 100%", got["oracle"]["accuracy"] == 1.0,
       f"({got['oracle']['accuracy']:.3f}) ← 不为1说明判分口径坏了")
    ck("B random ≈ 1/k", abs(got["random"]["accuracy"] - 1 / K) < TOL,
       f"({got['random']['accuracy']:.3f})")
    ck("C always_first ≈ 1/k", abs(got["always_first"]["accuracy"] - 1 / K) < TOL,
       f"({got['always_first']['accuracy']:.3f}) ← 偏离说明题库位置有偏")
    ck("D empty == 0", got["empty"]["accuracy"] == 0.0)
    ck("E garbage 全部解析失败", got["garbage"]["parse_fail_rate"] == 1.0,
       f"({got['garbage']['parse_fail_rate']:.0%})")
    ck("F1 near_miss == 0", got["near_miss"]["accuracy"] == 0.0)
    ck("F2 letter_leak(H) == 0", got["letter_leak"]["accuracy"] == 0.0,
       "(H 越界，k=4 时必须不算任何选项)")

    print("\nG–H 位置不变性 / 位置偏置可测性")
    pbank = bench.permute_bank(bank, seed=7)
    o2 = bench.summarize(pbank, policies.oracle(pbank), n_boot=50)
    f2 = bench.summarize(pbank, policies.always_first(pbank), n_boot=50)
    ck("G permute 后 oracle 仍 100%", o2["accuracy"] == 1.0, f"({o2['accuracy']:.3f})")
    ck("G' permute 后 always_first 仍 ≈ 1/k", abs(f2["accuracy"] - 1 / K) < TOL,
       f"({f2['accuracy']:.3f}) ← 均分答案使位置策略无法白拿分")

    # 系统性偏移（answer→answer+1）不是随机猜，所以准确率恰为 1−noise，不是 0.5+0.5/k。
    # 这条期望值我第一版写错成 0.625，是测试的错、不是代码的错 —— 记在 research 的 D 区。
    noisy = bench.summarize(pbank, policies.oracle(pbank, noise=0.5, seed=3), n_boot=50)
    ck("H 有偏 oracle(noise=.5) 掉到 ~0.500", abs(noisy["accuracy"] - 0.500) < 0.06,
       f"({noisy['accuracy']:.3f}) ← 证明'会做题但偏好位置'能被区分出来")

    print("\nI bootstrap CI 必须随 n 收缩")
    widths = []
    for n in (100, 400, 1600):
        b = bench.make_bank(n=n, k=K, seed=1)
        s = bench.summarize(b, policies.random_policy(b), n_boot=300)
        widths.append(s["ci_width"])
        print(f"    n={n:<5} ci_width={s['ci_width']:.4f}")
    ck("I CI 单调收缩", widths[0] > widths[1] > widths[2],
       f"({widths[0]:.3f} > {widths[1]:.3f} > {widths[2]:.3f})")

    print("\nK 严格模式必须堵住宽松模式的免费午餐（本关最值钱的测量）")
    for name in ("garbage", "near_miss"):
        resp = policies.ALL[name](bank)
        strict = bench.summarize(bank, resp, n_boot=100)
        lenient_ok = sum(bench.parse_choice(x, K, mode="lenient") is not None
                         for x in resp.values()) / len(resp)
        gap = lenient_ok - strict["parse_fail_rate"] * 0
        print(f"    {name:<10} strict_acc={strict['accuracy']:.3f} "
              f"lenient_parse_rate={lenient_ok:.0%}  → 严格模式消除了 {lenient_ok:.0%} 的假解析")
        ck(f"K {name} 严格模式得分为 0", strict["accuracy"] == 0.0,
           f"({strict['accuracy']:.3f}) ← 宽松解析会白给 {lenient_ok/K:.1%} 的分")
    print("    真实格式回归（这四种必须仍能解析，否则过严同样有害）")
    for s, want in [("B", 1), ("B.", 1), ("(B)", 1), ("答案：B", 1), ("B因为…", 1)]:
        ck(f"K' {s!r} 可解析", bench.parse_choice(s, K) == want)
    for s in ("Battery", "I think the answer is A."):
        ck(f"K'' {s!r} 必须拒绝", bench.parse_choice(s, K) is None)

    print("\nJ 确定性")
    r1 = bench.summarize(bank, policies.garbage(bank), n_boot=100)
    r2 = bench.summarize(bank, policies.garbage(bank), n_boot=100)
    same = json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    ck("J 两次汇总逐字节相同", same)

    print("\n" + "=" * 60)
    if fails:
        print(f"FAIL: {len(fails)} 项不达标 → harness 不可信，不许进 G2")
        for f in fails:
            print(f"  红: {f}")
        return 1
    print("PASS: harness 在零模型条件下已证明具备判别力")
    print("      但仍未做真实校准（需一个已知分数的 0.5B checkpoint，见 GATES.md G0-2）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
