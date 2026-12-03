# plan/ —— 意图层

**只回答一个问题：我要做什么、为什么、做到哪一步算成功。**
不写代码、不放命令输出、不写未验证的"事实"（那些去 `research/`）。

## 为什么 Tiller 的 plan 层和别的项目不一样

Tiller 每一关都可能得出"这条路走不通"的结论，因此每份计划**必须自带可证伪命令**。
一份写着"验证组合有效性"的计划属于不合格；合格的写法是
"跑 `tests/gate/g3_02_oracle_ceiling.py`，输出 `S_oracle/S_eq ≥ 0.75`"。

## 命名（强制）

```
<YYYYMMDD>T<HHMM>-<意图slug>.md
```

时间在前保证 `ls` 天然排序；slug 用动词起头。

## 模板

```markdown
---
status: active | blocked | done | dropped
gate: G0..G5                    # 本计划服务于哪一道门（见 tests/GATES.md）
created: 2026-12-03T09:00+08:00
updated: ...
depends_on: [plan/xxx.md]
research: [research/xxx.md]
---

## 目标（一句话，可验收）
## 非目标（防止发散）
## 证伪条件（什么现象出现就立即停手）
## 步骤
- [ ] …
## 验收标准（一条命令 + 期望输出）
## 当前状态 / 阻塞点
## 结论与去向（收尾回头写：结论→research/，代码→src/，判据→tests/gate/）
```

## 纪律

1. **同一时刻只有一个 `status: active`。** 新计划开工前，旧计划收尾或标 `blocked`。
2. **计划不许改历史。** 需求变了新建一份，旧的 `updated` 写"被 xxx 取代"。
3. **`gate` 字段是硬关联。** 本项目的每一分钱都对应某道门；没有 gate 的计划不许开工。
4. **死掉也要留尸检**：`status: dropped` + 一句死因。Tiller 的负结果和正结果一样值钱。
5. **消融算力要写进计划。** 任何"多跑 3 个 seed"都要显式记账（docs/07 §5 陷阱 2）。
