# ADR-0001：分层依赖（10 层单向）

**状态**：已采纳　**日期**：2026-12-23

## 背景

promptpack 有 contract / guards / config / persistence / registry / render /
runtime / report / web / cli 十块。如果不定义依赖方向，任何文件都能 import
任何文件，改起来一时快，过两个月就变成一团。

## 决定

层号越大越靠上，**只能向上 import**（数字大的可以 import 数字小的）：

| 层 | 模块 | 职责 |
|---|---|---|
| 0 | `contract` | 纯数据模型 + 纯函数（模板 AST、ids、tokens、policy） |
| 1 | `guards` `config` | 守卫规则表、策略预设加载 |
| 2 | `persistence` | 工作区路径、对象存储、哈希链账本、manifest、snapshot |
| 3 | `registry` | 模板目录 → 编译单元 → 引用图 |
| 4 | `render` | 变量校验、include 展开、三形态渲染 |
| 5 | `runtime` | Engine、缓存、成本、基线、漂移 |
| 6 | `report` | 文本 / HTML / JSON 报告、lint |
| 7 | `web` | 只读看板 + render 接口 |
| 8 | `cli` | 命令行（唯一允许 import `evals` 的层） |
| 旁路 | `evals` | doctor 自检、语料回归 |

## 为什么这样做

1. **contract 零内部依赖**：这一层的单测不用建工作区、不用起服务，跑得飞快
   （132 条单测 2 秒）。
2. **registry 不碰渲染、render 不碰磁盘**：编译与渲染可以分开测。
3. **cli 是唯一入口**：所有副作用都从 cli 发起，便于审计。

## 门禁

`tools/check_layers.py` 扫全包 import，**扫到 0 条 import 必须 FAIL**——
沉默失效的检查器比没有更糟。实测 73 条 import 全部合规。
