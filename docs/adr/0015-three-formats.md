# ADR-0015：三形态渲染（text / chat / json）与「文本优先」

**状态**：已采纳　**日期**：2026-12-23

## 决定

`render(unit, values, fmt)` 支持三种输出：

| fmt | 形态 | 用途 |
|---|---|---|
| text | 纯文本 | 直接当 prompt；绝大多数调用 |
| chat | `{"messages": [{role, content}, ...]}` | 对话型模型；按节拆消息 |
| json | `{template, version, text, vars, sections}` | 下游结构化约束 / 评估 |

## chat 形态怎么拆

- 有 `system:` 字段 → 第一条 system 消息；
- 没有 → **第一个一级节**当 system，其余节各一条 user 消息；
- 每节带标题（`# 角色` 这种）—— 节标题是 prompt 的一部分，丢了语义就变了。

**不猜「哪段是角色」**：不靠关键词判断「这一段是 system」，
那样换个模板就错。规则简单到可以预测。

## json 形态

`sections` 里给 `{id, title, tokens}`，方便下游做「只取某节」或「按节做
约束解码」；`vars` 给实际用的值（含默认值补上的）。

## 关键取舍

`text` 是默认形态。chat/json 都是「给需要的人用的」，不强迫所有人。
预设里 `chat-format` / `json-format` 用 `default_format` 改默认值。
