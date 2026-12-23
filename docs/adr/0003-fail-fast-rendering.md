# ADR-0003：渲染必须 fail-fast（缺变量 / 缺 include 目标不静默）

**状态**：已采纳　**日期**：2026-12-23

## 背景

模板渲染最危险的失败模式是**静默**：

- 变量缺了 → 渲染成空串 → 模型看到一个「少了关键信息」的 prompt，但没人知道；
- include 目标的 loader 没传 → include 块整个丢了 → 输出缺一整节。

这两种都比抛异常严重：异常会被立刻发现，静默失败会被拿去调用模型、花钱、
产生看起来很正常的错结果。

## 决定

1. `validate()` **一次列出全部缺失的必填变量**（不是遇到第一个就抛），
   调用方能一次补齐；
2. 模板含 include 而 `loader is None` → 抛 `RenderError`，并在消息里写明
   「用 Engine.render 或 render(..., loader=registry.get)」；
3. 渲染结果里仍残留 `{% include %}`（loader 没给全）→ 同样抛错，不静默丢弃。

## 代价与取舍

- 代价：想「先随便渲染一下看看格式」时会被必填变量拦住。
- 取舍：正确性 > 随意性。实在想跳过，可以用 `default` 过滤器或把 `required`
  设成 false —— 但那必须**显式**写在模板里。

## 相关门禁

- `doctors.py` 的 c29「变量校验：缺必填报错、默认值生效」
- `tools/check_corpus.py` 的 `vars_corpus.jsonl`（20 条，含 V02 缺必填 / V14 类型不符）

## 真实 bug（这次踩到的）

修改 `render_ast` 时把 include 的占位符写成 `"{%include:%s%%}" % target`，
结果：
- `%%` 转义出 `%}` → 输出 `{%include:style-guide%}`（少一个 `}`）
- 更糟的是，展开后的文本里含 `%`（style-guide 里有「1 位小数」），
  再走 `%` 格式化就报 `%i format: a real number is required`。

**教训：永远不要用 `%` 格式化拼接模板文本。** 改成字符串拼接后消失。
