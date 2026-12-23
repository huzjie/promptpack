"""漂移检测：当前模板 vs 上一次 snapshot → 找「谁变了」。

为什么不能只比 digest：
  - digest 变了，但你不知道是哪一部分变了（正文？变量？include？）
  - 所以这里做**结构化对比**：把差异定位到「body / system / vars / refs / format」，
    并给出每一节的 token 变化（用 chunk 切节，节级定位）。

阈值（ADR-0010）：
  - 单节 token 变化 > 25% 或新增节 → 记 `significant`
  - 正文变化但只改空白 → 记 `whitespace_only`（不喊「重大变更」）
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ..contract.chunk import chunk

_WS_RE = re.compile(r"\s+")


def _squash(text: str) -> str:
    return _WS_RE.sub(" ", text or "").strip()


def _section_map(text: str) -> Dict[str, int]:
    return {s.section_id: s.tokens for s in chunk(text or "")}


def structured_diff(old_unit: Optional[Dict[str, Any]],
                    new_unit: Dict[str, Any]) -> Dict[str, Any]:
    """两份编译单元（dict）之间的结构化差异。"""
    out: Dict[str, Any] = {
        "name": new_unit.get("meta", {}).get("name", ""),
        "changed_fields": [], "sections": [], "significant": False,
        "whitespace_only": False, "token_delta": 0,
    }
    if old_unit is None:
        out["changed_fields"] = ["新增"]
        out["significant"] = True
        return out

    om = old_unit.get("meta", {})
    nm = new_unit.get("meta", {})
    for field in ("version",):
        if om.get(field) != nm.get(field):
            out["changed_fields"].append(field)
    if old_unit.get("format") != new_unit.get("format"):
        out["changed_fields"].append("format")

    old_body = old_unit.get("body", "")
    new_body = new_unit.get("body", "")
    if old_body != new_body:
        if _squash(old_body) == _squash(new_body):
            out["whitespace_only"] = True
            out["changed_fields"].append("body(whitespace)")
        else:
            out["changed_fields"].append("body")

    if old_unit.get("system", "") != new_unit.get("system", ""):
        out["changed_fields"].append("system")

    old_vars = {v["name"]: v for v in (old_unit.get("vars") or [])}
    new_vars = {v["name"]: v for v in (new_unit.get("vars") or [])}
    for k in sorted(set(old_vars) | set(new_vars)):
        if k not in old_vars:
            out["changed_fields"].append("vars:+%s" % k)
        elif k not in new_vars:
            out["changed_fields"].append("vars:-%s" % k)
        elif old_vars[k] != new_vars[k]:
            out["changed_fields"].append("vars:~%s" % k)

    if (old_unit.get("referenced") or []) != (new_unit.get("referenced") or []):
        out["changed_fields"].append("refs")

    old_sec = _section_map(old_body)
    new_sec = _section_map(new_body)
    for sid in sorted(set(old_sec) | set(new_sec)):
        before = old_sec.get(sid)
        after = new_sec.get(sid)
        if before == after:
            continue
        out["sections"].append({"section_id": sid, "before": before,
                                "after": after})
        if before is None or after is None:
            out["significant"] = True
        elif before and abs(after - before) / max(1, before) > 0.25:
            out["significant"] = True

    out["token_delta"] = int(new_unit.get("tokens", 0)) - int(old_unit.get("tokens", 0))
    return out


def drift_report(snapshot_manifest: Optional[Dict[str, Any]],
                 current_units: List[Dict[str, Any]],
                 load_old_unit=None) -> Dict[str, Any]:
    """比较 snapshot 与当前编译单元列表。

    load_old_unit(name) → 旧 CompileUnit dict（由调用方从 store 取；这里不碰 IO）。
    """
    old_index: Dict[str, str] = {}
    if snapshot_manifest:
        old_index = {e["name"]: e["digest"] for e in snapshot_manifest.get("entries") or []}
    new_index = {u["meta"]["name"]: u["digest"] for u in current_units}

    rows: List[Dict[str, Any]] = []
    for name in sorted(set(old_index) | set(new_index)):
        was, now = old_index.get(name), new_index.get(name)
        if was == now:
            continue
        if was is not None and now is not None and load_old_unit is not None:
            old_u = load_old_unit(was)
            cur = next(u for u in current_units if u["meta"]["name"] == name)
            rows.append(structured_diff(old_u, cur))
        else:
            rows.append({"name": name,
                         "changed_fields": ["新增" if was is None else "删除"],
                         "sections": [], "significant": True,
                         "whitespace_only": False, "token_delta": 0})
    return {
        "snapshot_build": (snapshot_manifest or {}).get("build_id", ""),
        "changed": rows,
        "significant": [r for r in rows if r.get("significant")],
    }
