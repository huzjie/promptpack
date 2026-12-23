# ADR-0002：守卫四值裁决 ERROR > DENY > ASK > ALLOW

**状态**：已采纳　**日期**：2026-12-23

## 背景

守卫扫一段文本，结果有四种情况，但很容易被压成两种（发现 / 没发现）：

- 内容干净 → 放行
- 内容有凭据 → 阻断
- 内容有 PII → **提醒，别阻断**（误杀常见）
- 守卫自己炸了 → ??? ← 最容易被并进「阻断」

## 决定

**四值**，优先级写死：`ERROR > DENY > ASK > ALLOW`。

`ScanReport.verdict` 是**现算的 property**（不是初始化时算一次）：

```python
@property
def verdict(self):
    if self.error:        # 守卫自己出错
        return "ERROR"
    if any(f.action == "DENY" for f in live):
        return "DENY"
    if any(f.action == "ASK" for f in live):
        return "ASK"
    return "ALLOW"
```

## 为什么这是对的

- `ERROR` 单独成值：调用方分得清「内容危险」和「检查器坏了」。检查器坏了要报警，
  不是直接 deny —— deny 会让人以为是内容真的有问题。
- `ASK` 不是「弱化版的 DENY」：PII（邮箱、手机号）在正常的 PR 评审里天天出现，
  默认 DENY 会让整个守卫被关掉。`ASK` 的语义是「有发现，但由你判断」。
- **verdict 是现算的**：人工排除误报时只改 `report.excluded`，verdict 立刻跟着变，
  不需要另写一个 `recompute()`（那就是两份逻辑，必然漂移）。

## 踩坑

第一版「发现即 DENY」── 结果所有带邮箱的文档全被拦。改成四值之后 PII 是 ASK，
默认 `guard_deny_pii=False` 时 PII 组规则**根本不参与**（`active_rules` 过滤），
既噪音小，也仍然能在 `strict` / `privacy-first` 预设里全开。
