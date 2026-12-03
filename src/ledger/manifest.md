# ledger — 算力账目生成器

**入口**：`python3 src/ledger/compute_budget.py [--json]`
（`scripts/compute_budget.py` 是兼容 shim，指向这里）

## 职责
把"架构参数 → 算力 → 时间 → 美元 → 与稠密的比值"这条链算一遍，**只此一处**。
docs/ 与 research/ 里出现的任何 FLOPs/H100-h/USD 数字都必须能由本文件复算出来。

## 输入（全部集中在文件顶部常量区）
| 常量 | 值 | 含义 |
|---|---|---|
| `FLOPS_PER_PARAM_TOKEN` | 6.0 | Kaplan/Chinchilla 约定 |
| `TOKENS_PER_PARAM` | 20.0 | Chinchilla 最优 |
| `n0 / d0 / k` | 0.5B / 10B / 60 | 模块参数、模块 token、模块数 |
| `H100_PEAK_BF16 / MFU` | 989e12 / 0.40 | 硬件与效率假设 |
| `USD_PER_H100_HOUR` | 2.2 | 租用单价假设 |

## 输出（`--json` 为机器可读，供 tests/ 断言）
- `target_flops` / `overheads{}` / `total_flops`
- `dense_30b_chinchilla_flops`、`saving_vs_dense30`
- `equal_compute_dense_params`（=3.87B，**真对手**）、`equal_compute_dense_tokens`
- `ladder[]`（L0/L1/L2/L3）、`linearity_certificate[]`（k=6/20/60）

## 已知限制
- MFU 40% 是乐观值；真实小任务（0.5B×10B）MFU 常在 25–35%，成本要 ×1.3–1.6。
- 未计存储/网络/评测成本；`ablations_and_reruns = 0.5×target` 是经验拍数，不是实测。
- 治理模型推理按 8B 稠密计，若用 60B 级规划模型要重算（见 docs/05 §3）。

## 变更纪律
改任何常量 → 必须重跑 `python3 tests/run.sh`，其中 `g1_01_ledger_drift` 会检查
docs/07 的数字是否与脚本一致。
