"""单文件 prompt 源解析：`---` 包裹的 frontmatter + 正文。

为什么自己写而不引 PyYAML：零依赖是硬约束，而这里需要的 YAML 子集很窄
（标量 / 内联数组 / 缩进块列表 / 列表项里的多字段对象 / 多行 `|` 块）。

支持的 YAML 子集：

    name: reviewer
    version: 1.0.0
    tags: [review, pr]
    vars:
      - name: diff
        type: text
        required: true
      - name: note
        type: string
    body: |
      line1
      line2

实现要点（ADR-0008）：**按缩进递归下降**，而不是「逐行 + 特殊分支」——
后者在「列表项是对象、对象里又有嵌套」时就会错乱（第一版就栽在这里）。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from .errors import ValidationError

_FENCE = "---"


def split_frontmatter(text: str) -> Tuple[str, str]:
    """返回 (frontmatter_raw, body)。没有 frontmatter 时前者为空串。

    规则：文件必须以 `---` 行开头（允许 BOM 与前置空行），且在正文前
    有第二个 `---` 行。找不到闭合的 `---` 抛 ValidationError（别悄悄把
    frontmatter 当正文）。
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines()
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines) or lines[i].strip() != _FENCE:
        return "", text
    start = i + 1
    for j in range(start, len(lines)):
        if lines[j].strip() == _FENCE:
            fm = "\n".join(lines[start:j])
            body = "\n".join(lines[j + 1:])
            return fm, body
    raise ValidationError("frontmatter 未闭合（缺少第二个 ---）")


def _scalar(v: str) -> Any:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    low = v.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "~", ""):
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def _inline_list(raw: str) -> List[str]:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    out: List[str] = []
    cur = ""
    quote = ""
    for ch in inner:
        if quote:
            cur += ch
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
            cur += ch
        elif ch == ",":
            out.append(str(_scalar(cur)))
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(str(_scalar(cur)))
    return out


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _split_key(text: str) -> Optional[Tuple[str, str]]:
    """把 `key: value` 拆开；不在引号里的第一个冒号才是分隔符。

    支持 `key: "a: b"` 这类值里带冒号的情况。
    """
    quote = ""
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == ":":
            key = text[:i].strip()
            if not key:
                return None
            return key, text[i + 1:].strip()
    return None


# ---------------------------------------------------------------------------
# 递归下降解析
# ---------------------------------------------------------------------------

def _parse_block(lines: List[str], start: int, min_indent: int) -> Tuple[Any, int]:
    """从 start 行开始解析一个「块」，返回 (值, 下一行索引)。

    块的首行缩进决定这一块的层级（缩进 > min_indent 才属于本块）。
    """
    i = start
    n = len(lines)

    def skip_blank(j: int) -> int:
        while j < n and (not lines[j].strip() or lines[j].lstrip().startswith("#")):
            j += 1
        return j

    i = skip_blank(i)
    if i >= n:
        return None, i
    if _indent_of(lines[i]) <= min_indent:
        return None, i

    block_indent = _indent_of(lines[i])
    first = lines[i].strip()

    # --- 列表块 ---
    if first.startswith("- ") or first == "-":
        items: List[Any] = []
        while i < n:
            ln = lines[i]
            if not ln.strip() or ln.lstrip().startswith("#"):
                i += 1
                continue
            if _indent_of(ln) != block_indent or not ln.lstrip().startswith("- "):
                break
            item_text = ln.strip()[2:].strip()
            item_indent = block_indent + 2
            kv = _split_key(item_text)
            if kv is not None:
                # 列表项是对象：第一行是 key: value，后续更深缩进的行属于该对象
                obj: Dict[str, Any] = {}
                key, val = kv
                i, obj_val = _consume_after_key(lines, i + 1, val, item_indent)
                obj[key] = obj_val
                # 同对象内的后续 `k: v` 行
                while i < n:
                    ln2 = lines[i]
                    if not ln2.strip() or ln2.lstrip().startswith("#"):
                        i += 1
                        continue
                    if _indent_of(ln2) != item_indent or ln2.lstrip().startswith("- "):
                        break
                    kv2 = _split_key(ln2.strip())
                    if kv2 is None:
                        break
                    k2, v2 = kv2
                    i, val2 = _consume_after_key(lines, i + 1, v2, item_indent)
                    obj[k2] = val2
                items.append(obj)
            else:
                items.append(_scalar(item_text))
                i += 1
        return items, i

    # --- 对象块 ---
    if _split_key(first) is not None:
        obj = {}
        while i < n:
            ln = lines[i]
            if not ln.strip() or ln.lstrip().startswith("#"):
                i += 1
                continue
            if _indent_of(ln) != block_indent:
                break
            kv = _split_key(ln.strip())
            if kv is None:
                break
            key, val = kv
            i, obj_val = _consume_after_key(lines, i + 1, val, block_indent)
            obj[key] = obj_val
        return obj, i

    # --- 纯量块 ---
    return _scalar(first), i + 1


def _consume_after_key(lines: List[str], i: int, val: str,
                       key_indent: int) -> Tuple[int, Any]:
    """处理 `key: value` 里的 value 部分：内联数组 / `|` 块 / 嵌套块 / 标量。"""
    if val == "|" or val == ">":
        # 多行块；空行保留，缩进取块内最小缩进
        block: List[str] = []
        j = i
        n = len(lines)
        while j < n:
            ln = lines[j]
            if ln.strip() and _indent_of(ln) <= key_indent:
                break
            block.append(ln)
            j += 1
        non_empty = [l for l in block if l.strip()]
        cut = min((_indent_of(l) for l in non_empty), default=0)
        text = "\n".join(l[cut:] if l.strip() else "" for l in block).rstrip()
        return j, text

    if val.startswith("[") and val.endswith("]"):
        return i, _inline_list(val)

    if val == "":
        # 嵌套块：下一行的缩进必须大于 key 的缩进
        sub, j = _parse_block(lines, i, key_indent)
        return j, sub if sub is not None else ""

    return i, _scalar(val)


def parse_yaml_subset(raw: str) -> Dict[str, Any]:
    """解析 frontmatter 文本 → dict。"""
    lines = raw.splitlines()
    value, _ = _parse_block(lines, 0, -1)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationError("frontmatter 顶层必须是对象（得到 %s）"
                              % type(value).__name__)
    return value


def parse_source(text: str) -> Tuple[Dict[str, Any], str]:
    """解析单个 prompt 源文件 → (meta_dict, body)。"""
    fm_raw, body = split_frontmatter(text)
    if not fm_raw.strip():
        return {}, body
    return parse_yaml_subset(fm_raw), body


def looks_like_prompt(text: str) -> bool:
    """启发式判断是不是一个 prompt 源文件（有 frontmatter 或有 {{ }}）。"""
    return bool(re.search(r"\{\{\s*[A-Za-z_]", text)) or text.lstrip().startswith(_FENCE)
