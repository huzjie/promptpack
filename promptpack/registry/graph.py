"""引用图：include 依赖 → 拓扑序 / 环检测 / 影响面。

三个查询（都是「改一个模板前必须问的问题」）：
  1. `dependencies(name)` —— 我 include 了谁（我要编译，必须先有谁）
  2. `dependents(name)`   —— 谁 include 了我（我改了，谁会受影响）
  3. `impact(name)`       —— 传递闭包：改我之后所有受影响的下游

环检测用 DFS 三色标记（not 拓扑入度）—— 环报告要能指出环上的节点，
而不是只说「有环」。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from ..contract.errors import ValidationError


class ReferenceGraph:
    def __init__(self) -> None:
        # name -> 直接引用（include 目标）
        self._deps: Dict[str, Set[str]] = {}

    @classmethod
    def from_units(cls, units: List[Any]) -> "ReferenceGraph":
        g = cls()
        for u in units:
            name = u.meta.name if hasattr(u, "meta") else u["meta"]["name"]
            refs = list(u.referenced) if hasattr(u, "referenced") else list(u.get("referenced") or [])
            g._deps[name] = set(refs)
        return g

    # ---- 基本查询 ----
    def names(self) -> List[str]:
        return sorted(self._deps)

    def dependencies(self, name: str) -> List[str]:
        return sorted(self._deps.get(name, set()))

    def dependents(self, name: str) -> List[str]:
        return sorted(n for n, ds in self._deps.items() if name in ds)

    # ---- 环检测 ----
    def find_cycles(self) -> List[List[str]]:
        WHITE, GRAY, BLACK = 0, 1, 2
        color: Dict[str, int] = {n: WHITE for n in self._deps}
        stack: List[str] = []
        cycles: List[List[str]] = []

        def dfs(n: str) -> None:
            color[n] = GRAY
            stack.append(n)
            for nxt in sorted(self._deps.get(n, set())):
                if nxt not in color:
                    continue          # 引用不存在的模板 → 由 validate() 报告
                if color[nxt] == GRAY:
                    i = stack.index(nxt)
                    cycles.append(stack[i:] + [nxt])
                elif color[nxt] == WHITE:
                    dfs(nxt)
            stack.pop()
            color[n] = BLACK

        for n in sorted(self._deps):
            if color[n] == WHITE:
                dfs(n)
        return cycles

    # ---- 影响面 ----
    def impact(self, name: str) -> Set[str]:
        """传递闭包：谁直接或间接依赖 name（不含 name 自己）。"""
        seen: Set[str] = set()
        frontier = {name}
        while frontier:
            nxt: Set[str] = set()
            for n in frontier:
                for d in self.dependents(n):
                    if d not in seen and d != name:
                        seen.add(d)
                        nxt.add(d)
            frontier = nxt
        return seen

    def topological_order(self) -> List[str]:
        """被依赖者在前（编译顺序）。有环抛 ValidationError。"""
        cycles = self.find_cycles()
        if cycles:
            raise ValidationError("引用图有环：%s" % " → ".join(cycles[0]))
        visited: Set[str] = set()
        order: List[str] = []

        def visit(n: str) -> None:
            if n in visited:
                return
            visited.add(n)
            for d in self.dependencies(n):
                if d in self._deps:
                    visit(d)
            order.append(n)

        for n in sorted(self._deps):
            visit(n)
        return order

    # ---- 校验 ----
    def validate(self) -> List[str]:
        issues: List[str] = []
        for n, deps in sorted(self._deps.items()):
            for d in sorted(deps):
                if d not in self._deps:
                    issues.append("%s 引用了不存在的模板 %r" % (n, d))
        for c in self.find_cycles():
            issues.append("引用环：%s" % " → ".join(c))
        return issues

    def to_dict(self) -> Dict[str, Any]:
        return {"nodes": len(self._deps),
                "edges": sum(len(v) for v in self._deps.values()),
                "deps": {k: sorted(v) for k, v in sorted(self._deps.items())}}

    def self_refs(self) -> List[str]:
        """自引用（环的一种，单独列出便于报告）。"""
        return sorted(n for n, ds in self._deps.items() if n in ds)
