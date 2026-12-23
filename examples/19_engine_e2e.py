"""19: Engine 端到端 —— build → render → 守卫 → 账本 → 成本 → 批量。"""
import _bootstrap
from promptpack.config.loader import load_policy
from promptpack.persistence.paths import Workspace
from promptpack.runtime.engine import Engine


def main() -> None:
    root = _bootstrap.fresh_pack("ex19")
    ws = Workspace(root + "/.promptpack")
    eng = Engine(root, policy=load_policy("default"), workspace=ws)

    manifest = eng.build()
    _bootstrap.check(manifest["count"] == 8, "构建 8 个模板")
    _bootstrap.check(eng.ledger.count("build") >= 1, "build 入账")

    items = eng.list_templates()
    _bootstrap.check(len(items) == 8, "list_templates 列出 8 个")
    cr = next(i for i in items if i["name"] == "code-review")
    _bootstrap.check(cr["required_vars"] == ["language", "diff"],
                     "list_templates 给出必填变量")

    # 一次正常渲染
    res = eng.render("support-reply",
                     {"customer_name": "张三", "question": "订单没到"})
    _bootstrap.check(res.verdict == "ALLOW" and res.text, "正常渲染 ALLOW")
    _bootstrap.check(res.tokens > 0 and res.chars > 0, "带回 tokens / chars")
    _bootstrap.check(eng.ledger.count("render") >= 1, "render 入账")

    # 渲染结果命中守卫（凭据）→ DENY + 脱敏（default 预设 redact_secrets=True）
    leak = eng.render("support-reply",
                      {"customer_name": "李四",
                       "question": "这是密钥 ghp_abcdefghijklmnopqrstuvwxyz0123"})
    _bootstrap.check(leak.verdict == "DENY", "命中凭据 → verdict=DENY")
    _bootstrap.check("[REDACTED:" in leak.text, "脱敏后放行（不输出裸密钥）")
    _bootstrap.check("ghp_abcdefghijklmnopqrstuvwxyz0123" not in leak.text,
                     "危险原文没出去")
    _bootstrap.check(any("脱敏" in w for w in leak.warnings), "warnings 记录已脱敏")

    # 批量：一条失败不拖垮整批
    batch = eng.render_batch([
        {"name": "summarize", "values": {"title": "T", "content": "正文"}},
    ])
    _bootstrap.check(len(batch) == 1 and batch[0].text, "render_batch 跑通")

    # 成本核算：每次 render 都记一笔
    summary = eng.cost_summary()
    _bootstrap.check(summary["renders"] >= 3, "cost_summary 记了渲染次数：%s" % summary)
    _bootstrap.check(summary["rendered_tokens"] > 0 or summary["cached_tokens"] > 0,
                     "cost_summary 有 token 计量")
    _bootstrap.check(set(summary["by_template"]) >= {"support-reply", "summarize"},
                     "按模板分账")
    _bootstrap.check(eng.ledger.verify()["ok"], "账本整链校验通过")


if __name__ == "__main__":
    main()
