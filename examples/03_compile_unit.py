"""03: 编译单元 —— 模板 → CompiledUnit（digest 内容寻址）。

改 body → digest 变；改 tags → digest 不变。
digest 只跟「会让渲染结果变化的东西」有关。
"""
import _bootstrap
from promptpack.contract.models import TemplateMeta, VarSpec, compile_unit, CompiledUnit


def main() -> None:
    meta = TemplateMeta(name="demo", title="演示", tags=["a"])
    vars1 = [VarSpec(name="x", description="变量 x")]
    a = compile_unit(meta, "hi {{ x }}", vars1)
    b = compile_unit(meta, "hi {{ x }}!", vars1)
    c = compile_unit(TemplateMeta(name="demo", tags=["a", "b"]), "hi {{ x }}", vars1)

    _bootstrap.check(a.digest != b.digest, "改 body → digest 变")
    _bootstrap.check(a.digest == c.digest, "只改 tags → digest 不变")
    _bootstrap.check(a.tokens > 0 and b.tokens > 0, "tokens 已估算")
    _bootstrap.check(a.nodes == 3, "AST 节点数：文本 'hi ' + 变量 + 尾文本")

    # 往返不丢字段
    rt = CompiledUnit.from_dict(a.to_dict())
    _bootstrap.check(rt.digest == a.digest and rt.meta.name == "demo", "to_dict/from_dict 往返")

    # 未声明的变量 → 编译报错（默认严格；loader 层会自动补）
    try:
        compile_unit(TemplateMeta(name="x"), "hi {{ y }}", [])
    except Exception as exc:
        print("  ok: 未声明变量报错:", str(exc)[:40])
    else:
        raise AssertionError("未声明变量居然通过了")

    # vendored 常量：digest 长度
    _bootstrap.check(len(a.digest) == 64, "digest 是 sha256 hex（64 位）")


if __name__ == "__main__":
    main()
