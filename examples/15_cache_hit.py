"""15: 缓存命中 —— 内容寻址的 cache_key；同输入第二次命中，不同输入不串。"""
import _bootstrap
from promptpack.config.loader import load_policy
from promptpack.persistence.paths import Workspace
from promptpack.runtime.engine import Engine


def main() -> None:
    root = _bootstrap.fresh_pack("ex15")
    ws = Workspace(root + "/.promptpack")
    pol = load_policy("default")
    eng = Engine(root, policy=pol, workspace=ws)
    eng.build()

    vals = {"language": "go", "diff": "x := 1"}
    r1 = eng.render("code-review", vals, fmt="text")
    _bootstrap.check(r1.cache_hit is False and r1.verdict == "ALLOW",
                     "第一次渲染不命中（verdict=ALLOW）")
    r2 = eng.render("code-review", vals, fmt="text")
    _bootstrap.check(r2.cache_hit is True, "同输入第二次命中缓存")
    _bootstrap.check(r2.text == r1.text and r2.tokens == r1.tokens,
                     "命中返回的文本与 token 一致")
    _bootstrap.check(r2.digest == r1.digest, "命中结果 digest 一致")

    # 不同变量值 → 不命中（cache_key 是内容寻址）
    r3 = eng.render("code-review", {"language": "go", "diff": "y := 2"},
                    fmt="text")
    _bootstrap.check(r3.cache_hit is False, "变量值不同 → 不串缓存")

    # 不同形态 → 不命中（fmt 进 cache_key）
    r4 = eng.render("code-review", vals, fmt="json")
    _bootstrap.check(r4.cache_hit is False, "形态不同 → 不命中")

    stats = eng.cache_stats()
    _bootstrap.check(stats["files"] >= 2, "缓存落盘了条目：%s" % stats)
    _bootstrap.check(stats["bytes"] > 0, "缓存有字节数")
    _bootstrap.check(eng.clear_cache() > 0, "clear_cache 清掉条目")
    r5 = eng.render("code-review", vals, fmt="text")
    _bootstrap.check(r5.cache_hit is False, "清缓存后重新渲染")


if __name__ == "__main__":
    main()
