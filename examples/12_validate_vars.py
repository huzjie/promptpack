"""12: 变量校验 —— 必填报错一次列全、默认值、类型收敛、枚举、超长。"""
import _bootstrap
from promptpack.contract.errors import VariableError
from promptpack.registry.registry import Registry
from promptpack.render import validate as vld


def main() -> None:
    reg = Registry(_bootstrap.PACK)
    unit = reg.get("code-review")

    # 缺必填：一次列出【全部】缺失，而不是撞一个改一个
    try:
        vld.validate(unit, {})
        _bootstrap.check(False, "缺必填应抛错")
    except VariableError as exc:
        _bootstrap.check("language" in str(exc) and "diff" in str(exc),
                         "两个必填变量一起报出来")
        _bootstrap.check("缺少必填变量" in str(exc), "错误信息说清是缺必填")

    # 默认值补上 + 可选变量缺省给 warning（不是 error）
    resolved, warns = vld.validate(unit, {"language": "python", "diff": "x"})
    _bootstrap.check(resolved["risk_level"] == "medium", "risk_level 用了默认值")
    _bootstrap.check(any("checklist" in w for w in warns), "可选变量缺失走 warning")

    # 类型收敛：number 接受数字串，boolean 接受 "true"/"1"
    from promptpack.contract.models import VarSpec
    _bootstrap.check(vld.coerce("42", VarSpec(name="n", type="number")) == 42.0,
                     "number 收敛数字串")
    _bootstrap.check(vld.coerce("true", VarSpec(name="b", type="boolean")) is True,
                     "boolean 收敛 true")
    _bootstrap.check(vld.coerce("0", VarSpec(name="b", type="boolean")) is False,
                     "boolean 收敛 0")
    # 真值的 bool 是原样接受；但 int 1 会被拒（bool 在 Python 里是 int 子类，这里专门挡）
    try:
        vld.coerce(1, VarSpec(name="b", type="boolean"))
        _bootstrap.check(False, "int 1 不应被当成 boolean")
    except VariableError as exc:
        _bootstrap.check("boolean" in str(exc), "int 1 不被当成 boolean")

    # 枚举越界
    try:
        vld.validate(unit, {"language": "cobol", "diff": "x"})
        _bootstrap.check(False, "枚举越界应抛错")
    except VariableError as exc:
        _bootstrap.check("枚举" in str(exc), "枚举越界报错")
    # 超长
    try:
        vld.validate(unit, {"language": "python", "diff": "x" * 20001})
        _bootstrap.check(False, "超长应抛错")
    except VariableError as exc:
        _bootstrap.check("超长" in str(exc), "max_chars 超长报错")

    # missing_report：只报缺的必填
    miss = vld.missing_report(unit, {"language": "python"})
    _bootstrap.check(miss == ["diff"], "missing_report 只报未提供的必填")

    # strict：未声明输入也算 warning
    _, w2 = vld.validate(unit, {"language": "python", "diff": "x", "extra_key": 1},
                         strict=True)
    _bootstrap.check(any("extra_key" in w for w in w2), "strict 报未声明输入")


if __name__ == "__main__":
    main()
