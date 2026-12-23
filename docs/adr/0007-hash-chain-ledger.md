# ADR-0007：哈希链账本（改一条、删一条、调顺序都会被 verify 抓到）

**状态**：已采纳　**日期**：2026-12-23

## 背景

「谁在什么时候渲染了什么、花了多少 token、守卫给了什么 verdict」需要有
**不可抵赖**的记录。普通 JSONL 改动不会被发现。

## 决定

每条记录：

```
entry_hash = H(seq | ts | kind | name | digest | tokens | verdict | prev_hash)
```

- `seq` 必须从 0 连续 → 删一条就断；
- `prev_hash` 必须等于上一条的 `entry_hash` → 改一条就断；
- `entry_hash` 必须等于字段重算值 → 改字段就断。

`verify()` 返回 `{ok, count, head}`，失败抛 `LedgerError` 并指出**第几行**
（「第 3 条 prev_hash 与上一条不衔接」）。

## 两个细节

1. **canonical 序列化**：`json.dumps(..., sort_keys=True, separators=(",",":"))`
   —— 不这样的话，字典顺序变化会让 hash 在跨进程/跨平台时不一致。
2. **时间戳用 UTC**（`%Y-%m-%dT%H:%M:%SZ`）：本地时区会随机器不同而变。

## 为什么不存「完整 payload」

账本只存「哈希 + 摘要」不存原文 —— 账本是审计用的，不是备份。原文在对象存储里
（内容寻址，天然不可改）。两者互相印证。

## 门禁

- `doctor` c36：「账本：哈希链可校验、改字段即断」
- `tests/test_persistence.py::TestLedger::test_tamper_breaks_chain`
- `schemas/ledger.schema.json`
