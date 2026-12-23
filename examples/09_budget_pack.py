"""09: 预算装配 —— 只装整条、装不下就丢，且「丢了什么」必须可见。"""
import _bootstrap
from promptpack.contract.budget import Entry, fit, pack, assemble_text


def main() -> None:
    e1 = Entry("msg-1", "facts", "first line here", priority=5)
    e2 = Entry("msg-2", "facts", " ".join(["word"] * 30), priority=4)
    e3 = Entry("msg-3", "facts", "third one", priority=3)
    _bootstrap.check(e1.tokens > 0 and e2.tokens > e1.tokens, "token 已按文本估算")

    # 单桶 fit：quota 只装得下 e1 + e3，e2 整条不装
    quota = e1.tokens + e3.tokens
    res = fit([e1, e2, e3], quota=quota)
    _bootstrap.check([e.item_id for e in res.selected] == ["msg-1", "msg-3"],
                     "选中的是 priority 高的 e1 与装得下的 e3")
    _bootstrap.check(res.omitted == ["msg-2"], "e2 整条被省略，而不是被截断")
    _bootstrap.check(res.used_tokens == quota, "用量恰好等于配额（一条没多装）")
    _bootstrap.check(res.used_ratio > 0, "used_ratio 可算")

    # 排序：priority 降序 + 同优先级保持输入顺序（稳定排序）
    a = Entry("a", "facts", "x", priority=1)
    b = Entry("b", "facts", "y", priority=1)
    c = Entry("c", "facts", "z", priority=9)
    r2 = fit([a, b, c], quota=1000)
    _bootstrap.check([e.item_id for e in r2.selected] == ["c", "a", "b"],
                     "高优先级在前，同级保持原序")

    # 按桶装配：未知桶不报错，但会被记进 omitted（偷偷丢掉更难查）
    entries = [
        Entry("i1", "instructions", "系统指令", priority=1),
        Entry("f1", "facts", "事实一", priority=1),
        Entry("t1", "tool_outputs", "工具输出", priority=1),
        Entry("u1", "mystery", "未知桶的条目", priority=1),
    ]
    pk = pack(entries, {"instructions": 1000, "facts": 1000,
                        "tool_outputs": 1000, "recent_turns": 1000})
    _bootstrap.check("u1" in pk.omitted, "未知桶条目进 omitted")
    _bootstrap.check(pk.note.startswith("省略 1 条"), "note 明说省略了几条")
    _bootstrap.check(pk.per_bucket["facts"] == entries[1].tokens, "per_bucket 分桶计量")
    _bootstrap.check(pk.budget_tokens == 4000, "budget 是各桶配额之和")

    # 装配成最终文本
    txt = assemble_text(pk.selected, quota=pk.budget_tokens, header="## 上下文")
    _bootstrap.check("### [1] i1" in txt and "## 上下文" in txt, "装配文本带序号与头")
    print("  pack note:", pk.note)


if __name__ == "__main__":
    main()
