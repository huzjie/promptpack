"""成本核算：渲染了多少 token、省了多少、缓存命中率。

口径（ADR-0017：只算「送出去」的）：
    rendered_tokens  = 所有非命中渲染的 tokens 之和
    cached_tokens    = 所有缓存命中时省下的 tokens 之和
    gross_tokens     = rendered + cached（如果每次都重新渲染会花多少）
    saving_ratio     = cached / gross

不做的事：不猜钱。价格表是外部输入，本模块只提供 `usd(tokens, price_per_1k)`。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class CostAccumulator:
    renders: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    rendered_tokens: int = 0
    cached_tokens: int = 0
    chars: int = 0
    by_template: Dict[str, int] = field(default_factory=dict)
    history: List[Dict[str, Any]] = field(default_factory=list)

    def record(self, name: str, tokens: int, chars: int, hit: bool) -> None:
        self.renders += 1
        self.chars += chars
        if hit:
            self.cache_hits += 1
            self.cached_tokens += tokens
        else:
            self.cache_misses += 1
            self.rendered_tokens += tokens
        self.by_template[name] = self.by_template.get(name, 0) + tokens

    def summary(self) -> Dict[str, Any]:
        gross = self.rendered_tokens + self.cached_tokens
        return {
            "renders": self.renders,
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "hit_rate": round(self.cache_hits / self.renders, 4) if self.renders else 0.0,
            "rendered_tokens": self.rendered_tokens,
            "cached_tokens": self.cached_tokens,
            "gross_tokens": gross,
            "saving_ratio": round(self.cached_tokens / gross, 4) if gross else 0.0,
            "chars": self.chars,
            "by_template": dict(sorted(self.by_template.items())),
        }


def usd(tokens: int, price_per_1k: float) -> float:
    """按「每千 token 单价」算钱（单价由调用方按模型自己填）。"""
    return round((tokens / 1000.0) * price_per_1k, 6)
