"""06: 策略预设 —— 10 份预设（预算 / 守卫开关 / 渲染形态各不相同）。"""
import _bootstrap
from promptpack.config.loader import load_all, load_policy, preset_names
from promptpack.contract.policy import Policy


def main() -> None:
    names = preset_names()
    _bootstrap.check(len(names) >= 8, "预设数量 >= 8：%d" % len(names))
    print("  预设:", ", ".join(names))

    rows = load_all()
    _bootstrap.check(all(r["ok"] for r in rows), "全部预设合法")

    budgets = {r["policy"].budget_tokens for r in rows}
    _bootstrap.check(len(budgets) >= 5, "预算取值有区分度：%d 种" % len(budgets))

    # 取两个极端
    small = load_policy("small-context")
    large = load_policy("large-context")
    _bootstrap.check(small.budget_tokens < large.budget_tokens, "小预算 < 大预算")
    _bootstrap.check(small.max_items_per_bucket == 3, "小预算最多 3 条")
    _bootstrap.check(large.allow_over_budget, "大预算允许超预算")

    strict = load_policy("strict")
    _bootstrap.check(strict.guard_deny_pii, "strict 里 PII 也阻断")

    privat = load_policy("privacy-first")
    _bootstrap.check(not privat.cache_enabled, "privacy-first 不缓存")

    _bootstrap.check(Policy().validate() == [], "内置默认合法")

    try:
        load_policy("nope")
    except FileNotFoundError:
        print("  ok: 未知预设抛 FileNotFoundError（不返回默认值）")


if __name__ == "__main__":
    main()
