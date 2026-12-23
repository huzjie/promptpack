"""稳定 id 与内容指纹。

两条规则：
  1. **逻辑 id 与内容指纹分离**：包 id 由「包名 + 版本」决定，内容变了 id 不变；
     指纹（digest）单独算，改一个字符就变。
  2. **digest 防撞**：长度前缀 + 排序 + POSIX 路径，避免 ("a","bc") 与
     ("ab","c") 撞同一个 hash。
"""

from __future__ import annotations

import hashlib
import re
from typing import Iterable, List, Sequence

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_HASH_LEN = 12


def slugify(text: str) -> str:
    """归一化成 kebab-case；空串返回 `unnamed`（不返回空串，否则地址失效）。"""
    s = _SLUG_RE.sub("-", text.strip().lower()).strip("-")
    return s or "unnamed"


def parse_version(v: str) -> tuple:
    """宽松解析 semver：`1.2.3` / `v1.2` / `1` → (major, minor, patch)。

    解析失败抛 ValueError —— 版本号是身份的一部分，不能猜。
    """
    raw = str(v).strip().lstrip("vV")
    if not raw:
        raise ValueError("空版本号")
    parts = raw.split(".")
    while len(parts) < 3:
        parts.append("0")
    out: List[int] = []
    for p in parts[:3]:
        if not p.isdigit():
            raise ValueError("版本号片段不是数字: %r" % v)
        out.append(int(p))
    return tuple(out)


def compare_versions(a: str, b: str) -> int:
    """a > b → 1；a < b → -1；相等 → 0。组件级比较，不是字符串比较。"""
    va, vb = parse_version(a), parse_version(b)
    return (va > vb) - (va < vb)


def bump_version(v: str, part: str = "patch") -> str:
    """升版本。part ∈ {major, minor, patch}。"""
    major, minor, patch = parse_version(v)
    if part == "major":
        return "%d.0.0" % (major + 1)
    if part == "minor":
        return "%d.%d.0" % (major, minor + 1)
    if part == "patch":
        return "%d.%d.%d" % (major, minor, patch + 1)
    raise ValueError("未知的版本层级: %r" % part)


def short_hash(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()[:_HASH_LEN]


def stable_id(parts: Sequence[object]) -> str:
    """长度前缀 + 排序 → 稳定短 id。

    之所以不直接 `"|".join(parts)`：
    ("a", "bc") 与 ("ab", "c") 会得到同一个串 `a|bc`。长度前缀消除了这种歧义。
    """
    items = [str(p) for p in parts]
    joined = "\x1f".join("%d:%s" % (len(i), i) for i in items)
    return short_hash(joined.encode("utf-8"))


def canonical_digest(parts: Iterable[Sequence[object]]) -> str:
    """对整个「部件列表」算 canonical digest。

    先把每个部件按长度前缀展开、排序，再整体 hash ——
    顺序无关（等价于集合），但每个部件自身是有序的（名字+值成对）。
    """
    rows = sorted(
        "\x1f".join("%d:%s" % (len(str(x)), str(x)) for x in p)
        for p in parts
    )
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


def file_digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
