# ADR-0011：HTML 报告里所有文本必须转义

**状态**：已采纳　**日期**：2026-12-23

## 背景

看板 / 报告会把模板名、摘要、渲染结果贴进 HTML。模板正文是用户写的，
其中可能含 `<script>`（或者更常见：`<div>` 标签被浏览器吃掉格式）。

## 决定

`report/render.py` 里**唯一的拼接方式**是 `_e()`（`html.escape(s, quote=True)`），
任何进入 HTML 的字段都走它：

- `render_html(title, sections)` 的 title / heading / body / 表格单元格
- `render_bundle_html` 的 rows
- `web/server.py` 的 `_dashboard_html`（它复用 `render_html`）

`<pre>` 里的内容也转义 —— 不要把「已转义」当例外。

## 门禁

- `tests/test_runtime.py::TestReport::test_html_escapes`
- `doctor` 的 HTML 相关检查

## 同时约束

web 层的「只读」：看板没有写接口，唯一的 POST 是 `/api/render`（只读渲染，
不落盘不写账本以外的任何东西）。路径参数白名单 `^[a-z0-9][a-z0-9._-]{0,63}$`
—— `..` 直接被拒。body 上限 1MB，**先读完再回 413**（Windows 上提前关连接
会 WinError 10053）。
