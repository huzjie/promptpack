"""策略预加载：`configs/*.json` → Policy 对象。

约定（ADR-0011）：
  - 预设文件里**只写覆盖项**，缺省走 Policy 默认值；
  - 校验不过的预设不悄悄用默认值替换 —— 报错并列出 issues；
  - 预设之间要有区分度（预算、切片阈值不能全部相同）。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

from ..contract.policy import Policy

DEFAULT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "configs")


def _preset_dir(directory: Optional[str] = None) -> str:
    return directory or DEFAULT_DIR


def preset_names(directory: Optional[str] = None) -> List[str]:
    d = _preset_dir(directory)
    if not os.path.isdir(d):
        return []
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json"))


def _spec_to_policy(data: Dict[str, Any]) -> Policy:
    """把预设 JSON 的形状（{budget:{...}, store:{...}, ...} 扁平组）映射成 Policy。"""
    flat: Dict[str, Any] = {}
    # 顶层直接字段
    for k in ("budget_tokens", "reserve_tokens", "max_items_per_bucket",
              "allow_over_budget", "guard_enabled", "guard_deny_secrets",
              "guard_deny_injection", "guard_deny_pii", "redact_secrets",
              "store_max_bytes", "slice_max_chars", "slice_min_chars",
              "search_limit", "cache_enabled", "cache_ttl", "cache_max_bytes",
              "ledger_enabled", "default_format"):
        if k in data:
            flat[k] = data[k]
    b = data.get("budget") or {}
    for k in ("budget_tokens", "reserve_tokens", "max_items_per_bucket",
              "allow_over_budget"):
        if k in b:
            flat[k] = b[k]
    if "buckets" in b:
        flat["buckets"] = b["buckets"]
    st = data.get("store") or {}
    for k in ("store_max_bytes", "slice_max_chars", "slice_min_chars"):
        if k in st:
            flat[k] = st[k]
    g = data.get("guards") or {}
    for k in ("guard_enabled", "guard_deny_secrets", "guard_deny_injection",
              "guard_deny_pii", "redact_secrets"):
        if k in g:
            flat[k] = g[k]
    if "redact" in g:
        flat["redact_secrets"] = g["redact"]
    s = data.get("search") or {}
    if "search_limit" in s:
        flat["search_limit"] = s["search_limit"]
    c = data.get("cache") or {}
    for k in ("cache_enabled", "cache_ttl", "cache_max_bytes"):
        if k in c:
            flat[k] = c[k]
    if "ledger_enabled" in data:
        flat["ledger_enabled"] = data["ledger_enabled"]
    return Policy.from_dict(flat)


def check_preset(path: str) -> Tuple[Policy, List[str]]:
    """校验单个预设文件 → (Policy, issues)。"""
    issues: List[str] = []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        return Policy(), ["无法读取/解析 %s：%s" % (os.path.basename(path), exc)]
    if not isinstance(data, dict):
        return Policy(), ["预设顶层必须是对象"]
    if "name" not in data:
        issues.append("预设缺少 name 字段")
    policy = _spec_to_policy(data)
    issues.extend(policy.validate())
    return policy, issues


def load_policy(name: str, directory: Optional[str] = None) -> Policy:
    """按名字加载预设；找不到直接抛 FileNotFoundError（不返回默认值）。"""
    d = _preset_dir(directory)
    path = os.path.join(d, "%s.json" % name)
    if not os.path.isfile(path):
        raise FileNotFoundError("找不到预设 %r（目录 %s）" % (name, d))
    policy, issues = check_preset(path)
    if issues:
        raise ValueError("预设 %s 不合法：%s" % (name, "; ".join(issues)))
    return policy


def load_all(directory: Optional[str] = None) -> List[Dict[str, Any]]:
    """加载目录下所有预设：每项 {name, path, ok, issues, policy}。"""
    d = _preset_dir(directory)
    rows: List[Dict[str, Any]] = []
    for name in preset_names(d):
        path = os.path.join(d, "%s.json" % name)
        policy, issues = check_preset(path)
        rows.append({"name": name, "path": path, "ok": not issues,
                     "issues": issues, "policy": policy})
    return rows


def default_preset(directory: Optional[str] = None) -> Policy:
    """优先 default，否则第一个可用预设，否则内置默认。"""
    names = preset_names(directory)
    for cand in ("default",):
        if cand in names:
            return load_policy(cand, directory)
    if names:
        return load_policy(names[0], directory)
    return Policy()
