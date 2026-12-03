#!/usr/bin/env python3
"""G1-03 账本确定性闸门。

规则：**同一个账本跑两次必须逐字节相同**，且不得依赖时间/随机/环境。

为什么单独立一条：本项目所有"可比性"结论的基础是"同输入同输出"。
账本里一旦混进 datetime.now() 之类的东西，docs/ 的漂移测试会随机变红，
而人会把随机变红当成"测试不稳定"从而关掉它 —— 那就什么都保不住了。
"""
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
LEDGER = ROOT / "src" / "ledger" / "compute_budget.py"


def main():
    outs = [subprocess.run([sys.executable, str(LEDGER), "--json"],
                           capture_output=True, text=True, check=True).stdout
            for _ in range(2)]
    h = [hashlib.sha256(o.encode()).hexdigest()[:16] for o in outs]

    ok = h[0] == h[1]
    print(f"  [{'PASS' if ok else 'FAIL'}] 两次输出 sha256 前16位一致: {h[0]} vs {h[1]}")

    d = json.loads(outs[0])
    # 结构性断言：关键字段必须存在且为数值，防止有人把断言删成空壳
    required = ["target_flops", "total_flops", "dense_30b_chinchilla_flops",
                "equal_compute_dense_params", "saving_vs_dense30"]
    missing = [k for k in required if k not in d or not isinstance(d[k], (int, float))]
    print(f"  [{'PASS' if not missing else 'FAIL'}] 关键字段齐全 {missing or ''}")

    # 恒等式断言：total = target + overheads
    lhs = d["total_flops"]
    rhs = d["target_flops"] + sum(d["overheads"].values())
    same = abs(lhs - rhs) / lhs < 1e-12
    print(f"  [{'PASS' if same else 'FAIL'}] total = target + Σoverheads")

    # 恒等式断言：target = k · 6 · n0 · d0
    a = d["assumptions"]
    ident = abs(d["target_flops"] - a["k"] * 6 * a["module_params"] * a["module_tokens"]) / d["target_flops"] < 1e-12
    print(f"  [{'PASS' if ident else 'FAIL'}] target = k·6·n0·d0")

    # 恒等式断言：稠密 30B = 120·N²
    ident2 = abs(d["dense_30b_chinchilla_flops"] - 120 * a["final_params"] ** 2) / d["dense_30b_chinchilla_flops"] < 1e-12
    print(f"  [{'PASS' if ident2 else 'FAIL'}] dense30 = 120·N²")

    # 恒等式断言：等算力稠密 N_e = sqrt(C_t/120) 反代回去等于 C_t
    back = 120 * d["equal_compute_dense_params"] ** 2
    ident3 = abs(back - d["target_flops"]) / d["target_flops"] < 1e-9
    print(f"  [{'PASS' if ident3 else 'FAIL'}] 120·N_e² = C_target（等算力口径自洽）")

    if not (ok and not missing and same and ident and ident2 and ident3):
        print("\nFAIL")
        return 1
    print("\nPASS: 账本确定性 + 四条恒等式自洽")
    return 0


if __name__ == "__main__":
    sys.exit(main())
