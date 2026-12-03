#!/usr/bin/env python3
"""G1-01 算力账防漂移闸门。

规则（来自 docs/07 §7）：**禁止在文档里手写算力数字而不来自脚本**。
本测试把"文档里的数字"与"脚本算出来的数字"对撞；任何一侧单独改动都会红。

为什么这条测试值钱：整个项目的说服力建立在"30B 只花 0.5B×60"这一句上。
如果文档数字和账本脚本各走各的，项目会在三个月后变成一个无法复算的传说。
"""
import json
import math
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
LEDGER = ROOT / "src" / "ledger" / "compute_budget.py"
DOC = ROOT / "docs" / "07-compute.md"


def run_ledger():
    out = subprocess.run([sys.executable, str(LEDGER), "--json"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def main():
    if not DOC.exists():
        print(f"FAIL: 缺少 {DOC}")
        return 1
    text = DOC.read_text()
    d = run_ledger()
    a = d["assumptions"]

    def e(x):
        """标准科学记数法：尾数落在 [1,10) 的 e-记法，与文档写法一致。"""
        exp = int(math.floor(math.log10(x)))
        return f"{x / 10 ** exp:.2f}e{exp}"

    checks = [
        ("模块数 k",            str(a["k"]),                        "60"),
        ("每模块参数 n0",       f"{a['module_params'] / 1e9:.1f}B",  "0.5B"),
        ("每模块 token d0",     f"{a['module_tokens'] / 1e9:.0f}B",  "10B"),
        ("单模块算力",          e(d["module_train_flops"]),        None),
        ("target 算力",         e(d["target_flops"]),              None),
        ("总算力（含 overhead）", e(d["total_flops"]),              None),
        ("稠密 30B 算力",       e(d["dense_30b_chinchilla_flops"]), None),
        ("省钱倍数",            f"{d['saving_vs_dense30']:.1f}x",  None),
        ("等算力稠密参数",      f"{d['equal_compute_dense_params'] / 1e9:.2f}B", None),
        ("等算力稠密 token",    f"{d['equal_compute_dense_tokens'] / 1e9:.1f}B", None),
        ("总 H100-hours",       f"{d['total_h100_hours']:,.0f}",   None),
        ("总美元",              f"${d['total_usd']:,.0f}",         None),
        ("稠密 30B H100-hours", f"{d['dense30_h100_hours']:,.0f}", None),
        ("稠密 30B 美元",       f"${d['dense30_usd']:,.0f}",       None),
        ("推理显存 bf16",       f"{d['inference_bf16_gb']:.0f} GB", None),
        ("L3 样机 H100-h",      f"{d['ladder'][3]['h100_hours']:,.0f}", None),
    ]

    fails = []
    for label, _, _unused in checks:
        pass

    print(f"账本 vs {DOC.relative_to(ROOT)}")
    for label, want, _ in checks:
        present = want.replace(" GB", "") in text.replace(" GB", "") if label.endswith("bf16") else want in text
        mark = "PASS" if present else "FAIL"
        if not present:
            fails.append((label, want))
        print(f"  [{mark}] {label:<22} {want}")

    # 反向检查：文档里的 overhead 占比之和必须与脚本一致
    over_pct = sum(d["overheads"].values()) / d["target_flops"] * 100
    want = f"{over_pct:.0f}%"
    ok = want in text
    print(f"  [{'PASS' if ok else 'FAIL'}] overhead 合计占比{'':<7} {want}（含消融 50%）")
    if not ok:
        fails.append(("overhead 占比", want))

    if fails:
        print(f"\nFAIL: {len(fails)} 个数字漂移 —— 文档与账本不再一致")
        for label, want in fails:
            print(f"  缺: {label} = {want}")
        print("修法：重跑 scripts/compute_budget.py，把新表贴回 docs/07 §1/§2（不许手改单个数字）")
        return 1

    print("\nPASS: 文档与账本一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
