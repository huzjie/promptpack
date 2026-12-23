"""02: frontmatter 解析 —— 缩进递归下降（列表项是对象也能解析）。

演示：嵌套 vars（列表项是对象）、内联数组、`|` 块、未闭合报错。
"""
import _bootstrap
from promptpack.contract.frontmatter import parse_source, split_frontmatter

SRC = """---
name: demo
version: 1.0.0
tags: [a, b, c]
description: |
  第一行
  第二行
vars:
  - name: language
    type: string
    required: true
    enum: [python, go]
  - name: diff
    type: text
    max_chars: 20000
    description: 待评审的 diff
---

# 正文
你好 {{ language }}
"""


def main() -> None:
    meta, body = parse_source(SRC)

    _bootstrap.check(meta["name"] == "demo", "name 解析")
    _bootstrap.check(meta["tags"] == ["a", "b", "c"], "内联数组")
    _bootstrap.check(meta["description"] == "第一行\n第二行", "`|` 块")
    _bootstrap.check(len(meta["vars"]) == 2, "嵌套 vars 列表有 2 项")
    _bootstrap.check(meta["vars"][0]["name"] == "language", "列表项对象第 1 个字段")
    _bootstrap.check(meta["vars"][0]["enum"] == ["python", "go"], "列表项里的内联数组")
    _bootstrap.check(meta["vars"][1]["type"] == "text", "列表项对象第 2 项类型")
    _bootstrap.check("# 正文" in body, "正文保留")

    # 没有 frontmatter 的纯文本
    meta2, body2 = parse_source("just text")
    _bootstrap.check(meta2 == {} and body2 == "just text", "无 frontmatter 时原样")

    # 未闭合必须报错
    try:
        split_frontmatter("---\nname: x\n")
    except Exception as exc:
        print("  ok: 未闭合 frontmatter 报错:", type(exc).__name__)
    else:
        raise AssertionError("未闭合居然通过了")


if __name__ == "__main__":
    main()
