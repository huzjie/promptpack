"""14: include 展开 —— 片段引用带 loader；没 loader 不能悄悄丢一块。"""
import _bootstrap
from promptpack.contract.errors import RenderError
from promptpack.registry.registry import Registry
from promptpack.render import renderer as rnd


def main() -> None:
    reg = Registry(_bootstrap.PACK)
    unit = reg.get("report-author")
    _bootstrap.check(unit.referenced == ["style-guide"], "report-author 声明引用 style-guide")

    vals = {"topic": "性能治理", "notes": "- 慢查询占比 12%"}

    # 传 loader（registry.get）：include 被展开成 style-guide 正文
    rp = rnd.render(unit, vals, fmt="text", loader=reg.get)
    _bootstrap.check("写作风格约束" in rp.text or "数据与图片格式说明" in rp.text,
                     "include 目标正文被展开进来")
    _bootstrap.check("{%" not in rp.text, "展开后正文里没有残留 include 标签")
    _bootstrap.check("性能治理" in rp.text, "外层变量也渲染了")

    # 不传 loader：必须抛 RenderError —— 渲染出的 prompt 缺一整块，模型不会告诉你
    try:
        rnd.render(unit, vals, fmt="text")
        _bootstrap.check(False, "含 include 但没 loader 应抛错")
    except RenderError as exc:
        _bootstrap.check("include" in str(exc), "没 loader 时抛 RenderError")

    # 契约：不用 include 的模板，不传 loader 照样能渲染
    plain = rnd.render(reg.get("summarize"), {"title": "T", "content": "正文"}, fmt="text")
    _bootstrap.check("T" in plain.text, "无 include 的模板不需要 loader")

    # expand_includes 直接调：返回展开后的 body
    from promptpack.render.expand import expand_includes
    body = expand_includes(unit, reg.get)
    _bootstrap.check("style-guide" not in body and "数据与图片格式说明" in body,
                     "expand_includes 把片段替换成正文")


if __name__ == "__main__":
    main()
