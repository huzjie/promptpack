"""10: Registry 校验 —— 加载目录、编译、查名字/版本、校验引用图与改名重名。"""
import os
import shutil

import _bootstrap
from promptpack.registry.registry import Registry


def main() -> None:
    root = _bootstrap.fresh_pack("ex10")
    reg = Registry(root)            # 会在 root 下建 .promptpack 工作区
    units = reg.load(refresh=True)
    _bootstrap.check(len(units) == 8, "pack 里 8 个模板都能编译")
    _bootstrap.check(len(reg.names()) == 8, "names() 去重后 8 个")

    u = reg.get("code-review")
    _bootstrap.check(u.meta.name == "code-review" and u.meta.version == "1.0.0",
                     "get() 按名字取到编译单元")
    _bootstrap.check(u.tokens > 0 and u.digest, "编译单元带 tokens 与 digest")
    _bootstrap.check(reg.versions("code-review") == ["1.0.0"], "版本列表")

    issues = reg.validate()
    _bootstrap.check(issues == [], "整包校验无问题：%s" % (issues or ""))

    # 加一个 include 了不存在模板的文件 → 校验必须报悬空引用
    bad = os.path.join(root, "broken.prompt.md")
    with open(bad, "w", encoding="utf-8") as f:
        f.write("---\nname: broken\nversion: 1.0.0\ntitle: 坏模板\ntags: [x]\n"
                "---\n# 任务\n{% include \"no-such-template\" %}\n")
    reg2 = Registry(root)
    issues2 = reg2.validate()
    _bootstrap.check(any("no-such-template" in s for s in issues2),
                     "悬空 include 被 validate() 抓到")
    os.remove(bad)

    # 同 name 同 version 出现两次 → 视为重复
    dup = os.path.join(root, "code-review-dup.prompt.md")
    shutil.copy(os.path.join(root, "code-review.prompt.md"), dup)
    reg3 = Registry(root)
    issues3 = reg3.validate()
    _bootstrap.check(any("重复" in s or "出现" in s for s in issues3),
                     "重名重复版本被 validate() 抓到：%s" % issues3[:1])


if __name__ == "__main__":
    main()
