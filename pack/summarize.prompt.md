---
name: summarize
title: 文章摘要
version: 1.0.0
tags: [summary, reading]
format: text
vars:
  - name: title
    description: 文章标题
    type: string
    required: true
  - name: content
    description: 文章正文（最长 30000 字符）
    type: text
    required: true
    max_chars: 30000
  - name: length
    description: 摘要长度（短/中/长）
    type: string
    required: false
    default: 短
  - name: audience
    description: 目标读者
    type: string
    required: false
    default: 工程团队
---
# 任务
把下面这篇文章压成一段{{ length }}摘，给{{ audience }}看。

# 要求
- 先给一句话结论
- 再给 3 条要点，每条不超过 40 字
- 最后列出原文里「需要验证」的事实性说法

# 原文
标题：{{ title }}
{{ content }}
