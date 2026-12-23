# 配方：把 promptpack 接进渲染管线

## 场景

你有一个 Agent / 应用要调 LLM，需要 prompt 可版本化、可守卫、可审计。

## 代码

```python
from promptpack.config.loader import load_policy
from promptpack.runtime.engine import Engine

eng = Engine("pack", policy=load_policy("default"))
eng.build()                                  # 编译 + 存对象 + 写 manifest

res = eng.render(
    "code-review",
    {"language": "python", "diff": diff_text, "checklist": ["并发", "越界"]},
    fmt="text",
)
print(res.verdict, res.tokens, res.cache_hit)
send_to_llm(res.text)
```

## 要点

1. `eng.build()` **每次进程启动跑一次**（幂等：同输入同 build_id）。
2. `eng.render` 返回值里带 `verdict` / `tokens` / `cache_hit` / `warnings` / `findings`；
   `DENY` 且策略开了 `redact_secrets` 时文本已脱敏、`verdict` 仍记 DENY。
3. 失败就抛异常：缺必填 → `VariableError`；守卫硬阻断 → `GuardError`；
   模板语法错 → `RenderError`。**用 try/except 接住并上报**。
4. 成本：`eng.cost_summary()` 看渲染次数与 token；缓存命中率看 `hit_rate`。
5. 审计：`eng.ledger.verify()` 每次上线前跑一遍即可。

## 批处理

```python
jobs = [{"name": "summarize", "values": {"title": t, "content": c}} for t, c in pairs]
results = eng.render_batch(jobs)   # 一条失败不拖垮整批
```
