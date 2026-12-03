# Tiller — 让 30B 的训练成本只等于 60 个 0.5B

> 舵（tiller）很小，但它决定整条船的航向。本项目要找的是那根舵：**用 O(1) 的参数与算力去控制 O(N) 的训练过程**，使总训练成本随参数量线性增长。

一句话现状：**理论闭环已完成（算力账目可复算），实验闭环未开始。第一关不是训模型，是在 6 个 20M 模块上测出"oracle 路由天花板"。**

---

## 1. 目标（已重述，见 docs/00-charter.md）

原始表述：30B 模型训练量 ≈ 0.5B × 60，性能 ≥ 稠密 30B 的一半。

重述后的可判定表述：

| 指标 | 定义 | 门槛 |
|---|---|---|
| `ρ₃₀` | 组合 30B / 稠密 30B（Chinchilla 600B tok）在同一 harness 上的分数比 | ≥ 0.50 |
| `ρ_eq` | 组合 30B / **等算力稠密 3.87B**（77.5B tok）的分数比 | **≥ 1.15** |
| `LCI` | 边际算力弹性 Δlog C / Δlog N，k ∈ {6,20,60} | ∈ [0.95, 1.15] |

`ρ_eq ≥ 1.15` 是本项目真正的生死线。理由见 §3 与 docs/01-theory.md §5：**照现在公开分数，`ρ₃₀ = 0.5` 大致等于、甚至低于等算力稠密 3.87B 的水平**——只达标 `ρ₃₀` 证明不了任何事。

## 2. 算力账（唯一真相：`scripts/compute_budget.py`）

```
per-module run (0.5B x 10B tok)     30.00e18 FLOPs
target: 60 modules                  1.80e21 FLOPs   <-- 0.5B x 60
  + ancestor_init                   30.00e18  ( 1.7%)
  + router                          24.00e18  ( 1.3%)
  + glue_seam_1pct                   2.70e18  ( 0.1%)
  + governor_inference              96.00e18  ( 5.3%)
  + ablations_and_reruns           900.00e18  (50.0%)
TOTAL                              2.85e21 FLOPs  = 2003 H100-h ≈ $4.4k
dense 30B Chinchilla (600B tok)    1.08e23 FLOPs  = 75834 H100-h ≈ $167k
saving vs dense 30B                    60.0x
EQUAL-COMPUTE dense baseline        3.87B params x 77.5B tokens   <-- 真对手
inference 60GB bf16 / 30GB int8, active 0.5B/token
```

## 3. 三个必须先内化的结论

1. **线性不是训练技巧，是架构性质。** Chinchilla 已把 D=20N 钉死，所以稠密模型必然 C∝N²。要 C∝N，只能让每个参数吃到的 token 数恒定 ⇒ 模型必须可切成 k 个可独立训练、事后可组合的部件。省钱倍数恰好等于模块数 k（k=60 就是这个 60）。
2. **等算力稠密 3.87B 是唯一诚实的对照组。** 1.8e21 FLOPs 刚好够买一个 Chinchilla-最优的 3.87B。如果组合系统打不过它，本项目的正确结论是"组合在这个预算下不划算"，而不是"我们拿到了 dense-30B 的一半"。
3. **决定生死的不是 30B 那次训练，而是 6 个模块上的 oracle 路由天花板。** 天花板先量，钱后花。

## 4. 文件地图（四层控制结构）

本项目沿用 `plan / research / src / tests` 四层，并按 Tiller 的核心逻辑做了三处改造：

1. **判定层拆成四份**：`gate/`（判据）+ `measure/`（可比性规程）+ `freeze/`（冻结清单）+ `fixtures/`（产物）。
   因为组合实验的失败极容易被误判成"架构不行"，实际是两次测量不可比。
2. **每份 plan 必须带 `gate` 字段与证伪命令**：没有对应门的计划不许开工。
3. **`src/` 的目录与算力账本逐行对应**：任何一行代码都能回答"它花的是哪笔钱"。

```
plan/        我要做什么        ← 每份带 gate 字段 + 可证伪命令（本关唯一 active）
research/    我确认了什么      ← 强制三档：事实 / 结论 / 估算(未实测)
src/         我实现了什么      ← ledger metric harness mod compose governor data
tests/       凭什么说它对      ← gate / measure / freeze / fixtures + GATES.md + LEDGER.md
```

接手顺序：`tests/GATES.md`（现在卡在哪关）→ `plan/` 最新 active → `research/` 最新结论 → 才看 `src/`。

```
docs/00-charter.md      目标、定义、对照、非目标
docs/01-theory.md       线性恒等式、组合差距分解、路由贝叶斯天花板、线性性证书
docs/02-architecture.md 60 根轴的选择、冗余预算、胶水层、推理三模式
docs/03-training.md     祖先分叉、锚点回放、双时间尺度、合并节奏
docs/04-data.md         能力标签、自标注路由、缝数据、难度标定
docs/05-governor.md     治理大模型四级控制面、成本预算
docs/06-gates.md        设计说明（可执行判据在 tests/GATES.md）
docs/07-compute.md      预算表（数字全部来自 src/ledger/compute_budget.py）
```

## 5. 现在能跑什么

```bash
bash tests/run.sh all          # G1 全绿 + G0-1 全绿：6 passed, 0 failed
python3 tests/gate/g0_01_harness_sanity.py   # 零模型证明 harness 有判别力（<2s）
python3 src/ledger/compute_budget.py       # 算力账（人读）
python3 src/ledger/compute_budget.py --json # 算力账（机器读）
python3 src/metric/rho.py --composed 58 --dense30 78 --dense-eq 49   # 验收判决
```

**已验证的只有四件事**：账目算术自洽、测量器能判别、文档数字不漂移、**harness 有判别力**
（oracle 100% / random 25.3% / 位置策略 25.0% / 垃圾 0%）。

**未验证**：真实模型分数是否校准（G0-2 阻塞于 0.5B checkpoint）；
"组合能不能打过等算力稠密 3.87B"——零数据。

下一关：G2 在 6×20M 上测 oracle 路由天花板（M2 本机可跑）。
G0-2 与 G2 的架构选型可并行，但 G2 的生产实验要等 G0-2 绿。
