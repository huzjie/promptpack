"""13: 三形态渲染 —— text / chat / json，同一份模板三种送法。"""
import json

import _bootstrap
from promptpack.contract.errors import RenderError
from promptpack.registry.registry import Registry
from promptpack.render import renderer as rnd


def main() -> None:
    reg = Registry(_bootstrap.PACK)
    unit = reg.get("code-review")
    vals = {"language": "python", "diff": "def f():\n    return 1\n",
            "checklist": ["空指针", "并发"]}

    # text：直接就是一段文本，变量与循环都替换掉
    t = rnd.render(unit, vals, fmt="text")
    _bootstrap.check("python 代码评审员" in t.text, "变量替换进文本")
    _bootstrap.check("空指针" in t.text and "并发" in t.text, "for 循环展开")
    _bootstrap.check(t.tokens > 0 and t.chars == len(t.text), "带 tokens / chars")
    _bootstrap.check(t.format == "text", "format=text")

    # chat：messages 列表，system 字段单独成一条消息
    c = rnd.render(unit, vals, fmt="chat")
    payload = json.loads(c.text)
    _bootstrap.check("messages" in payload and len(payload["messages"]) >= 1,
                     "chat 形态是 messages 数组")
    _bootstrap.check(payload["messages"][0]["role"] in ("system", "user"),
                     "消息带 role")
    _bootstrap.check(all("content" in m for m in payload["messages"]),
                     "每条消息都有 content")

    # json：结构化，带 template / version / vars / sections
    j = rnd.render(unit, vals, fmt="json")
    pj = json.loads(j.text)
    _bootstrap.check(pj["template"] == "code-review", "json 形态带模板名")
    _bootstrap.check(pj["version"] == "1.0.0", "json 形态带版本号")
    _bootstrap.check("python" in pj["text"], "json 形态带渲染后的正文")
    _bootstrap.check(isinstance(pj["sections"], list) and pj["sections"],
                     "json 形态带节切分")

    # 未知形态 → RenderError（不悄悄当 text 处理）
    try:
        rnd.render(unit, vals, fmt="markdown")
        _bootstrap.check(False, "未知形态应抛错")
    except RenderError:
        _bootstrap.check(True, "未知形态抛 RenderError")

    # 布尔开关：text 结果不含 bool 的 "False" 字样
    _bootstrap.check("None" not in t.text, "未提供变量不会渲染成 None")


if __name__ == "__main__":
    main()
