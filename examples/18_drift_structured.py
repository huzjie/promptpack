"""18: 漂移结构化 diff —— 定位到 body / vars / refs，区分 significant 与 whitespace_only。"""
import _bootstrap
from promptpack.persistence.snapshot import structured_diff
from promptpack.registry.registry import Registry
from promptpack.runtime.drift import drift_report


def _unit(name, body, version="1.0.0", vars_=None, refs=None, fmt="text"):
    return {"meta": {"name": name, "version": version}, "body": body,
            "system": "", "format": fmt, "vars": vars_ or [],
            "referenced": refs or [], "digest": "x", "tokens": 10}


def main() -> None:
    # 只改空白 → whitespace_only，不算 significant
    a = _unit("t", "# 角色\n你是一名评审员。\n\n# 任务\n看 diff")
    b = _unit("t", "# 角色\n你是一名评审员。\n# 任务\n看 diff")
    d = structured_diff(a, b)
    _bootstrap.check(d["whitespace_only"] is True, "只改空白 → whitespace_only")
    _bootstrap.check("body(whitespace)" in d["changed_fields"],
                     "changed_fields 标 body(whitespace)")
    _bootstrap.check(d["significant"] is False, "空白改动不喊重大变更")

    # 改实质内容 → body 变了
    c = _unit("t", "# 角色\n你是一名资深评审员。\n\n# 任务\n看 diff 并给结论\n# 输出\n1. a\n2. b")
    d2 = structured_diff(a, c)
    _bootstrap.check("body" in d2["changed_fields"], "实质改动标 body")
    _bootstrap.check(d2["sections"], "节级定位给出 sections 列表")
    _bootstrap.check(d2["significant"] is True, "新增节 → significant")

    # 变量增删改
    v1 = [{"name": "x", "type": "string"}]
    v2 = [{"name": "x", "type": "string", "required": False},
          {"name": "y", "type": "string"}]
    d3 = structured_diff(_unit("t", "b", vars_=v1), _unit("t", "b", vars_=v2))
    _bootstrap.check("vars:~x" in d3["changed_fields"], "改变量声明标 vars:~x")
    _bootstrap.check("vars:+y" in d3["changed_fields"], "新增变量标 vars:+y")

    # 旧单元不存在 → 新增
    d4 = structured_diff(None, b)
    _bootstrap.check(d4["changed_fields"] == ["新增"] and d4["significant"],
                     "无基线 → 记新增")

    # 端到端：改 pack 里的模板 → drift_report 指向它
    root = _bootstrap.fresh_pack("ex18")
    reg = Registry(root)
    reg.build()                       # 基线 snapshot
    p = root + "/triage.prompt.md"
    with open(p, encoding="utf-8") as f:
        src = f.read()
    with open(p, "w", encoding="utf-8") as f:
        f.write(src + "\n# 补充\n不要猜队列，不确定就选 other。\n")
    rep = drift_report(reg)
    names = [r["name"] for r in rep["changed"]]
    _bootstrap.check("triage" in names, "drift_report 抓到 triage 变化：%s" % names)
    row = next(r for r in rep["changed"] if r["name"] == "triage")
    _bootstrap.check("body" in row["changed_fields"], "结构化定位到 body 字段")
    _bootstrap.check(rep["significant"], "significant 列表非空")


if __name__ == "__main__":
    main()
