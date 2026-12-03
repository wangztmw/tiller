---
status: active
gate: G0
created: 2026-12-03T10:00+08:00
updated: 2026-12-03T10:40+08:00
depends_on: [plan/20261203T0830-bootstrap-four-layer-and-ledger.md]
research: [research/20261203T1040-strict-parse-free-lunch.md]
---

# 在零模型条件下证明评测 harness 有判别力

## 目标（一句话，可验收）
让 `tests/gate/g0_01_harness_sanity.py` 全绿：六类合成策略必须被分到六个不同的分数带，
且严格解析把宽松解析白给的分全部堵住。

## 非目标
- 不做真实模型校准（需要 0.5B checkpoint，属 G0-2，等 L1 硬件）。
- 不做生成循环 / vLLM 接入（属 G2 前置）。
- 不做多选题、logprob 口径。

## 证伪条件
- 若 oracle ≠ 100% ⇒ harness 判分口径坏了，**停手修 harness，不许继续**。
- 若 always_first ≠ 1/k ⇒ 题库位置有偏，G2 的位置偏置结论全部无效，重造题库。

## 步骤
- [x] `src/harness/bench.py`：题库/指纹/打乱/解析/判分/位置画像/bootstrap
- [x] `src/harness/policies.py`：oracle / random / always_first / always_last / empty / garbage / near_miss / letter_leak
- [x] `tests/gate/g0_01_harness_sanity.py`：A–K 十一条判据
- [x] 严格解析取代宽松解析（发现免费午餐 10.0%）
- [ ] G0-2 真实校准（阻塞：需 0.5B checkpoint）

## 验收标准
```bash
python3 tests/gate/g0_01_harness_sanity.py
# 期望：PASS: harness 在零模型条件下已证明具备判别力
```
关键数字：oracle 1.000 / random 0.253 / always_first 0.250 / empty·garbage·near_miss·leak 全 0.000；
CI 宽度 0.170(n=100) > 0.080(n=400) > 0.044(n=1600)。

## 当前状态
G0-1 通过。**G0-2（真实校准）仍阻塞**，因此 G0 整体不算过关，
按 tests/GATES.md 规矩不得进 G2 的生产实验（但可先做 G2 的架构选型论文工作）。

## 结论与去向
- 结论 → `research/20261203T1040-strict-parse-free-lunch.md`
- 代码 → `src/harness/{bench,policies}.py`（manifest 已写）
- 判据 → `tests/gate/g0_01_harness_sanity.py`
