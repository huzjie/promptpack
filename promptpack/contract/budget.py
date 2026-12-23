"""预算装配：只装整条，装不下就丢，且「丢了什么」必须可见。

为什么不是「截断到最后一条」：
截断会在半句处断开，模型接着补全半句（hallucination 的经典来源）。
本项目的规则：
  - 每条 Entry 有 tokens；
  - 一条放不进剩余配额 → **整条不装**，记进 omitted；
  - 输出必带「省略 N 条（预算不足）：id1, id2」；
  - 省略提示本身占的 token 由 reserve 兜底，不会「提示把预算吃光」。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from . import tokens as tok

BUCKETS = ("instructions", "facts", "tool_outputs", "recent_turns")


@dataclass
class Entry:
    """一条待装配的上下文条目。"""

    item_id: str
    kind: str            # instructions / facts / tool_outputs / recent_turns
    text: str
    tokens: int = 0
    priority: int = 0     # 越大越先装（同桶内排序）
    meta: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.tokens:
            self.tokens = tok.estimate(self.text)
        if self.kind not in BUCKETS:
            # 未知桶不报错，但会被 fit 忽略并记进 omitted ——
            # 悄悄丢掉比报错更难查。
            pass


@dataclass
class PackResult:
    selected: List[Entry] = field(default_factory=list)
    omitted: List[str] = field(default_factory=list)
    used_tokens: int = 0
    budget_tokens: int = 0
    note: str = ""
    per_bucket: Dict[str, int] = field(default_factory=dict)

    @property
    def used_ratio(self) -> float:
        return (self.used_tokens / self.budget_tokens) if self.budget_tokens else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "selected": [e.item_id for e in self.selected],
            "omitted": list(self.omitted),
            "used_tokens": self.used_tokens,
            "budget_tokens": self.budget_tokens,
            "note": self.note,
            "per_bucket": dict(self.per_bucket),
            "used_ratio": round(self.used_ratio, 4),
        }


def fit(entries: Sequence[Entry], quota: int, max_items: Optional[int] = None
        ) -> "PackResult":
    """在单个桶内做整条装配。

    排序：priority 降序；同 priority 保持输入顺序（稳定排序，结果可复现）。
    """
    ranked = sorted(entries, key=lambda e: -e.priority)
    picked: List[Entry] = []
    omitted: List[str] = []
    used = 0
    limit = max_items if max_items is not None else len(ranked)
    for e in ranked:
        if len(picked) >= limit:
            omitted.append(e.item_id)
            continue
        if used + e.tokens <= quota:
            picked.append(e)
            used += e.tokens
        else:
            omitted.append(e.item_id)
    return PackResult(selected=picked, omitted=omitted, used_tokens=used,
                      budget_tokens=quota)


def pack(entries: Sequence[Entry], quota_by_bucket: Dict[str, int]
         ) -> "PackResult":
    """按桶装配。quota_by_bucket 的键应在 BUCKETS 中。"""
    grouped: Dict[str, List[Entry]] = {b: [] for b in BUCKETS}
    unknown: List[str] = []
    for e in entries:
        if e.kind in grouped:
            grouped[e.kind].append(e)
        else:
            unknown.append(e.item_id)

    selected: List[Entry] = []
    omitted: List[str] = list(unknown)
    used = 0
    per_bucket: Dict[str, int] = {}
    total = sum(quota_by_bucket.values())
    for b in BUCKETS:
        q = int(quota_by_bucket.get(b, 0))
        res = fit(grouped[b], q)
        selected.extend(res.selected)
        omitted.extend(res.omitted)
        used += res.used_tokens
        per_bucket[b] = res.used_tokens

    note = ""
    if omitted:
        shown = omitted[:10]
        note = "省略 %d 条（预算不足）：%s%s" % (
            len(omitted), ", ".join(shown),
            "…" if len(omitted) > 10 else "")
    return PackResult(selected=selected, omitted=omitted, used_tokens=used,
                      budget_tokens=total, note=note, per_bucket=per_bucket)


def assemble_text(entries: Sequence[Entry], quota: int,
                  header: str = "") -> str:
    """把 Entry 列表拼成最终上下文字符串（text 形态）。"""
    lines: List[str] = []
    if header:
        lines.append(header)
    for i, e in enumerate(entries, 1):
        lines.append("### [%d] %s" % (i, e.item_id))
        lines.append(e.text.rstrip())
    return "\n\n".join(lines)
