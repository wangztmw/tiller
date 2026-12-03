---
status: active
gate: G1
created: 2026-12-03T08:30+08:00
updated: 2026-12-03T09:30+08:00
depends_on: []
research: [research/20261203T0930-linear-is-architectural.md]
---

# 建立 Tiller 的四元控制结构并锁死算力账

## 目标（一句话，可验收）
让 `./tests/run.sh all` 全绿，且 `docs/07-compute.md` 里每一个算力数字都能由
`src/ledger/compute_budget.py` 复算出来——即"文档不再能自己编数字"。

## 非目标
- 不写任何模型代码（本关零模型）。
- 不选架构（60 根轴怎么切是 G2 的事）。
- 不做数据（G2/G4）。

## 证伪条件
- 若账本里"等算力稠密基线"算出来 > 6B ⇒ 说明 `k=60` 太保守，目标设定本身就偏了，
  需回头重设章程（当前结果 3.87B，未触发）。

## 步骤
- [x] 算力账本 `src/ledger/compute_budget.py`（含 overhead 五项 + 线性性证书）
- [x] 两个测量器：`src/metric/lci.py`（边际弹性）、`src/metric/rho.py`（双比值判决）
- [x] 三道 gate：账本防漂移 / 测量器判别力 / 账本确定性与恒等式
- [x] 四层 README（plan / research / src / tests）写在各自目录里
- [x] `tests/run.sh` 统一入口（macOS bash 3.2 兼容）
- [ ] G2 的 plan（切 60 根轴）——留给下一份计划

## 验收标准
```bash
./tests/run.sh all        # 期望：检查项全 PASS，末行 ALL GREEN
```
三条 gate 分别证明：文档数字不漂移、测量器有判别力、账本自洽且确定。

## 当前状态
G1 gate 全绿。**项目当前唯一的"已验证"事实是：算力账与测量代码是对的。**
关于"组合能不能打过等算力稠密 3.87B"——一个数据都还没有。

## 结论与去向
- 结论 → `research/20261203T0930-linear-is-architectural.md`
- 代码 → `src/ledger/`、`src/metric/`
- 判据 → `tests/gate/g1_0{1,2,3}_*.py`
- 下一步 → G2：在 6×20M 上测 oracle 路由天花板（见 tests/GATES.md）
