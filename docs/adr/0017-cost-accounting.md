# ADR-0017：成本核算只算「真正送出去」的 token

**状态**：已采纳　**日期**：2026-12-23

## 决定

```
rendered_tokens = Σ 非命中渲染的 tokens
cached_tokens   = Σ 缓存命中省下的 tokens
gross_tokens    = rendered + cached
saving_ratio    = cached / gross
hit_rate        = cache_hits / renders
```

`CostAccumulator` 逐次记录，`summary()` 一次给全。

## 为什么不「拍脑袋」

- 只说 `rendered_tokens` 会让人以为「花了这么多」——但没有「不缓存会花多少」
  的对照，这个数没有意义；
- 只说 `saved` 也不对：真正该看的是 **rendered**（送出去的），
  saved 是「缓存省下的」，两者加起来才是「不缓存时的总量」。

## 不做的事：不猜钱

`usd(tokens, price_per_1k)` 只是纯函数：单价由调用方按自己的模型填。
本项目不内置价格表（价格会变，内置就会过期）。

## 口径门禁

`tools/check_claims.py` 校验 README / project.json 里的数字与实测一致。
经验：**规模数字必须在全部测试/示例补完之后重新统计再定稿**，别沿用
中途快照（12-13 todocode 曾把 165 写成 152）。
