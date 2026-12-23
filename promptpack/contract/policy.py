"""策略对象：预算 / 守卫开关 / 存储上限。

原则：**策略是数据，不是代码**。一份 strategy JSON 可以在 CLI、Python 调用、
HTTP API 里复用；改策略不用改逻辑。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .errors import ValidationError


@dataclass
class BucketSpec:
    """预算四桶：指令 / 事实 / 工具输出 / 近期对话。百分比之和 = 1。"""

    instructions: float = 0.40
    facts: float = 0.30
    tool_outputs: float = 0.20
    recent_turns: float = 0.10

    def to_dict(self) -> Dict[str, float]:
        return {
            "instructions": self.instructions, "facts": self.facts,
            "tool_outputs": self.tool_outputs, "recent_turns": self.recent_turns,
        }

    def validate(self) -> List[str]:
        issues: List[str] = []
        vals = [self.instructions, self.facts, self.tool_outputs, self.recent_turns]
        if any(v < 0 for v in vals):
            issues.append("预算桶比例不能为负")
        total = sum(vals)
        if abs(total - 1.0) > 0.001:
            issues.append("预算桶比例之和应为 1.0，得到 %.3f" % total)
        return issues


@dataclass
class Policy:
    budget_tokens: int = 4000
    reserve_tokens: int = 120
    buckets: BucketSpec = field(default_factory=BucketSpec)
    max_items_per_bucket: int = 8
    allow_over_budget: bool = False
    # 守卫
    guard_enabled: bool = True
    guard_deny_secrets: bool = True
    guard_deny_injection: bool = True
    guard_deny_pii: bool = False
    redact_secrets: bool = True
    # 存储
    store_max_bytes: int = 8 * 1024 * 1024
    slice_max_chars: int = 2500
    slice_min_chars: int = 120
    # 检索
    search_limit: int = 8
    # 缓存
    cache_enabled: bool = True
    cache_ttl: int = 1800
    cache_max_bytes: int = 512 * 1024
    # 账本
    ledger_enabled: bool = True
    # 默认渲染格式
    default_format: str = "text"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "budget_tokens": self.budget_tokens,
            "reserve_tokens": self.reserve_tokens,
            "buckets": self.buckets.to_dict(),
            "max_items_per_bucket": self.max_items_per_bucket,
            "allow_over_budget": self.allow_over_budget,
            "guard_enabled": self.guard_enabled,
            "guard_deny_secrets": self.guard_deny_secrets,
            "guard_deny_injection": self.guard_deny_injection,
            "guard_deny_pii": self.guard_deny_pii,
            "redact_secrets": self.redact_secrets,
            "store_max_bytes": self.store_max_bytes,
            "slice_max_chars": self.slice_max_chars,
            "slice_min_chars": self.slice_min_chars,
            "search_limit": self.search_limit,
            "cache_enabled": self.cache_enabled,
            "cache_ttl": self.cache_ttl,
            "cache_max_bytes": self.cache_max_bytes,
            "ledger_enabled": self.ledger_enabled,
            "default_format": self.default_format,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Policy":
        d = d or {}
        b = d.get("buckets") or {}
        bucket = BucketSpec(
            instructions=float(b.get("instructions", 0.40)),
            facts=float(b.get("facts", 0.30)),
            tool_outputs=float(b.get("tool_outputs", 0.20)),
            recent_turns=float(b.get("recent_turns", 0.10)),
        )
        p = cls(
            budget_tokens=int(d.get("budget_tokens", 4000)),
            reserve_tokens=int(d.get("reserve_tokens", 120)),
            buckets=bucket,
            max_items_per_bucket=int(d.get("max_items_per_bucket", 8)),
            allow_over_budget=bool(d.get("allow_over_budget", False)),
            guard_enabled=bool(d.get("guard_enabled", True)),
            guard_deny_secrets=bool(d.get("guard_deny_secrets", True)),
            guard_deny_injection=bool(d.get("guard_deny_injection", True)),
            guard_deny_pii=bool(d.get("guard_deny_pii", False)),
            redact_secrets=bool(d.get("redact_secrets", True)),
            store_max_bytes=int(d.get("store_max_bytes", 8 * 1024 * 1024)),
            slice_max_chars=int(d.get("slice_max_chars", 2500)),
            slice_min_chars=int(d.get("slice_min_chars", 120)),
            search_limit=int(d.get("search_limit", 8)),
            cache_enabled=bool(d.get("cache_enabled", True)),
            cache_ttl=int(d.get("cache_ttl", 1800)),
            cache_max_bytes=int(d.get("cache_max_bytes", 512 * 1024)),
            ledger_enabled=bool(d.get("ledger_enabled", True)),
            default_format=str(d.get("default_format", "text")),
        )
        return p

    def validate(self) -> List[str]:
        issues: List[str] = []
        if self.budget_tokens <= 0:
            issues.append("budget_tokens 必须为正")
        if self.reserve_tokens < 0:
            issues.append("reserve_tokens 不能为负")
        if self.reserve_tokens >= self.budget_tokens:
            issues.append("reserve_tokens 必须小于 budget_tokens")
        issues.extend(self.buckets.validate())
        if self.max_items_per_bucket <= 0:
            issues.append("max_items_per_bucket 必须为正")
        if self.slice_min_chars <= 0 or self.slice_max_chars < self.slice_min_chars:
            issues.append("slice_min_chars/slice_max_chars 不合法")
        if self.store_max_bytes <= 0:
            issues.append("store_max_bytes 必须为正")
        if self.search_limit <= 0:
            issues.append("search_limit 必须为正")
        if self.default_format not in ("text", "chat", "json"):
            issues.append("default_format 只能是 text/chat/json")
        return issues

    def effective_budget(self) -> int:
        return max(0, self.budget_tokens - self.reserve_tokens)

    def bucket_quota(self, name: str) -> int:
        """某桶的 token 配额。未知桶返回 0（不静默给满额）。"""
        val = getattr(self.buckets, name, None)
        if val is None:
            return 0
        return int(self.effective_budget() * val)


def default_policy() -> Policy:
    return Policy()
