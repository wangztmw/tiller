# 线性是架构性质，不是训练技巧——且 ρ30=0.5 是弱目标

## 0. 环境
macOS Darwin arm64 / Python 3.x 标准库 / 2026-12-03 / 无外部依赖
复跑：`python3 src/ledger/compute_budget.py`、`python3 tests/gate/g1_03_ledger_determinism.py`

## 1. 事实

### F1 算力账本（`src/ledger/compute_budget.py`）
> $ python3 scripts/compute_budget.py
> ```
> per-module run (0.5B x 10B)       30.00e18 FLOPs
> target: 60 modules                 1.80e21 FLOPs
>   + ancestor_init                  30.00e18  ( 1.7%)
>   + router                         24.00e18  ( 1.3%)
>   + glue_seam_1pct                  2.70e18  ( 0.1%)
>   + governor_inference             96.00e18  ( 5.3%)
>   + ablations_and_reruns          900.00e18  (50.0%)
> TOTAL                              2.85e21 FLOPs
> dense 30B Chinchilla              108.00e21 FLOPs
> saving vs dense 30B                   60.0x
> EQUAL-COMPUTE dense baseline    3.87B params x 77.5B tokens
> total H100-hours                      2003  (@MFU 40%)
> total USD                           $4,407
> dense 30B for comparison           75834h  $166,835
> ```

### F2 恒等式自洽（`tests/gate/g1_03_ledger_determinism.py`）
> 6/6 PASS：`total = target + Σoverheads`、`target = k·6·n0·d0`、
> `dense30 = 120·N²`、`120·N_e² = C_target`、两次输出 sha256 一致。

### F3 测量器判别力（`tests/gate/g1_02_estimator_selftest.py`）
> 线性族弹性 = 1.000000，稠密族弹性 = 2.000000，
> 人为注入二次开销后弹性 → 2.000 并被判 SUPER-LINEAR。

## 2. 结论

**C1（由 F1+F2）省钱倍数恒等于模块数 k。**
`C_dense/C_lin = N/n0 = k`。k=60 ⇒ 60×。这不是巧合：目标里的"60"就是省钱倍数本身。
意义：想要 100× 就把模块切到 0.3B，而不是换训练技巧。

**C2（纯推导 + F3 支撑）稠密族无法线性，无论训练方法多好。**
Chinchilla 把 `D=20N` 钉死 ⇒ 任何"每参数参与每次更新"的架构必然 `C∝N²`。
要 `C∝N` 等价于"每参数梯度步数恒定" ⇒ 只能部件化 + 事后组合。
**推论：MoE/分支架构是被目标函数逼出来的，不是设计偏好。**

**C3（由 F1）组合族与稠密 30B 的信息摄入量完全相同**：都是 600B token、30B 参数、20 tok/param。
所以差异只可能来自"梯度是否跨模块流动"。项目核心问题因此可一句话定义：
**联合梯度流带来的能力，有多少能被"独立训练+组合"追回？**

**C4（由 F1，估算支撑）`ρ30 = 0.5` 是弱目标。**
1.8e21 FLOPs 的等算力稠密 = 3.87B×77.5B，是一个 Chinchilla-最优的 3.9B 模型。
若"稠密 30B 的一半"≈25–42 分，而正常 3.9B ≈45–52（见 §3 E1），
则命中 `ρ30=0.5` 的系统很可能**打不过本来就能直接买到的模型**。
⇒ 真正的验收闸门必须是 `ρ_eq ≥ 1.15`，且两者冲突时以 `ρ_eq` 为准。

**C5（由 F1）overhead 是真实威胁，不是细节。**
不含消融时 overhead 占 target 的 8.4%；含消融 58%。
其中治理模型推理 5.3% 最易被忽略。任何"控制面"若随 k 超线性膨胀，
边际弹性会 > 1.15 ⇒ 线性是假的（F3 已验证这条检测有效）。

## 3. 估算（未实测，仅量级）
- **E1** 稠密 30B 综合分 ≈ 75–83；Chinchilla-最优 30B ≈ 50–58；等算力 3.87B ≈ 45–52；
  现代 3B（超训）MMLU ≈ 65。来源：公开榜单区间，**误差量级 ±20%，本项目零实测**。
  用途：仅支撑 C4 的量级判断，不得用于验收。
- **E2** 0.5B×10B tok 单模块在 H100 上 MFU 25–35%（不是 40%）。
  若取 30%，总成本 ×1.33 ≈ $5.9k。

## 4. 假设与死路
- **H1** oracle 路由下单 k 模块组合能拿 ≥0.75·S_eq。验证：G2 的 6×20M 实验。
- **H2** 缝数据 + 0.1% 胶水能收窄 Δ_seam ≥50%。验证：G3。
- **H3** 60 个独立训练靠"祖先同源 + 锚点回放"保持同盆地。验证：G3 的 Δ_interf 随 k 曲线。
- **D0**（已否决）"用更好的优化器/更多数据把稠密 30B 训便宜" —— 改常数不改指数，与 C2 冲突。

## 5. 沉淀
- 代码 → `src/ledger/compute_budget.py`、`src/metric/{lci,rho}.py`
- 判据 → `tests/gate/g1_01..03`
- 待办 → G2：`S_oracle` 天花板实验（6×20M，M2 本机可跑）
