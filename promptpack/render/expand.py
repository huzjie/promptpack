"""include 展开：把 `{% include "style-guide" %}` 替换成目标模板的正文。

三个必须处理的点（都是踩过的）：
  1. **递归**：A include B，B include C → 要展到 C；
  2. **环**：A include B、B include A → 抛错带环路径（不是无限递归崩掉）；
  3. **变量作用域**：被 include 的模板有自己的变量声明，它的必填变量
     在父模板的 values 里找不到 → 合并到一起校验（所有变量在同一个
     values 字典里，名字全局唯一）。

展开后得到的仍是「模板文本」，渲染时再解析一次（文本 → AST → 渲染）。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from ..contract.errors import ValidationError
from ..contract.template import parse


def _include_targets(nodes: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []

    def walk(ns: List[Dict[str, Any]]) -> None:
        for n in ns:
            if n["k"] == "include":
                out.append(n["target"])
            for key in ("body", "else"):
                if isinstance(n.get(key), list):
                    walk(n[key])

    walk(nodes)
    return out


def expand_includes(unit: Any, loader, _stack: Optional[List[str]] = None
                    ) -> str:
    """把 unit 的 include 全部展开，返回可直接渲染的模板文本。

    loader(name) → 目标 CompiledUnit（由 registry 提供）
    """
    stack = list(_stack or [])
    if unit.meta.name in stack:
        cycle = " → ".join(stack + [unit.meta.name])
        raise ValidationError("include 成环：%s" % cycle)
    stack.append(unit.meta.name)

    text = unit.body
    ast = parse(text, where=unit.meta.name)
    targets = _include_targets(ast)
    for target in targets:
        try:
            child = loader(target)
        except Exception as exc:            # noqa: BLE001
            raise ValidationError("模板 %s include 的 %r 不存在（%s）"
                                  % (unit.meta.name, target, exc))
        child_text = expand_includes(child, loader, stack)
        text = text.replace('{%% include "%s" %%}' % target, child_text)
        text = text.replace("{%% include '%s' %%}" % target, child_text)
    return text


def collect_all_vars(unit: Any, loader) -> Dict[str, Any]:
    """收集 unit 及其所有 include 目标的变量声明（合并）。

    同名变量冲突：以父模板的声明为准（子模板只用名字）。
    """
    merged: Dict[str, Any] = {}
    seen: Set[str] = set()

    def walk(u: Any, stack: List[str]) -> None:
        if u.meta.name in stack:
            return
        stack = stack + [u.meta.name]
        for v in u.vars:
            if v.name not in seen:
                merged[v.name] = v
                seen.add(v.name)
        for target in u.referenced:
            try:
                walk(loader(target), stack)
            except Exception:           # noqa: BLE001 - 由 expand 报错
                continue

    walk(unit, [])
    return merged
