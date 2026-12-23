# ADR-0008：frontmatter 解析用「缩进递归下降」，不用逐行特判

**状态**：已采纳　**日期**：2026-12-23

## 背景

零第三方依赖 → 自己写 YAML 子集解析器。第一版是「逐行 + 特殊分支」：

- 顶层 `key: value` 一行；
- 顶层 `key:` 下面收集 `- `（列表）或 `k: v`（对象）

结果在「列表项是对象」上直接挂掉：

```yaml
vars:
  - name: language
    type: string
  - name: diff
    type: text
```

第一版把 `- name: language` 当成「列表里的一项字符串 `name: language`」，
而 `type: string` 那行又被当成「顶层的 type 键」—— 解析结果 `vars` 是一个
字符串列表，`_vars_from_list` 直接报「frontmatter.vars 必须是列表」。

## 决定

**按缩进的递归下降**：

```
_parse_block(lines, start, min_indent):
  找第一个缩进 > min_indent 的行 → 它的缩进就是块缩进
  如果以 "- " 开头 → 列表块：每项可能是标量，也可能是「对象」
    对象的后续字段：缩进 == 块缩进 + 2 的 `k: v` 行
  如果有 "k: v" → 对象块：递归解析每个值
      值可能是 `|` 块 / `[内联数组]` / 空（→ 嵌套块，递归）
```

关键函数 `_split_key`：**只认不在引号里的第一个冒号** —— 让
`key: "a: b"` 的值里带冒号不会切错。

## 踩坑

`_consume_after_key` 对「空值 + 下一行缩进」的判断：`_parse_block(lines, i, key_indent)`
里 min_indent 传的是**键自己的缩进**，不是 +1。传错的话嵌套块会被夹断。

## 测试

`tests/test_contract.py::TestFrontmatter`（4 条）覆盖：split / 嵌套 vars /
`|` 块 / 未闭合报错。
