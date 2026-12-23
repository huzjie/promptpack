---
name: triage
title: 工单分诊
version: 1.0.0
tags: [ops, triage, queue]
format: text
vars:
  - name: ticket
    description: 工单原文
    type: text
    required: true
  - name: queues
    description: 可用队列列表
    type: array
    required: false
    default: [billing, tech, account, other]
---
# 任务
把工单分到正确队列，并给优先级（P0-P3）。

# 工单内容
{{ ticket }}

# 可用队列
{% for q in queues %}- {{ q }}
{% endfor %}
# 输出
只输出三行：队列 / 优先级 / 理由（不超过 20 字）
