"""harness — 评测地基（纯 CPU / 标准库，零 GPU 依赖）。

设计约束（来自 src/README.md 纪律 1）：
    本模块不许 import torch / transformers 之类的任何东西。
    理由：G0 的全部判据必须在没有模型、没有 GPU 的机器上能跑。

Item 是 dict，字段固定：
    id       : str       唯一标识（进 freeze 清单）
    question : str       题干
    options  : list[str] 选项文本，顺序即位置
    answer   : int       gold 选项下标

为什么 Item 用 dict 而不是 dataclass：
    产物要直接 json.dump 进 tests/fixtures/，dict 省掉一层序列化。
"""
import hashlib
import json
import random

# ---------------------------------------------------------------- item bank

def make_bank(n=400, k=4, seed=0, answer_balance=True):
    """合成题库。answer_balance=True 时各位置答案数完全均分。

    为什么必须均分：任何"猜某个固定选项"的策略都必须在本题库上得到恰好 1/k。
    若题库位置分布不均，"always-A" 策略会白拿分，G0 的位置偏置检测就失效。
    """
    rng = random.Random(seed)
    bank = []
    for i in range(n):
        if answer_balance:
            gold = i % k
        else:
            gold = rng.randrange(k)
        opts = [f"opt-{i}-{j}" for j in range(k)]
        bank.append({
            "id": f"synthetic-{seed}-{i:04d}",
            "question": f"synthetic question {i}",
            "options": opts,
            "answer": gold,
        })
    return bank


def bank_hash(bank):
    """题库指纹。任何一次分数对比前都必须先比这个。"""
    payload = json.dumps(bank, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(payload).hexdigest()[:16]


def permute_bank(bank, seed=0):
    """打乱每个 item 的选项顺序，并同步修正 answer 下标。

    用途：检测"位置偏置"。正确实现的 harness 在 permute 前后对 oracle 策略
    应给出完全相同分数；而一个"总是选第一个选项"的策略分数应保持不变（因为它本来
    就靠位置拿分），但一个"真的会做题但偏好某位置"的策略分数会变 —— 这正是我们
    要能观测到的东西。
    """
    rng = random.Random(seed)
    out = []
    for it in bank:
        order = list(range(len(it["options"])))
        rng.shuffle(order)
        out.append({
            "id": it["id"],
            "question": it["question"],
            "options": [it["options"][j] for j in order],
            "answer": order.index(it["answer"]),
        })
    return out


# ---------------------------------------------------------------- parsing

LETTERS = "ABCDEFGH"


def _is_ascii_alpha(ch):
    """只有 ASCII 字母才算"粘在选项后面"，CJK 不算。

    否则 "B因为…" 这种中文模型的正常输出会被判格式违规 —— 过严和过松一样有害。
    """
    return ch.isascii() and ch.isalpha()


def letter(index):
    return LETTERS[index] if index < len(LETTERS) else f"#{index}"


def parse_choice(response, n_options, mode="strict"):
    """把模型输出解析成选项下标。解析不出来 → None（计为错误，不是跳过）。

    mode="strict"（默认，进分数的唯一口径）：
        只接受**首字符**是合法选项字母，且其后紧跟非字母字符。
        接受："B" / "b" / "B." / "(B)" / "B: 因为…"  —— 注意 "B因为" 不接受（CJK 视为非字母）。
        不接受："I think the answer is A."  —— 这是格式违规，必须计错。

    mode="lenient"（仅用于诊断，不进分数）：
        在前 16 字符里找第一个合法字母。

    为什么默认严格（本文件最重要的一条设计决定）：
        宽松解析会把 "I think the answer is unclear." 里的 A 当成答案，
        于是一个完全不会做题的策略白拿 1/k 分。宁可把格式违规判错并**报告出来**，
        也不要让垃圾文本有免费午餐。
        若 lenient − strict 的差很大，说明问题在 prompt 格式（该修 prompt），
        而不是判分（不该放宽判分）。

    实测（G0-01）：宽松模式让 garbage 策略拿到 10.0% 准确率（n=400，k=4），
    严格模式为 0.0%。这条差异就是"免费午餐"的具体金额。
    """
    if not isinstance(response, str):
        return None
    s = response.strip()
    if not s:
        return None

    first = s[0].upper()
    idx = LETTERS.find(first)
    if idx != -1:
        # 首字符是字母：必须是合法下标，且后面不能紧跟另一个字母（防 "Battery…"）
        if idx < n_options and (len(s) == 1 or not _is_ascii_alpha(s[1])):
            return idx
        if mode == "strict":
            return None

    if mode == "strict":
        # 允许前缀标点："(B)" / "（B）" / "答案：B"  但都要在 4 字符内出现单字母
        head = s[:4].upper()
        for pos, ch in enumerate(head):
            j = LETTERS.find(ch)
            if j != -1 and j < n_options:
                rest = head[pos + 1:]
                if not rest or not _is_ascii_alpha(rest[0]):
                    return j
        return None

    head = s[:16].upper()
    for ch in head:
        j = LETTERS.find(ch)
        if j != -1 and j < n_options:
            return j
    return None


# ---------------------------------------------------------------- scoring

def score_items(bank, responses):
    """responses: {item_id: str}  →  逐项结果列表。"""
    if len(responses) != len(bank):
        raise ValueError(f"responses {len(responses)} != bank {len(bank)}")
    rows = []
    for it in bank:
        raw = responses.get(it["id"])
        pred = parse_choice(raw, len(it["options"]))
        rows.append({
            "id": it["id"],
            "answer": it["answer"],
            "pred": pred,
            "raw": raw,
            "correct": pred == it["answer"],
            "parse_fail": pred is None,
        })
    return rows


def accuracy(rows):
    if not rows:
        return 0.0
    return sum(r["correct"] for r in rows) / len(rows)


def position_profile(rows, n_options):
    """每个位置的被选次数 + 该位置上的正确率。

    用途：位置偏置检测。一个健康的 harness + 健康模型，被选分布应相对平坦；
    一个 always-first 策略会给出 100% 集中在位置 0。
    """
    chosen = [0] * n_options
    right = [0] * n_options
    total = [0] * n_options
    for r in rows:
        if r["pred"] is not None:
            chosen[r["pred"]] += 1
        total[r["answer"]] += 1
        if r["correct"]:
            right[r["answer"]] += 1
    return {
        "chosen": chosen,
        "gold_count": total,
        "acc_by_position": [(right[i] / total[i]) if total[i] else None
                            for i in range(n_options)],
        "chosen_share": [c / len(rows) if rows else 0.0 for c in chosen],
    }


def bootstrap_ci(rows, n_boot=1000, alpha=0.05, seed=0):
    """准确率的 bootstrap 置信区间。G4 的 rho_eq 判定必须用 CI 下界。"""
    if not rows:
        return (0.0, 0.0, 0.0)
    rng = random.Random(seed)
    vals = [r["correct"] for r in rows]
    n = len(vals)
    accs = []
    for _ in range(n_boot):
        s = 0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        accs.append(s / n)
    accs.sort()
    lo = accs[int(alpha / 2 * n_boot)]
    hi = accs[int((1 - alpha / 2) * n_boot) - 1]
    return (accuracy(rows), lo, hi)


def summarize(bank, responses, n_boot=1000):
    rows = score_items(bank, responses)
    acc, lo, hi = bootstrap_ci(rows, n_boot=n_boot)
    k = len(bank[0]["options"]) if bank else 0
    return {
        "n": len(rows),
        "accuracy": acc,
        "ci95": [lo, hi],
        "ci_width": hi - lo,
        "chance": 1.0 / k if k else None,
        "parse_fail_rate": sum(r["parse_fail"] for r in rows) / len(rows) if rows else 1.0,
        "bank_hash": bank_hash(bank),
        "position": position_profile(rows, k),
    }
