# LEDGER —— 只追加，不修改

规则：任何写进 `README.md` / `docs/` / `research/` 的"已验证"，都必须能在这里找到一行。
写错了就在下面加一条更正行，**不要改旧行**（旧行的价值在于它没被改过）。

| 时间 | 命令 | 结果 | 环境 | commit |
|---|---|---|---|---|
| 2026-12-03T09:20 | `python3 src/ledger/compute_budget.py` | target 1.80e21 / total 2.85e21 / dense30 1.08e23 / 60.0x / N_e 3.87B | Darwin arm64, py3 stdlib | unstaged |
| 2026-12-03T09:20 | `python3 src/metric/lci.py --selftest` | SELFTEST OK（线性→1.000000，二次→2.000000，假线性→2.000 判 SUPER） | 同上 | unstaged |
| 2026-12-03T09:20 | `python3 src/metric/rho.py --selftest` | SELFTEST OK（四格判决可达，边界 0.500 过 / 1.149 不过，除零报错） | 同上 | unstaged |
| 2026-12-03T09:21 | `python3 tests/gate/g1_01_ledger_drift.py` | FAIL 3 项（e-记法量纲不一致 + 省钱倍数行缺失） | 同上 | unstaged |
| 2026-12-03T09:28 | `python3 tests/gate/g1_01_ledger_drift.py` | PASS（改为标准科学记数法 + docs/07 补齐"单模块""省钱倍数"两行） | 同上 | unstaged |
| 2026-12-03T09:30 | `bash tests/run.sh all` | 见下一条更正 | | |

## 更正
- 上表最后一行：`./tests/run.sh` 在 macOS 上返回 126（文件无执行位，且首版用了 bash4 的
  `;;&`）。已改：`chmod +x` + 去掉 bash4 语法。**改用 `bash tests/run.sh` 记录**，
  因为执行位在 git / 拷贝 / 压缩后不可靠。

| 2026-12-03T10:30 | `python3 tests/gate/g0_01_harness_sanity.py` | FAIL 2 项：E garbage 解析失败 60%(宽松解析把 "the answer" 的 A 当选项)、H 期望值写错(系统性偏移应为 1−noise=0.500 而非 0.625) | Darwin arm64, py3 stdlib | unstaged |
| 2026-12-03T10:40 | `python3 tests/gate/g0_01_harness_sanity.py` | PASS 全部 A–K；oracle 1.000 / random 0.253 / always_first 0.250 / 其余 0.000；宽松模式曾白给 garbage 10.0% | 同上 | unstaged |
| 2026-12-03T10:45 | `bash tests/run.sh all` | G0-01 已并入 gate 通配，见下一次提交 | 同上 | unstaged |

## 已验证的范围声明
"G0-1 通过"仅指：harness 在合成策略上具备判别力（oracle 100% / 垃圾 0% / 位置无偏 / CI 收敛）。
它**不**表示：真实模型的分数已校准（G0-2 阻塞于 0.5B checkpoint）。

"G1 通过"仅指：**账目算术自洽、测量器有判别力、文档与账本不漂移**。
它**不**表示：组合架构能打过稠密、ρ 能达标、线性在真实训练中成立。后三者目前零数据。
