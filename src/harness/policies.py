"""policies — 合成答题策略。

用途：**在还没有任何模型的情况下，证明 harness 有判别力。**

这是把 Loomer 的"三策略判别测试"搬到评测层：
    oracle      → 必须 100%（证明题库可解、判分口径与 gold 一致）
    random      → 必须≈1/k（证明没有免费午餐 / 奖励泄漏）
    always_first→ 必须≈1/k（证明题库位置无偏，且能观测位置偏置）
    empty       → 必须 0（证明空答案不给分）
    garbage     → 必须 0（证明解析器不被垃圾文本骗）
    near_miss   → 必须 0（答"接近但不完整"的解析必须失败）

若 oracle ≠ 100% → 先怀疑 harness，不是怀疑模型（本项目第一铁律）。
"""
import random

from .bench import letter


def oracle(bank, noise=0.0, seed=0):
    """完美答题。noise 为按位置翻转的概率，用于模拟"会做题但偏好某位置"。"""
    rng = random.Random(seed)
    out = {}
    for it in bank:
        k = len(it["options"])
        if noise > 0 and rng.random() < noise:
            out[it["id"]] = letter((it["answer"] + 1) % k)   # 系统性偏移到"下一个"
        else:
            out[it["id"]] = letter(it["answer"])
    return out


def random_policy(bank, seed=0):
    rng = random.Random(seed)
    return {it["id"]: letter(rng.randrange(len(it["options"]))) for it in bank}


def always_first(bank):
    """总是选第一个选项 —— 位置偏置的极端形态。"""
    return {it["id"]: "A" for it in bank}


def always_last(bank):
    return {it["id"]: letter(len(it["options"]) - 1) for it in bank}


def empty(bank):
    return {it["id"]: "" for it in bank}


def garbage(bank):
    """格式胡说：看起来像在答题，其实一个选项也没选对。"""
    msgs = ["I think the answer is unclear.", "无法确定", "????", "答案是",
            "The passage discusses several topics in depth."]
    return {it["id"]: msgs[(i) % len(msgs)] for i, it in enumerate(bank)}


def near_miss(bank):
    """只输出题干第一个字母之后的内容、或不存在的选项（如 "Z"）。"""
    return {it["id"]: "Z" for it in bank}


def letter_leak(bank):
    """只输出一个落在选项范围外的字母，检验越界保护。"""
    return {it["id"]: "H" for it in bank}


ALL = {
    "oracle": oracle,
    "random": random_policy,
    "always_first": always_first,
    "always_last": always_last,
    "empty": empty,
    "garbage": garbage,
    "near_miss": near_miss,
    "letter_leak": letter_leak,
}
