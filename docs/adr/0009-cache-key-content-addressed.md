# ADR-0009：缓存 key 必须内容寻址（改一个字就不命中）

**状态**：已采纳　**日期**：2026-12-23

## 背景

渲染缓存能省掉重复渲染。但缓存做不对会**返回错的 prompt**：

- key 只含模板名 → 改了模板还返回旧结果；
- key 只含 digest 不含 values → 换了变量值还返回旧结果。

## 决定

`cache_key(unit, values, fmt, strict)` 由 canonical_digest 算，参与字段：

- `meta.name` / `meta.version`
- `unit.digest`（模板内容指纹 → 模板改了 key 就变）
- `values`（每个值 `json.dumps(sort_keys=True)` → 改了值 key 变）
- `fmt` / `strict`（渲染形态不同、严格模式不同 → 结果不同）

## 为什么缓存是「可复现性」的一部分

缓存里存的是完整 `RenderedPrompt`（含 tokens）。同样的输入在 ttl 内必须给出
同样的输出 —— 否则「这次 145 token，下次 150」会让账本对不上。

## ttl 语义

`ts + ttl < now` → 不命中（**不是删了才不命中**）。`doctor` c33 验「不同值不串」，
`tests/test_runtime.py::TestCacheKey::test_ttl_expiry` 验过期。

## 超上限不缓存

`put()` 里 `len(data) > max_bytes` 直接不写 —— 缓存不该比结果还大。
