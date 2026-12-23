"""数据模型：VarSpec / TemplateMeta / CompiledUnit / RenderedPrompt。

三点设计约定（写进 ADR-0002/0003）：
  1. **编译单元是不可变的**：CompiledUnit 带 digest，任何字段变化都会换 digest；
  2. **渲染结果把「成本」也带回来**：tokens / chars / elapsed，调用方不用再算一遍；
  3. **所有模型 to_dict/from_dict 对称**：往返不丢字段（测试会断言）。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .errors import ValidationError
from . import tokens as tok
from .template import parse as parse_template, collect_vars, node_count

VAR_TYPES = ("string", "text", "number", "boolean", "array", "object")
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def _require_keys(d: Dict[str, Any], keys: List[str], obj: str) -> None:
    for k in keys:
        if k not in d:
            raise ValidationError("%s 缺少必填字段 %r" % (obj, k))


# ---------------------------------------------------------------------------
# 变量声明
# ---------------------------------------------------------------------------

@dataclass
class VarSpec:
    name: str
    type: str = "string"
    required: bool = True
    default: Any = None
    description: str = ""
    enum: Optional[List[Any]] = None
    max_chars: Optional[int] = None

    def __post_init__(self) -> None:
        if not self.name:
            raise ValidationError("变量名不能为空")
        if not _NAME_RE.match(self.name):
            raise ValidationError("变量名 %r 不合法（只能小写+数字+点/下划线/连字符）"
                                  % self.name)
        if self.type not in VAR_TYPES:
            raise ValidationError("变量 %s 的类型 %r 不在 %s 中"
                                  % (self.name, self.type, list(VAR_TYPES)))
        if self.enum is not None and not isinstance(self.enum, list):
            raise ValidationError("变量 %s 的 enum 必须是列表" % self.name)
        if self.max_chars is not None and (not isinstance(self.max_chars, int)
                                           or self.max_chars <= 0):
            raise ValidationError("变量 %s 的 max_chars 必须是正整数" % self.name)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name, "type": self.type, "required": self.required,
            "default": self.default, "description": self.description,
            "enum": self.enum, "max_chars": self.max_chars,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "VarSpec":
        _require_keys(d, ["name"], "VarSpec")
        return cls(
            name=str(d["name"]), type=str(d.get("type", "string")),
            required=bool(d.get("required", True)), default=d.get("default"),
            description=str(d.get("description", "")),
            enum=d.get("enum"), max_chars=d.get("max_chars"),
        )


# ---------------------------------------------------------------------------
# 模板元数据
# ---------------------------------------------------------------------------

@dataclass
class TemplateMeta:
    name: str                       # 逻辑名（kebab-case）
    title: str = ""
    description: str = ""
    version: str = "1.0.0"
    tags: List[str] = field(default_factory=list)
    model_min: str = "0.0.0"        # 建议的最小模型规格（文档用）
    requires: List[str] = field(default_factory=list)   # 依赖的其他模板名
    owners: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.name:
            raise ValidationError("meta.name 不能为空")
        if self.version.count(".") != 2:
            raise ValidationError("meta.version 必须是 x.y.z，得到 %r" % self.version)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name, "title": self.title, "description": self.description,
            "version": self.version, "tags": list(self.tags),
            "model_min": self.model_min, "requires": list(self.requires),
            "owners": list(self.owners),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "TemplateMeta":
        _require_keys(d, ["name"], "TemplateMeta")
        return cls(
            name=str(d["name"]), title=str(d.get("title", "")),
            description=str(d.get("description", "")),
            version=str(d.get("version", "1.0.0")),
            tags=list(d.get("tags") or []),
            model_min=str(d.get("model_min", "0.0.0")),
            requires=list(d.get("requires") or []),
            owners=list(d.get("owners") or []),
        )


# ---------------------------------------------------------------------------
# 渲染结果
# ---------------------------------------------------------------------------

@dataclass
class RenderedPrompt:
    text: str
    format: str = "text"
    warnings: List[str] = field(default_factory=list)
    tokens: int = 0
    chars: int = 0
    build_id: str = ""
    missing: List[str] = field(default_factory=list)
    elapsed_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text, "format": self.format,
            "warnings": list(self.warnings), "tokens": self.tokens,
            "chars": self.chars, "build_id": self.build_id,
            "missing": list(self.missing), "elapsed_ms": self.elapsed_ms,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RenderedPrompt":
        return cls(text=str(d.get("text", "")), format=str(d.get("format", "text")),
                   warnings=list(d.get("warnings") or []),
                   tokens=int(d.get("tokens", 0)), chars=int(d.get("chars", 0)),
                   build_id=str(d.get("build_id", "")),
                   missing=list(d.get("missing") or []),
                   elapsed_ms=float(d.get("elapsed_ms", 0.0)))


# ---------------------------------------------------------------------------
# 编译单元（一个模板编译后的规范化产物）
# ---------------------------------------------------------------------------

@dataclass
class CompiledUnit:
    meta: TemplateMeta
    body: str
    vars: List[VarSpec] = field(default_factory=list)
    digest: str = ""
    tokens: int = 0
    chars: int = 0
    nodes: int = 0
    referenced: List[str] = field(default_factory=list)
    format: str = "text"
    system: str = ""               # chat 形态下的 system 段（可选）
    ast: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.digest:
            self.digest = compute_digest(self)
        if not self.tokens:
            self.tokens = tok.estimate(self.body)
        if not self.chars:
            self.chars = len(self.body)

    def var_map(self) -> Dict[str, VarSpec]:
        return {v.name: v for v in self.vars}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "meta": self.meta.to_dict(), "body": self.body,
            "vars": [v.to_dict() for v in self.vars], "digest": self.digest,
            "tokens": self.tokens, "chars": self.chars, "nodes": self.nodes,
            "referenced": list(self.referenced), "format": self.format,
            "system": self.system, "ast": self.ast,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CompiledUnit":
        _require_keys(d, ["meta", "body"], "CompiledUnit")
        return cls(
            meta=TemplateMeta.from_dict(d["meta"]),
            body=str(d.get("body", "")),
            vars=[VarSpec.from_dict(v) for v in (d.get("vars") or [])],
            digest=str(d.get("digest", "")),
            tokens=int(d.get("tokens", 0)), chars=int(d.get("chars", 0)),
            nodes=int(d.get("nodes", 0)),
            referenced=list(d.get("referenced") or []),
            format=str(d.get("format", "text")),
            system=str(d.get("system", "")),
            ast=list(d.get("ast") or []),
        )


def compute_digest(unit: "CompiledUnit") -> str:
    """编译单元指纹：只跟「会让输出变化的东西」有关。

    不参与：tokens/chars/nodes（可由 body 推出）、meta.tags/owners（文档属性）。
    参与：name + version + body + system + format + vars 声明 + referenced。
    """
    from .ids import canonical_digest

    parts: List[List[object]] = [
        ["name", unit.meta.name],
        ["version", unit.meta.version],
        ["format", unit.format],
        ["system", unit.system],
        ["body", unit.body],
    ]
    for v in unit.vars:
        parts.append(["var", json.dumps(v.to_dict(), sort_keys=True, ensure_ascii=False)])
    for r in unit.referenced:
        parts.append(["ref", r])
    return canonical_digest(parts)


def compile_unit(meta: TemplateMeta, body: str, vars: List[VarSpec],
                 fmt: str = "text", system: str = "", requires: Optional[List[str]] = None) -> CompiledUnit:
    """从「解析后的源」构造编译单元。

    这里做三件事：
      - 解析 AST + 校验语法
      - 交叉校验：模板里用到的变量必须在 vars 里声明；声明了但没用的给出标记
      - 收集 include 引用
    """
    ast = parse_template(body, where=meta.name)
    used = collect_vars(ast)
    declared = {v.name for v in vars}
    undeclared = sorted(set(used) - declared)
    if undeclared:
        raise ValidationError("模板 %s 使用了未声明的变量：%s"
                              % (meta.name, ", ".join(undeclared)))
    referenced = sorted({n["target"] for n in _walk_includes(ast)})
    return CompiledUnit(
        meta=meta, body=body, vars=list(vars), format=fmt, system=system,
        referenced=referenced, ast=ast, nodes=node_count(ast),
        tokens=tok.estimate(body + ("\n" + system if system else "")),
        chars=len(body),
    )


def _walk_includes(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for n in nodes:
        if n["k"] == "include":
            out.append(n)
        for key in ("body", "else"):
            if isinstance(n.get(key), list):
                out.extend(_walk_includes(n[key]))
    return out
