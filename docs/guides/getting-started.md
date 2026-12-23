# 快速上手

## 1. 写一份模板

`pack/my-task.prompt.md`：

```markdown
---
name: my-task
title: 我的任务
version: 1.0.0
tags: [demo]
format: text
vars:
  - name: topic
    type: string
    required: true
    description: 任务主题
  - name: detail
    type: text
    required: false
    default: 无
---
# 任务
围绕 {{ topic }} 展开。补充说明：{{ detail }}。
```

## 2. 编译

```bash
python -m promptpack build --pack pack
```

校验（语法 / 引用 / 环）→ 编译成编译单元 → 写对象存储 → 写 manifest。

## 3. 渲染

```bash
python -m promptpack render my-task --pack pack \
  -v topic=性能治理 -v detail=关注慢查询
```

支持 `--fmt text|chat|json`、`--strict`、`--out file.txt`。

## 4. 静态检查

```bash
python -m promptpack lint --pack pack
```

L001-L011：未声明变量、声明未使用、缺 description、缺 required/default、
缺 title、缺 tags、空模板、块标签嵌 `{{ }}`、include 没引号、变量名冲突、语法错。
