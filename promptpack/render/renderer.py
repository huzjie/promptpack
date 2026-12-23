"""渲染器：编译单元 + 变量值 → RenderedPrompt（text / chat / json）。

三形态（ADR-0015）：
  text —— 一份纯文本，直接当 prompt 用；
  chat —— messages 列表：[{role: system, content}, {role: user, content}]，
           `system:` 字段单独成 system 消息；正文按一级节 `# 角色 / # 任务`
           拆成多个 user 块（保持顺序、每节带标题）；
  json —— {template, version, vars, text, sections}，方便下游做结构化约束。

渲染结果把 tokens / chars / build_id 一并带回，调用方不用二次计算——
因为「渲染时的长度」和「渲染后的长度」不一致（过滤/截断会变），
账本要记的必须是**真正送出去的**那一个。
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

from ..contract import tokens as tok
from ..contract.chunk import chunk
from ..contract.errors import RenderError
from ..contract.models import CompiledUnit, RenderedPrompt
from ..contract.template import parse, render_ast
from . import validate as vld
from .expand import expand_includes


def render(unit: CompiledUnit, values: Optional[Dict[str, Any]] = None,
           fmt: Optional[str] = None, strict: bool = False,
           loader=None) -> RenderedPrompt:
    """渲染一个编译单元。

    loader: 给 include 目标用的 (name) -> CompiledUnit；为 None 时 include 不展开。
    """
    t0 = time.time()
    values = values or {}
    fmt = fmt or unit.format or "text"
    if fmt not in ("text", "chat", "json"):
        raise RenderError("未知渲染形态: %r" % fmt)

    # 1) 变量校验（会补默认值 / 抛 VariableError）
    resolved, warnings = vld.validate(unit, values, strict=strict)

    # 2) include 展开（需要 loader）
    body = unit.body
    if unit.referenced:
        if loader is None:
            # 模板里有 include 却没人提供 loader：不能悄悄把这一段丢掉 ——
            # 渲染出来的 prompt 会缺一整块，模型不会告诉你「少了东西」。
            raise RenderError(
                "模板 %s 含 include（%s），但没有提供 loader（用 Engine.render "
                "或 render(..., loader=registry.get) 才有）"
                % (unit.meta.name, ", ".join(unit.referenced)))
        body = expand_includes(unit, loader)

    # 3) 渲染
    try:
        ast = parse(body, where=unit.meta.name)
        text = render_ast(ast, resolved)
    except Exception as exc:            # noqa: BLE001
        raise RenderError("渲染 %s 失败：%s" % (unit.meta.name, exc))

    if "{%" in text and "include" in text:
        # 还有未展开的 include（loader 没给 / 目标缺失）—— 提示但不静默
        warnings.append("存在未展开的 include 片段（可能是没有传 loader）")

    if fmt == "chat":
        out_text = _to_chat(text, unit)
    elif fmt == "json":
        out_text = _to_json(unit, text, resolved)
    else:
        out_text = text

    missing = vld.missing_report(unit, resolved)
    return RenderedPrompt(
        text=out_text, format=fmt, warnings=warnings,
        tokens=tok.estimate(out_text), chars=len(out_text),
        build_id="", missing=missing,
        elapsed_ms=round((time.time() - t0) * 1000, 3),
    )


def _to_chat(text: str, unit: CompiledUnit) -> str:
    """text → chat 消息的 JSON 序列化。

    约定：
      - `system:` 字段（若有）成 system 消息；
      - 否则第一个一级节（`# ...`）之前的内容到第一个 `# ` 之前为 system？
        不——更稳的做法：整份按节拆，每节一条 user 消息，节标题保留。
        这样不猜「哪段是角色」。
    """
    messages: List[Dict[str, str]] = []
    if unit.system:
        messages.append({"role": "system", "content": unit.system})
    sections = chunk(text)
    non_empty = [s for s in sections if s.text.strip()]
    if non_empty and not unit.system:
        messages.append({"role": "system", "content": non_empty[0].text})
        rest = non_empty[1:]
    else:
        rest = non_empty
    for s in rest:
        messages.append({"role": "user", "content": s.text})
    if not messages:
        messages.append({"role": "user", "content": text})
    return json.dumps({"messages": messages}, ensure_ascii=False, indent=2)


def _to_json(unit: CompiledUnit, text: str, resolved: Dict[str, Any]) -> str:
    sections = chunk(text)
    payload = {
        "template": unit.meta.name,
        "version": unit.meta.version,
        "text": text,
        "vars": resolved,
        "sections": [{"id": s.section_id, "title": s.title,
                      "tokens": s.tokens} for s in sections],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render_plain(unit: CompiledUnit, values: Dict[str, Any]) -> str:
    """只要文本（不带统计）。"""
    return render(unit, values, fmt="text").text
