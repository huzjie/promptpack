---
name: translation
title: 技术文档翻译
version: 1.0.0
tags: [translate, docs]
format: chat
vars:
  - name: source
    description: 待翻译原文
    type: text
    required: true
  - name: target_lang
    description: 目标语言
    type: string
    required: false
    default: 中文
  - name: glossary
    description: 术语表（可选，逐条 - 术语）
    type: array
    required: false
---
# 翻译任务
把下面的技术文档译成{{ target_lang }}。术语保持准确，代码块不译。

{% if glossary %}# 术语表
{% for term in glossary %}- {{ term }}
{% endfor %}{% endif %}
# 原文
{{ source }}
