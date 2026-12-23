"""模板语法：{{ var }} / {{ var | default:"x" }} / {{ var | upper }} / if / for + include。

语法刻意做得小（Mustache 风格，不是 Jinja）：

    {{ name }}                   变量
    {{ name | default:"未知" }}   缺省值（变量缺失时用）
    {{ name | upper }}           变换（upper / lower / trim / json / indent:4）
    {{ name | truncate:80 }}     截断到 N 字符（不截断转义字符）
    {% if cond %} ... {% else %} ... {% endif %}
    {% for item in items %} ... {% endfor %}
    {% include "shared/style" %} 引用另一个模板（引用图）

不支持「任意 Python 表达式」是**有意**的：模板来自人、来自仓库外，
不该被允许执行任意表达式。

解析器是「扫描器 + 栈式构建」而非常规表达式回溯：因为模板里可能出现
嵌套结构、字面量里带 `{` 等，正则很难处理。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from .errors import TemplateSyntaxError

# 两种标签：{{ 表达式 }} 与 {% 块 %}。用一个正则按出现顺序扫描，
# 靠第一个分隔符区分：`{{` 是表达式，`{%` 是块。
TAG_RE = re.compile(r"(\{\{|\{%)\s*(.*?)\s*(\}\}|%\})", re.S)
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")


# ---------------------------------------------------------------------------
# AST 节点（用 dict 表达，便于 json 序列化与跨进程传递）
# ---------------------------------------------------------------------------

def node_text(value: str) -> Dict[str, Any]:
    return {"k": "text", "v": value}


def node_var(name: str, filters: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {"k": "var", "name": name, "filters": filters}


def node_if(cond: str, body: List[Dict[str, Any]],
            else_body: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {"k": "if", "cond": parse_condition(cond), "cond_raw": cond,
            "body": body, "else": else_body}


def node_for(var: str, items: str, body: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {"k": "for", "var": var, "items": items, "body": body}


def node_include(target: str) -> Dict[str, Any]:
    return {"k": "include", "target": target}


# ---------------------------------------------------------------------------
# 原子词法：{{ ... }} 拆成 name + filters
# ---------------------------------------------------------------------------

def parse_atom(atom: str, where: str = "") -> Tuple[str, List[Dict[str, Any]]]:
    """把 `name | default:"x" | upper` 拆成 (name, filters)。"""
    atom = atom.strip()
    if not atom:
        raise TemplateSyntaxError("空表达式%s" % ((" @ " + where) if where else ""))
    parts = [p.strip() for p in atom.split("|")]
    name = parts[0].strip()
    if not IDENT_RE.match(name):
        raise TemplateSyntaxError("非法变量名 %r%s" % (name, (" @ " + where) if where else ""))
    filters: List[Dict[str, Any]] = []
    for raw in parts[1:]:
        if not raw:
            raise TemplateSyntaxError("过滤器中空段 %r" % atom)
        if ":" in raw:
            fname, arg = raw.split(":", 1)
            filters.append({"name": fname.strip(), "arg": arg.strip()})
        else:
            filters.append({"name": raw.strip(), "arg": None})
    return name, filters


def parse_condition(cond: str) -> Dict[str, Any]:
    """条件：`name` / `not name` / `name == "x"` / `name != "x"` / `a and b`。"""
    cond = cond.strip()
    if not cond:
        raise TemplateSyntaxError("空条件")
    if " and " in cond:
        return {"op": "and", "args": [parse_condition(x) for x in cond.split(" and ")]}
    if " or " in cond:
        return {"op": "or", "args": [parse_condition(x) for x in cond.split(" or ")]}
    if cond.startswith("not "):
        return {"op": "not", "arg": parse_condition(cond[4:])}
    for op in ("==", "!="):
        if op in cond:
            left, right = cond.split(op, 1)
            return {"op": op, "left": left.strip(), "right": _literal(right.strip())}
    return {"op": "truthy", "arg": cond}


def _literal(raw: str) -> Any:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    if raw in ("true", "True"):
        return True
    if raw in ("false", "False"):
        return False
    if raw in ("null", "None", "nil"):
        return None
    try:
        return int(raw)
    except ValueError:
        return raw


# ---------------------------------------------------------------------------
# 模板解析
# ---------------------------------------------------------------------------

def parse(template: str, where: str = "") -> List[Dict[str, Any]]:
    """扫描 {{ }}，构建节点树。语法错误抛 TemplateSyntaxError。"""
    if not isinstance(template, str):
        raise TemplateSyntaxError("模板必须是字符串")

    root: List[Dict[str, Any]] = []
    stack: List[Tuple[str, Dict[str, Any], List[Dict[str, Any]]]] = []
    buf: List[str] = []
    pos = 0

    def flush_text() -> None:
        if buf:
            target = stack[-1][2] if stack else root
            target.append(node_text("".join(buf)))
            buf.clear()

    def current() -> List[Dict[str, Any]]:
        return stack[-1][2] if stack else root

    for m in TAG_RE.finditer(template):
        buf.append(template[pos:m.start()])
        pos = m.end()
        opener, body, closer = m.group(1), m.group(2).strip(), m.group(3)
        if (opener == "{{") != (closer == "}}"):
            raise TemplateSyntaxError("标签分隔符不匹配：%s…%s%s"
                                      % (opener, body, closer))
        is_block = opener == "{%"
        if not body:
            raise TemplateSyntaxError("空标签 %s%s" % (opener, closer))
        flush_text()

        if is_block:
            if body.startswith("if "):
                cond = body[3:].strip()
                parse_condition(cond)
                node = node_if(cond, [], [])
                current().append(node)
                stack.append(("if", node, node["body"]))
            elif body == "else":
                if not stack or stack[-1][0] != "if":
                    raise TemplateSyntaxError("{% else %} 不在 if 块内")
                top = stack.pop()
                stack.append(("if", top[1], top[1]["else"]))
            elif body == "endif":
                if not stack or stack[-1][0] != "if":
                    raise TemplateSyntaxError("{% endif %} 不匹配")
                stack.pop()
            elif body.startswith("for "):
                rest = body[4:].strip()
                mm = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s+in\s+(.+)$", rest)
                if not mm:
                    raise TemplateSyntaxError("for 语法错误: %r" % rest)
                node = node_for(mm.group(1), mm.group(2).strip(), [])
                current().append(node)
                stack.append(("for", node, node["body"]))
            elif body == "endfor":
                if not stack or stack[-1][0] != "for":
                    raise TemplateSyntaxError("{% endfor %} 不匹配")
                stack.pop()
            elif body.startswith("include "):
                target = body[8:].strip()
                if len(target) >= 2 and target[0] == target[-1] and target[0] in "\"'":
                    target = target[1:-1]
                if not target:
                    raise TemplateSyntaxError("include 缺少目标")
                current().append(node_include(target))
            else:
                raise TemplateSyntaxError("未知块标签: {%% %s %%}" % body)
        else:
            name, filters = parse_atom(body, where)
            current().append(node_var(name, filters))

    buf.append(template[pos:])
    flush_text()

    if stack:
        raise TemplateSyntaxError("有未闭合的块：%s" % stack[-1][0])
    return root


# ---------------------------------------------------------------------------
# 变量引用收集 / 渲染
# ---------------------------------------------------------------------------

def collect_vars(nodes: List[Dict[str, Any]],
                 out: Optional[Dict[str, Dict[str, Any]]] = None,
                 in_branch: bool = False,
                 bound: Optional[set] = None) -> Dict[str, Dict[str, Any]]:
    """收集模板里引用的变量 → {name: {required: bool, ...}}。

    if 的 else 分支 / for 循环内的变量标为「非必有」（可能在运行时缺）。
    **for 的循环变量 (`{% for item in items %}` 里的 item) 不是模板变量** ——
    它由循环绑定，必须排除在变量表之外（否则会被当成「必填但永远没人填」）。
    """
    if out is None:
        out = {}
    if bound is None:
        bound = set()
    for n in nodes:
        k = n["k"]
        if k == "var":
            name = n["name"]
            if name.split(".")[0] in bound:
                continue
            has_default = any(f["name"] == "default" for f in n["filters"])
            info = out.setdefault(name, {"name": name, "required": True})
            if in_branch or has_default:
                info["required"] = False
        elif k == "if":
            for name in _cond_vars(n["cond"]):
                if name.split(".")[0] in bound:
                    continue
                info = out.setdefault(name, {"name": name, "required": True})
                if in_branch:
                    info["required"] = False
            collect_vars(n["body"], out, True, bound)
            collect_vars(n["else"], out, True, bound)
        elif k == "for":
            inner = set(bound)
            inner.add(n["var"])
            # 循环的「集合」本身（items）是模板变量，要收集
            src = n["items"].split(".")[0]
            if src not in bound:
                info = out.setdefault(src, {"name": src, "required": True})
                if in_branch:
                    info["required"] = False
            collect_vars(n["body"], out, True, inner)
    return out


def _cond_vars(cond: Dict[str, Any]) -> List[str]:
    op = cond.get("op")
    if op in ("and", "or"):
        res: List[str] = []
        for a in cond["args"]:
            res.extend(_cond_vars(a))
        return res
    if op == "not":
        return _cond_vars(cond["arg"])
    if op in ("==", "!="):
        return [cond["left"]] if IDENT_RE.match(cond["left"]) else []
    if op == "truthy":
        return [cond["arg"]] if IDENT_RE.match(cond["arg"]) else []
    return []


def render_ast(nodes: List[Dict[str, Any]], ctx: Dict[str, Any]) -> str:
    """按 AST 渲染。变量取 ctx 值（缺失 → ""，但调用方应已用 validate 拦住）。"""
    out: List[str] = []
    for n in nodes:
        k = n["k"]
        if k == "text":
            out.append(n["v"])
        elif k == "var":
            val = _lookup_path(ctx, n["name"], "")
            out.append(_apply_filters(val, n["filters"]))
        elif k == "if":
            cond = n["cond"]
            parsed = parse_condition(cond) if isinstance(cond, str) else cond
            out.append(render_ast(n["body"] if _eval_cond(parsed, ctx) else n["else"], ctx))
        elif k == "for":
            items = _lookup_path(ctx, n["items"], [])
            if not isinstance(items, list):
                items = []
            for item in items:
                sub = dict(ctx)
                sub[n["var"]] = item
                out.append(render_ast(n["body"], sub))
        elif k == "include":
            # include 在 render 阶段由调用方先展开（render.renderer 里 expand_includes）。
            # 走到这里说明没给 loader —— **不要**静默丢弃，也不要用 % 拼字符串
            # （body 里的 % 会被当成格式符，报 "unsupported format character"）。
            out.append("{% include \"" + str(n["target"]) + "\" %}")
    return "".join(out)


def _lookup_path(ctx: Dict[str, Any], name: str, default: Any) -> Any:
    cur: Any = ctx
    for part in str(name).split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit():
            idx = int(part)
            cur = cur[idx] if 0 <= idx < len(cur) else default
        else:
            return default
    return cur


def _eval_cond(cond: Dict[str, Any], ctx: Dict[str, Any]) -> bool:
    op = cond["op"]
    if op == "and":
        return all(_eval_cond(a, ctx) for a in cond["args"])
    if op == "or":
        return any(_eval_cond(a, ctx) for a in cond["args"])
    if op == "not":
        return not _eval_cond(cond["arg"], ctx)
    if op in ("==", "!="):
        left = _lookup_path(ctx, cond["left"], None)
        right = cond["right"]
        eq = left == right
        return eq if op == "==" else not eq
    if op == "truthy":
        val = _lookup_path(ctx, cond["arg"], None)
        if isinstance(val, str):
            return bool(val.strip())
        return bool(val)
    return False


def _apply_filters(val: Any, filters: List[Dict[str, Any]]) -> str:
    for f in filters:
        name = f["name"]
        arg = f.get("arg")
        if name == "default":
            if val is None or val == "":
                val = _literal(arg) if arg is not None else ""
        elif name == "upper":
            val = str(val).upper()
        elif name == "lower":
            val = str(val).lower()
        elif name == "trim":
            val = str(val).strip()
        elif name == "json":
            val = json.dumps(val, ensure_ascii=False)
        elif name == "truncate":
            n = int(arg) if arg else 80
            s = str(val)
            val = s if len(s) <= n else s[: max(0, n - 1)] + "…"
        elif name == "indent":
            n = int(arg) if arg else 2
            pad = " " * n
            val = "\n".join(pad + line for line in str(val).splitlines())
        elif name == "join":
            sep = str(_literal(arg)) if arg is not None else ", "
            val = sep.join(str(x) for x in (val or []))
        else:
            raise TemplateSyntaxError("未知过滤器: %r" % name)
    return "" if val is None else str(val)


def node_count(nodes: List[Dict[str, Any]]) -> int:
    """AST 节点总数（用于「模板规模」指标与 doctor 检查）。"""
    n = 0
    for x in nodes:
        n += 1
        for key in ("body", "else"):
            if isinstance(x.get(key), list):
                n += node_count(x[key])
    return n
