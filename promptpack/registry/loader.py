"""模板源加载器：把目录下的 `.prompt.md` 文件读成编译单元。

文件名约定（ADR-0006）：
  - `name.prompt.md` → 逻辑名 `name`
  - `name.v2.prompt.md` → 逻辑名 `name`，版本 2.0.0（也可在 frontmatter 写 version）
  - 子目录不参与名字：同名文件在不同子目录 → 直接报错（名字必须全局唯一）

frontmatter 使用 contract.frontmatter 的 YAML 子集。未写 vars 时，
模板里用到的变量自动按「string / required」补齐（ADR-0005：声明是给文档
和校验用的，缺省声明不应让模板跑不起来）。
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Tuple

from ..contract.errors import ValidationError
from ..contract.frontmatter import parse_source
from ..contract.models import (CompiledUnit, TemplateMeta, VarSpec,
                               compile_unit)

_SUFFIX = ".prompt.md"
_VER_RE = re.compile(r"\.v(\d+)$")


def discover(root: str) -> List[str]:
    """递归找所有 .prompt.md（跳过隐藏目录 / __pycache__）。"""
    out: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if not d.startswith(".") and d != "__pycache__")
        for fn in sorted(filenames):
            if fn.endswith(_SUFFIX):
                out.append(os.path.join(dirpath, fn))
    return out


def logical_name(path: str) -> str:
    base = os.path.basename(path)[:-len(_SUFFIX)]
    m = _VER_RE.search(base)
    return base[:m.start()] if m else base


def _vars_from_list(raw: Any) -> List[VarSpec]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValidationError("frontmatter.vars 必须是列表")
    out: List[VarSpec] = []
    for item in raw:
        if isinstance(item, str):
            out.append(VarSpec(name=item))
        elif isinstance(item, dict):
            out.append(VarSpec.from_dict(item))
        else:
            raise ValidationError("vars 元素必须是字符串或对象: %r" % (item,))
    return out


def load_source(path: str) -> Tuple[Any, str]:
    """读一个源文件 → (meta_dict, body)。"""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return parse_source(text)


def load_unit(path: str, root: str = "") -> CompiledUnit:
    """把一个 .prompt.md 编译成 CompiledUnit。"""
    meta_d, body = load_source(path)
    if not meta_d and not body.strip():
        raise ValidationError("空模板：%s" % path)

    name = str(meta_d.get("name") or logical_name(path))
    version = str(meta_d.get("version") or "1.0.0")
    if "version" not in meta_d:
        m = _VER_RE.search(os.path.basename(path)[:-len(_SUFFIX)])
        if m:
            version = "2.0.0" if m.group(1) == "v2" else "%s.0.0" % m.group(1)
    if version.count(".") != 2:
        raise ValidationError("模板 %s 的 version 必须是 x.y.z，得到 %r" % (name, version))

    meta = TemplateMeta(
        name=name,
        title=str(meta_d.get("title", "")),
        description=str(meta_d.get("description", "")),
        version=version,
        tags=[str(t) for t in (meta_d.get("tags") or [])],
        model_min=str(meta_d.get("model_min", "0.0.0")),
        requires=[str(r) for r in (meta_d.get("requires") or [])],
        owners=[str(o) for o in (meta_d.get("owners") or [])],
    )
    fmt = str(meta_d.get("format", "text"))
    if fmt not in ("text", "chat", "json"):
        raise ValidationError("模板 %s 的 format 只能是 text/chat/json" % name)
    system = str(meta_d.get("system", "") or "")

    explicit_vars = _vars_from_list(meta_d.get("vars"))
    # 自动补齐「用了但没声明」的变量（声明只影响严格校验，不影响能否编译）
    unit = _compile_with_auto_vars(meta, body, explicit_vars, fmt, system, path)
    return unit


def _compile_with_auto_vars(meta: TemplateMeta, body: str, vars_list: List[VarSpec],
                            fmt: str, system: str, path: str) -> CompiledUnit:
    try:
        return compile_unit(meta, body, vars_list, fmt, system)
    except ValidationError as exc:
        if "未声明的变量" not in str(exc):
            raise
        from ..contract.template import collect_vars, parse
        used = collect_vars(parse(body))
        declared = {v.name for v in vars_list}
        auto: Dict[str, str] = {}
        for name in sorted(set(used) - declared):
            auto[name] = used[name]["required"]
        for name, required in auto.items():
            vars_list.append(VarSpec(name=name, type="string", required=required,
                                     description="（自动补齐：模板里用到但未声明）"))
        return compile_unit(meta, body, vars_list, fmt, system)


def load_units(root: str) -> List[CompiledUnit]:
    """加载目录下所有模板。同名未带版本后缀的重复名 → 报错。"""
    units: List[CompiledUnit] = []
    seen: Dict[Tuple[str, str], str] = {}
    for path in discover(root):
        unit = load_unit(path, root)
        key = (unit.meta.name, unit.meta.version)
        if key in seen:
            raise ValidationError("模板名+版本重复：%s / %s（%s 与 %s）"
                                  % (key[0], key[1], seen[key], path))
        seen[key] = path
        unit.__dict__["_source_path"] = path
        units.append(unit)
    return units
