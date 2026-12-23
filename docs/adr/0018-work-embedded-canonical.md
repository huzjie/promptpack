# ADR-0018：预算装配只装整条（不截断），省略要可见

**状态**：已采纳　**日期**：2026-12-23

## 背景

「上下文预算装配」最直觉的做法是：放不下就截断最后一条。
截断的问题是**断在半句**，模型会去补全那半句（这是 hallucination 的
经典来源）。

## 决定

（这是 `contract/budget.py` 的约定，供上层 `render` 与外部调用者使用）

1. `fit(entries, quota)`：按 `priority` 降序排，**整条**能放进就放，
   放不进就丢并记进 `omitted` —— 不做部分截取；
2. `pack(entries, quota_by_bucket)`：四桶分别 fit；
   **输出必带 `省略 N 条（预算不足）：id1, id2…` 的 note**；
3. `assemble_text()`：每条带上 `### [序号] item_id` 标题，便于模型引用。

## 为什么不「静默丢弃」

模型不知道「还有东西没看到」就不会说「我要这个」。
把省略的数写出来，模型才会点名 `我要看 id3`。

## 相关

- 本项目的预算不是直接做「上下文拼接」用的，而是给 prompt 的
  「渲染结果是否超预算」做判断依据（`Policy.budget_tokens`）。
- 四桶比例：`instructions 40% / facts 30% / tool_outputs 20% / recent_turns 10%`，
  `policy.validate()` 校验比例之和为 1。
