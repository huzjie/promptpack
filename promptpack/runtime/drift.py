"""漂移编排：把 persistence.snapshot 的结构化 diff 接到 registry 上。

入口：
  drift_report(registry, since=None)  →  与上一次 snapshot（或指定 build）比较
  change_impact(registry, name)       →  改了某个模板，谁会受影响
  who_changed_since(registry, build)  →  自该 build 以来哪些模板变了
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..persistence.snapshot import drift_report as _snap, structured_diff
from ..registry.registry import Registry


def drift_report(registry: Registry, since: Optional[str] = None
                 ) -> Dict[str, Any]:
    """当前模板 vs 基线 snapshot 的结构化漂移报告。

    基线取法：`since` 指定 → 那个 snapshot；否则 → 最近一次 build 的
    `prev_build_id`（上一个已构建版本）。之所以不取「当前 manifest」：
    那它和磁盘上的模板永远一致，比出来恒为空 —— 漂移检测要的是
    「磁盘上的模板」vs「上一次真正构建过的样子」。
    """
    units = [u.to_dict() for u in registry.load(refresh=True)]
    if since:
        snap = registry.manifest.load_snapshot(since)
        if snap is None:
            raise KeyError("找不到 snapshot: %s" % since)
    else:
        cur = registry.snapshot()
        snap = None
        if cur:
            prev_id = cur.get("prev_build_id")
            if prev_id:
                snap = registry.manifest.load_snapshot(prev_id)
        if snap is None:
            ids = registry.manifest.ws.snapshot_ids()
            snap = registry.manifest.load_snapshot(ids[-1]) if ids else None
    return _snap(snap, units, load_old_unit=registry.old_unit)


def change_impact(registry: Registry, name: str) -> Dict[str, Any]:
    """改一个模板的影响面（直接引用者 / 传递闭包 / 涉及变量）。"""
    try:
        unit = registry.get(name)
    except KeyError:
        unit = None
    g = registry.graph()
    direct = g.dependents(name)
    transitive = sorted(g.impact(name))
    vars_ = [v.name for v in unit.vars] if unit is not None else []
    return {
        "name": name, "exists": unit is not None,
        "dependents": direct, "impact": transitive,
        "impact_count": len(transitive),
        "vars": vars_,
        "dependencies": g.dependencies(name),
    }


def who_changed_since(registry: Registry, build_id: str) -> List[str]:
    """自 build_id 以来有变化的模板名（按 digest 比较）。"""
    old = registry.manifest.load_snapshot(build_id)
    if old is None:
        raise KeyError("找不到 snapshot: %s" % build_id)
    old_idx = {e["name"]: e["digest"] for e in old.get("entries") or []}
    cur = {u.meta.name: u.digest for u in registry.load(refresh=True)}
    changed: List[str] = []
    for n in sorted(set(old_idx) | set(cur)):
        if old_idx.get(n) != cur.get(n):
            changed.append(n)
    return changed
