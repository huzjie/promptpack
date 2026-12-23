# ADR-0016：缓存的作用域与「缓存命中也要入账」

**状态**：已采纳　**日期**：2026-12-23

## 决定

1. **缓存命中也要写账本**（`kind=render, verdict=CACHE_HIT`）——
   不然「省了多少」这件事查不到；
2. 缓存命中**也要记入 cost**（`cached_tokens += tokens`）——
   `saving_ratio = cached / (rendered + cached)` 的分母要含缓存省下的那部分，
   否则「省了多少」永远是 0；
3. 缓存文件放 `<ws>/.promptpack/cache/<key>.json`，key 前缀 32 位；
4. `cache_enabled=False` 时不查也不写（preset `ci-pipeline` 就是这么设的：
   每次 CI 要跑最新模板）。

## 为什么不把缓存做成 global

工作区级缓存：不同工作区的模板不同，混在一起会串。`Workspace` 已经是
「一个 pack 一个工作区」的概念，缓存挂在它上面最自然。

## 「缓存不是优化，是可复现性」

如果同样的输入两次 tokens 不同（比如第一次渲染了 145，第二次 150），
账本里的数字就没有意义了。所以缓存里存的是**完整 RenderedPrompt**
（text + tokens + chars + warnings），命中时原样返回。
