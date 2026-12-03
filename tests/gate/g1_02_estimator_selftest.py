#!/usr/bin/env python3
"""G1-02 估计器自检闸门。

规则：**在还没有数据之前，先证明"算这个指标的代码"是对的。**
（同源经验：Loomer 的三策略判别测试 —— 先证明验证器有判别力，再谈模型。）

本闸门断言：
1. lci.py 能把已知线性族判为 1.000、已知二次族判为 2.000；
2. lci.py 能抓住"overhead 随 k 二次增长"的假线性；
3. rho.py 的四个判决格子都可达，边界值不放过；
4. 两个脚本的 selftest 退出码为 0。
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "metric"))

import lci  # noqa: E402
import rho  # noqa: E402


def main():
    fails = []

    def check(name, cond, detail=""):
        if not cond:
            fails.append(name)
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{('  ' + detail) if detail else ''}")

    print("1) LCI 估计器判别力")
    check("线性族 → 1.000", abs(lci.elasticity(lci.linear_family()) - 1.0) < 1e-9)
    check("稠密族 → 2.000", abs(lci.elasticity(lci.dense_family()) - 2.0) < 1e-9)
    contaminated = [(n, c + 1e-9 * n ** 2 * 1e30) for n, c in lci.linear_family()]
    check("假线性被抓住", lci.elasticity(contaminated) > lci.LINEAR_BAND[1])
    check("少于 2 点必须报错", _raises(lambda: lci.elasticity([(1, 1)])))
    check("重复 N 必须报错", _raises(lambda: lci.elasticity([(1, 1), (1, 2)])))

    print("2) rho 判决矩阵")
    check("ACCEPT", rho.verdict(60, 80, 45)["verdict"] == "ACCEPT")
    check("ACCEPT-WEAK", rho.verdict(40, 82, 30)["verdict"] == "ACCEPT-WEAK")
    check("REJECT-SELF-DECEPTION", rho.verdict(40, 70, 48)["verdict"] == "REJECT-SELF-DECEPTION")
    check("REJECT", rho.verdict(30, 80, 50)["verdict"] == "REJECT")
    check("rho30 边界 0.500 判过", rho.verdict(40.0, 80.0, 1.0)["pass_rho30"] is True)
    check("rho_eq 1.149 判不过", rho.verdict(57.45, 200.0, 50.0)["pass_rho_eq"] is False)
    check("baseline=0 报错", _raises(lambda: rho.rho(10, 0)))

    print("3) 子进程 selftest 退出码")
    for script in ("src/metric/lci.py", "src/metric/rho.py"):
        r = subprocess.run([sys.executable, str(ROOT / script), "--selftest"],
                           capture_output=True, text=True)
        check(f"{script} --selftest rc=0", r.returncode == 0)

    if fails:
        print(f"\nFAIL: {len(fails)} 项不达标")
        return 1
    print("\nPASS: 测量代码在拿到数据之前已被证明可用")
    return 0


def _raises(fn):
    try:
        fn()
    except Exception:
        return True
    return False


if __name__ == "__main__":
    sys.exit(main())
