# harness — 评测地基

**入口**：`src/harness/bench.py`（判分）、`src/harness/policies.py`（合成策略）
**判据**：`tests/gate/g0_01_harness_sanity.py`

## 职责
提供所有 `S(...)` 分数的唯一来源。任何研究结论里的"分数"都必须出自本模块，
否则不可比。纯 CPU + 标准库，零 GPU 依赖。

## 核心设计决定：严格解析（strict parsing）
| 模式 | 用途 | 行为 |
|---|---|---|
| `strict` | **进分数的唯一口径** | 只接受首字符为合法选项字母；`"I think the answer is A."` 判 None |
| `lenient` | **仅诊断，不进分数** | 前 16 字符找第一个合法字母 |

理由：宽松模式让 `garbage` 策略（自然语言胡说）在 n=400/k=4 上白拿 **10.0%** 准确率
（40% 的条目被假解析，其中 1/4 撞对）。严格模式为 **0.0%**。

若实模型的 `lenient − strict` 差距大 ⇒ **修 prompt 格式**，不许放宽判分。

## 已有能力
- `make_bank(n,k,seed)` 合成题库，答案位置严格均分（位置策略无法白拿分）
- `bank_hash` 题库指纹 / `permute_bank` 位置打乱（同步修正 gold）
- `score_items` 逐项判分 + `parse_fail` 标记
- `position_profile` 位置偏置画像（被选分布 + 按位置正确率）
- `bootstrap_ci` bootstrap 95% CI（G4 判定必须用 CI 下界）
- `summarize` 一键汇总（含 bank_hash，跨实验比分的先决条件）

## 已知限制（未实现，别当成有了）
- **没有真实模型后端**：`bench` 只吃"已生成的回答文本"，不含生成循环。
  接模型时要新增 `runner.py`（vLLM / HF 两套），且必须固定 temperature=0 为主表。
- **没有多选/多答案题型**、没有 logprob 口径（`normalized_by_length` 待做）。
- **没有真实校准**：G0 的第二半（与已知 0.5B 公开分数对比，差 <3 分）需要真实 checkpoint，
  见 `tests/GATES.md` G0-2。当前只通过了 G0-1（harness 自身判别力）。
- CI 是朴素 bootstrap（iid 假设）；同题干多子问题时不适用，需 cluster bootstrap。
