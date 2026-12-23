"""token 估算：不引第三方 tokenizer，用确定性启发式。

设计要点：
  - **确定性**：同样的文本→同样的数，不能这次 100 下次 97（账本要对得上）。
  - **不假装精确**：这是「估算」，给出 `estimate()` 与 `estimate_messages()`
    并在返回值里区分 `cjk_chars` / `ascii_words`，可解释。
  - **中英分开算**：中文大致 1 字 ≈ 0.6~0.7 token，英文 1 word ≈ 1.3 token。
    混用 BPE tokenizer 的经验值取整，宁略高不略低（预算留余量）。
"""

from __future__ import annotations

import re
from typing import Iterable, Dict

_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
_SYMBOL_RE = re.compile(r"[^\s\w\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")


def count_cjk(text: str) -> int:
    return len(_CJK_RE.findall(text))


def count_words(text: str) -> int:
    return len(_WORD_RE.findall(text))


def count_symbols(text: str) -> int:
    return len(_SYMBOL_RE.findall(text))


def estimate(text: str) -> int:
    """估算一段文本的 token 数（下界取 0）。"""
    if not text:
        return 0
    cjk = count_cjk(text)
    words = count_words(text)
    symbols = count_symbols(text)
    # 0.7 token / 汉字（偏保守，宁高不低）；1.3 token / 英文词；1 token / 符号
    total = cjk * 0.7 + words * 1.3 + symbols * 1.0
    return max(1, int(round(total)))


def estimate_messages(messages: Iterable[Dict[str, str]]) -> int:
    """按 OpenAI 风格消息列表估算：每条消息有固定开销（role + 分隔符 ≈ 4）。"""
    total = 0
    for m in messages:
        total += 4
        total += estimate(str(m.get("content", "")))
    return total


def estimate_block(text: str) -> Dict[str, int]:
    """可解释版：返回分项与总计。"""
    return {
        "cjk": count_cjk(text),
        "words": count_words(text),
        "symbols": count_symbols(text),
        "tokens": estimate(text),
    }
