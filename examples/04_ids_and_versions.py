"""04: id 与版本 —— 稳定 id（长度前缀防撞）+ 版本组件比较。"""
import _bootstrap
from promptpack.contract import ids


def main() -> None:
    _bootstrap.check(ids.slugify("Hello World!") == "hello-world", "slugify")
    _bootstrap.check(ids.slugify("") == "unnamed", "空串 → unnamed（不返回空串）")

    # 版本：组件级比较，不是字符串比较
    _bootstrap.check(ids.compare_versions("1.10.0", "1.2.0") == 1,
                     "1.10.0 > 1.2.0（字符串比较会错）")
    _bootstrap.check(ids.bump_version("1.2.3", "minor") == "1.3.0", "bump minor")
    _bootstrap.check(ids.bump_version("1.2.3", "patch") == "1.2.4", "bump patch")
    _bootstrap.check(ids.parse_version("v1.2") == (1, 2, 0), "v1.2 宽松解析")

    # 长度前缀：("a","bc") 与 ("ab","c") 不撞
    _bootstrap.check(ids.stable_id(["a", "bc"]) != ids.stable_id(["ab", "c"]),
                     "长度前缀防撞")

    # canonical_digest：顺序无关（等价于集合），但每项内部有序
    d1 = ids.canonical_digest([["k", "1"], ["j", "2"]])
    d2 = ids.canonical_digest([["j", "2"], ["k", "1"]])
    _bootstrap.check(d1 == d2, "canonical_digest 顺序无关")

    try:
        ids.parse_version("1.x.0")
    except ValueError:
        print("  ok: 版本非法抛 ValueError")


if __name__ == "__main__":
    main()
