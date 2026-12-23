# ADR-0010：漂移的显著度阈值（空白变化不算「重大变更」）

**状态**：已采纳　**日期**：2026-12-23

## 背景

漂移报告如果每次格式化/改缩进都喊「重大变更」，人第三次之后就会无视它
（跟「误报会毁掉所有警告」同一个道理）。

## 决定

`structured_diff(old, new)` 输出 `significant` 布尔值，规则：

1. 某个节（按 `chunk` 切的）token 数变化 **> 25%** → significant；
2. 新增节 / 删除节 → significant；
3. 模板是新增的 → `changed_fields = ["新增"]`，significant；
4. 只有空白变化（`_squash()` 后相同）→ `whitespace_only = True`，**不** significant。

同时 `changed_fields` 精确到：`version` / `body` / `system` /
`vars:+x` / `vars:-x` / `vars:~x` / `refs` / `format`。

## 为什么不是只看 digest

digest 变了只知道「变了」，不知道为什么变。结构化 diff 能说
「summarize 的 body 变了，h2-2 节 5 → 8 token」—— 这才是人能 review 的信息。

## 基线取「上一个 build」

`drift_report` 在没指定 `since` 时取 `manifest.prev_build_id` 对应的 snapshot。
**不能取当前 manifest**：那它和磁盘上的模板永远一致，比出来恒为空。

`Registry.build()` 里记录 `prev_build_id`，顺带把 `delta`（added/removed/changed）也写进 manifest。
