---
name: report-author
title: 报告撰写（含片段引用）
version: 1.0.0
tags: [report, writing, composed]
format: text
vars:
  - name: topic
    description: 报告主题
    type: string
    required: true
  - name: notes
    description: 原始笔记 / 素材
    type: text
    required: true
  - name: audience
    description: 目标读者
    type: string
    required: false
    default: 工程团队
---
# 任务
基于下面的笔记，写一份给{{ audience }}看的短报告。

# 写作规范
{% include "style-guide" %}

# 主题
{{ topic }}

# 笔记
{{ notes }}
