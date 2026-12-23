"""01: 模板语法 —— 变量 / 过滤器 / if / for / include。

「语法是小而确定的」：不是 Jinja，不支持任意表达式。
这一篇演示基本语法、过滤器、条件块、循环，以及「语法错会抛错」。
"""
import _bootstrap
from promptpack.contract.template import parse, render_ast, collect_vars
from promptpack.contract.errors import TemplateSyntaxError


def main() -> None:
    ast = parse("Hello {{ name | upper }}!")
    _bootstrap.check(render_ast(ast, {"name": "world"}) == "Hello WORLD!",
                     "变量 + upper 过滤器")

    _bootstrap.check(
        render_ast(parse('{{ x | default:"N/A" }}'), {}) == "N/A",
        "default 过滤器：缺失时给默认值")

    _bootstrap.check(
        render_ast(parse("{% if ok %}YES{% else %}NO{% endif %}"), {"ok": True}) == "YES",
        "if/else 分支")

    _bootstrap.check(
        render_ast(parse("{% for x in xs %}{{ x }};{% endfor %}"), {"xs": [1, 2]}) == "1;2;",
        "for 循环")

    # 过滤器的链式使用
    _bootstrap.check(
        render_ast(parse("{{ t | trim | truncate:6 }}"), {"t": "  hello world  "}) == "hello…",
        "trim + truncate 过滤器链")

    # collect_vars：for 的循环变量不是模板变量
    vs = collect_vars(parse("{% for item in items %}{{ item }}{% endfor %}"))
    _bootstrap.check("item" not in vs and "items" in vs,
                     "for 循环变量不算模板变量：只收集 items")

    # 语法错误必须抛（不静默）
    for bad in ("{{ 123 }}", "{% if x %}no end", "{{}}"):
        try:
            parse(bad)
        except TemplateSyntaxError:
            print("  ok: 语法错误被拒:", bad)
        else:
            raise AssertionError("居然解析成功: %s" % bad)


if __name__ == "__main__":
    main()
