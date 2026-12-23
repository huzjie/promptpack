"""11: 引用图 —— dependencies / dependents / impact / 环检测 / 拓扑序。"""
import os

import _bootstrap
from promptpack.contract.errors import ValidationError
from promptpack.registry.graph import ReferenceGraph
from promptpack.registry.registry import Registry


def main() -> None:
    reg = Registry(_bootstrap.PACK)
    g = reg.graph()

    # report-author include 了 style-guide
    _bootstrap.check(g.dependencies("report-author") == ["style-guide"],
                     "report-author 依赖 style-guide")
    _bootstrap.check(g.dependents("style-guide") == ["report-author"],
                     "style-guide 被 report-author 依赖")
    _bootstrap.check(list(g.impact("style-guide")) == ["report-author"],
                     "改 style-guide 的影响面含 report-author")
    _bootstrap.check(g.find_cycles() == [], "当前 pack 无环")

    # 拓扑序：被依赖者（style-guide）必须在依赖者（report-author）之前
    order = g.topological_order()
    _bootstrap.check(order.index("style-guide") < order.index("report-author"),
                     "拓扑序：被依赖者在前")
    _bootstrap.check(set(order) == set(reg.names()), "拓扑序覆盖全部模板")

    # 构造一个环：a→b→a
    g2 = ReferenceGraph.from_units([
        {"meta": {"name": "a"}, "referenced": ["b"]},
        {"meta": {"name": "b"}, "referenced": ["a"]},
    ])
    cyc = g2.find_cycles()
    _bootstrap.check(len(cyc) == 1 and set(cyc[0]) == {"a", "b"},
                     "环检测指出环上的全部节点")
    try:
        g2.topological_order()
        _bootstrap.check(False, "有环时拓扑序应抛错")
    except ValidationError as exc:
        _bootstrap.check("环" in str(exc), "有环 → 拓扑序抛 ValidationError")

    # 悬空引用
    g3 = ReferenceGraph.from_units([
        {"meta": {"name": "x"}, "referenced": ["ghost"]},
    ])
    issues = g3.validate()
    _bootstrap.check(any("ghost" in s for s in issues), "悬空引用被 validate 报出")

    # 传递闭包：c → b → a，改 a 影响 c 与 b
    g4 = ReferenceGraph.from_units([
        {"meta": {"name": "a"}, "referenced": []},
        {"meta": {"name": "b"}, "referenced": ["a"]},
        {"meta": {"name": "c"}, "referenced": ["b"]},
    ])
    _bootstrap.check(g4.impact("a") == {"b", "c"}, "传递闭包包含间接依赖")
    _bootstrap.check("a" not in g4.impact("a"), "影响面不含自己")


if __name__ == "__main__":
    main()
