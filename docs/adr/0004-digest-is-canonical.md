# ADR-0004：编译单元 digest 是 canonical digest（与内容 sha 分开）

**状态**：已采纳　**日期**：2026-12-23

## 背景

一个编译单元（模板 → CompiledUnit）要回答两个问题：

1. 「它变了吗？」→ 需要**稳定指纹**
2. 「对象存哪儿？」→ 需要**寻址键**

一开始我用同一套 sha256 算这两个，结果是对象存储的 key 与 manifest 里记的
digest 对不上（实测：manifest 说 `3d30bf4d…`，对象存的是 `d6f183f2…`）。

**后果**：`old_unit(digest)` 永远找不到旧版本 → 漂移对比永远显示「新增」，
根本看不出改了 body 还是改了变量。

## 决定

两套机制，各司其职：

| 用途 | 机制 | 值怎么算 |
|---|---|---|
| 变没变 | `CompiledUnit.digest` | `canonical_digest`：把「会影响输出」的字段（name/version/format/system/body/vars/refs）按长度前缀排序后整体 sha256 |
| 对象寻址 | `ObjectStore.put_keyed(digest, obj)` | **以 digest 为键**存文件；读回时校验「JSON 里的 digest 字段 == key」 |

`digest` 不含 tokens/chars/nodes（它们可由 body 推出）也不含 tags/owners
（文档属性，不影响渲染输出）。

## 为什么不用整份 JSON 的 sha

因为整份 JSON 包含 tokens 字段 —— tokens 从 body 算出来，改了 body 当然
tokens 也变，那 digest 就「和 body 绑定」了。但反过来：**body 没变时，
tokens 一定没变**（估算函数是纯函数），所以只看 tokens 无法区分
「改了 body」和「只是文档字段变了」。canonical digest 把这两类分开。

## store 的双重校验

`_read_verified()` 现在支持两种寻址：

1. 内容寻址：`sha(data) == key`
2. key 寻址：`json.loads(data)["digest"] == key`

第二种情况下「改一个字节」依然会被抓到（要么 JSON 解析失败，要么 digest 对不上）。
`tools/check_claims.py` 与 `doctor` 的 c34/c35 覆盖了这两条。
