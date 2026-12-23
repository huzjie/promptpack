"""变量校验：必填 / 类型 / 枚举 / 长度 / 默认值。

校验顺序（ADR-0013）：
  1. 先补默认值（`default` 声明的字段）→ 缺了也先用默认
  2. 再看 required：缺且无默认 → VariableError（一次列出全部缺失，不是遇到第一个就抛）
  3. 类型校验（string/text/number/boolean/array/object）
  4. enum 校验
  5. max_chars 校验

「一次列出全部缺失」是硬需求：调用方一次就能补齐，不用撞一次改一个。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ..contract.errors import VariableError
from ..contract.models import CompiledUnit, VarSpec


def coerce(value: Any, spec: VarSpec) -> Any:
    """把输入值收敛到声明类型（不合法抛 VariableError）。"""
    t = spec.type
    if t in ("string", "text"):
        if value is None:
            return ""
        if isinstance(value, (dict, list)):
            raise VariableError("变量 %s 期望 %s，收到 %s"
                                % (spec.name, t, type(value).__name__))
        return str(value)
    if t == "number":
        if isinstance(value, bool):
            raise VariableError("变量 %s 期望 number，收到 bool" % spec.name)
        try:
            return float(value) if not isinstance(value, int) else value
        except (TypeError, ValueError):
            raise VariableError("变量 %s 期望 number，收到 %r" % (spec.name, value))
    if t == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.lower() in ("true", "false", "1", "0"):
            return value.lower() in ("true", "1")
        raise VariableError("变量 %s 期望 boolean，收到 %r" % (spec.name, value))
    if t == "array":
        if isinstance(value, (list, tuple)):
            return list(value)
        raise VariableError("变量 %s 期望 array，收到 %s"
                            % (spec.name, type(value).__name__))
    if t == "object":
        if isinstance(value, dict):
            return value
        raise VariableError("变量 %s 期望 object，收到 %s"
                            % (spec.name, type(value).__name__))
    raise VariableError("变量 %s 的类型 %r 未知" % (spec.name, t))


def validate(unit: CompiledUnit, values: Optional[Dict[str, Any]] = None,
             strict: bool = False) -> Tuple[Dict[str, Any], List[str]]:
    """校验并返回 (补齐后的 values, warnings)。

    strict=True：未声明的额外输入也算问题（warnings 里给出来）。
    """
    values = dict(values or {})
    warnings: List[str] = []
    resolved: Dict[str, Any] = {}
    errors: List[str] = []

    declared = unit.var_map()
    for name, spec in declared.items():
        if name in values and values[name] is not None and values[name] != "":
            try:
                resolved[name] = coerce(values[name], spec)
            except VariableError as exc:
                errors.append(str(exc))
                continue
        elif spec.default is not None:
            resolved[name] = spec.default
        elif spec.required:
            errors.append("缺少必填变量 %r" % name)
        else:
            warnings.append("可选变量 %r 未提供（渲染为空串）" % name)

    # enum / max_chars
    for name, spec in declared.items():
        if name not in resolved:
            continue
        val = resolved[name]
        if spec.enum and val not in spec.enum:
            errors.append("变量 %s 的值 %r 不在枚举 %s 中"
                          % (name, val, spec.enum))
        if spec.max_chars and isinstance(val, str) and len(val) > spec.max_chars:
            errors.append("变量 %s 超长：%d > %d"
                          % (name, len(val), spec.max_chars))

    if strict:
        extra = sorted(set(values) - set(declared))
        for name in extra:
            warnings.append("未声明的额外输入 %r（会被忽略）" % name)

    if errors:
        raise VariableError("变量校验失败（%s）：%s"
                            % (unit.meta.name, "; ".join(errors)))
    return resolved, warnings


def missing_report(unit: CompiledUnit, values: Optional[Dict[str, Any]] = None
                   ) -> List[str]:
    """只报告缺失的必填变量（给「我要填什么」用）。"""
    values = values or {}
    out: List[str] = []
    for spec in unit.vars:
        if spec.required and spec.default is None and spec.name not in values:
            out.append(spec.name)
    return out
