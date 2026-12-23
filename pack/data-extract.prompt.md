---
name: data-extract
title: 结构化抽取
version: 1.0.0
tags: [extract, json, structured]
format: json
vars:
  - name: text
    description: 待抽取的原文
    type: text
    required: true
  - name: schema_hint
    description: 目标字段的 JSON 示例
    type: text
    required: false
    default: '{"entities": [], "amount": null, "deadline": null}'
---
# 任务
从下面文本中抽取结构化信息，严格按 JSON 输出，不要多余解释。

# 目标字段
{{ schema_hint }}

# 原文
{{ text }}
