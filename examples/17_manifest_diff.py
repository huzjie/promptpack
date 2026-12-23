"""17: manifest 与差分 —— build_id 内容寻址（幂等）；改一个模板 → changed 命中。"""
import _bootstrap
from promptpack.registry.registry import Registry


def main() -> None:
    root = _bootstrap.fresh_pack("ex17")
    reg = Registry(root)
    m1 = reg.build()
    _bootstrap.check(m1["count"] == 8, "首建 8 个模板")
    _bootstrap.check(len(m1["build_id"]) == 16, "build_id 是 16 位内容寻址 id")
    _bootstrap.check(m1["schema"] == "promptpack/manifest/v1", "manifest 带 schema")

    # 幂等：不动的 pack 再 build → build_id 相同
    reg2 = Registry(root)
    m2 = reg2.build()
    _bootstrap.check(m2["build_id"] == m1["build_id"], "同输入 build_id 幂等")
    _bootstrap.check(m2["delta"]["is_same"] is True, "delta 报告无变化")

    # 改一个模板的正文 → build_id 变、delta.changed 命中它
    p = root + "/code-review.prompt.md"
    with open(p, encoding="utf-8") as f:
        src = f.read()
    with open(p, "w", encoding="utf-8") as f:
        f.write(src.replace("你是一名严谨的", "你是一名非常严谨的"))
    m3 = Registry(root).build()
    _bootstrap.check(m3["build_id"] != m1["build_id"], "改一个字 → build_id 变了")
    _bootstrap.check("code-review" in m3["delta"]["changed"],
                     "delta.changed 命中 code-review")
    _bootstrap.check(m3["delta"]["is_same"] is False, "delta 报告有变化")
    _bootstrap.check(m3.get("prev_build_id") == m1["build_id"],
                     "记下 prev_build_id 供漂移对比当基线")

    # 快照可回查
    snaps = reg.snapshots()
    _bootstrap.check(len(snaps) >= 2, "至少两个 snapshot")
    snap = reg.manifest.load_snapshot(m1["build_id"])
    _bootstrap.check(snap and snap["count"] == 8, "旧 snapshot 可加载")


if __name__ == "__main__":
    main()
