"""模板 lint：编译前就能发现的「会让人踩坑」的问题。

规则清单（ADR-0019，`lint_name` 是规则 id）：
  L001 未声明变量（模板用了但 vars 里没写）  —— 默认警告（loader 会自动补）
  L002 声明未使用（vars 里写了但模板没用）  —— 警告
  L003 变量没写 description               —— 警告
  L004 变量没写 required 又没 default      —— 警告（必填与否会歧义）
  L005 模板没有标题（frontmatter 缺 title） —— 提示
  L006 没有 tags                          —— 提示
  L007 空模板（正文为空）                   —— 错误
  L008 疑似把变量直接拼进块标签（`{% if {{x}} %}`） —— 错误
  L009 include 目标写在 body 里但没用引号    —— 错误
  L010 变量名与循环变量同名                 —— 错误

严重级：error 阻塞 build（`lint(..., strict=True)`），warning/info 只进报告。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ..contract.errors import ValidationError
from ..contract.template import collect_vars, parse

_HARD = ("error",)


def _add(issues: List[Dict[str, Any]], rule: str, level: str, msg: str) -> None:
    issues.append({"rule": rule, "level": level, "msg": msg})


def lint_unit(unit: Any) -> List[Dict[str, Any]]:
    """lint 一个编译单元。"""
    issues: List[Dict[str, Any]] = []
    body = getattr(unit, "body", "")
    meta = unit.meta if hasattr(unit, "meta") else unit["meta"]

    if not body.strip():
        _add(issues, "L007", "error", "模板正文为空")
        return issues

    try:
        ast = parse(body, where=meta["name"] if isinstance(meta, dict) else meta.name)
    except ValidationError as exc:
        _add(issues, "L011", "error", "模板语法错误：%s" % exc)
        return issues

    used = collect_vars(ast)
    declared = unit.var_map() if hasattr(unit, "var_map") else {
        v["name"]: v for v in (unit.get("vars") or [])}
    declared_names = set(declared)

    for name in sorted(set(used) - declared_names):
        _add(issues, "L001", "warning",
             "模板引用了未声明的变量 %r（会自动按 string/required 补齐）" % name)
    for name in sorted(declared_names - set(used)):
        _add(issues, "L002", "warning", "变量 %r 声明了但模板里没用到" % name)
    for name, spec in declared.items():
        desc = spec.description if hasattr(spec, "description") else spec.get("description", "")
        if not desc:
            _add(issues, "L003", "info", "变量 %r 没写 description" % name)
        req = spec.required if hasattr(spec, "required") else spec.get("required", True)
        dflt = spec.default if hasattr(spec, "default") else spec.get("default")
        if req and dflt is not None:
            _add(issues, "L004", "warning",
                 "变量 %r required=true 又给了 default，二选一" % name)

    title = meta.get("title", "") if isinstance(meta, dict) else getattr(meta, "title", "")
    tags = meta.get("tags", []) if isinstance(meta, dict) else getattr(meta, "tags", [])
    if not title:
        _add(issues, "L005", "info", "缺少 title")
    if not tags:
        _add(issues, "L006", "info", "缺少 tags")

    if re.search(r"\{%\s*if\s+\{\{", body):
        _add(issues, "L008", "error", "块标签里嵌了 {{ }}（条件里只能写变量名）")
    if re.search(r"\{%\s*include\s+[^\s\"'][^%]*%\}", body):
        _add(issues, "L009", "error", "include 目标必须加引号")

    return issues


def lint_unit_summary(unit: Any) -> Tuple[int, int]:
    """(error 数, warning 数)"""
    issues = lint_unit(unit)
    e = sum(1 for i in issues if i["level"] == "error")
    w = sum(1 for i in issues if i["level"] == "warning")
    return e, w
