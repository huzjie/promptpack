"""22: 语料回归 —— 三份语料（守卫 / 变量 / 渲染）逐条回放，断言期望一致。"""
import json
import os

import _bootstrap
from promptpack.config.loader import default_preset
from promptpack.contract.errors import PromptPackError
from promptpack.guards.scanner import scan_text
from promptpack.registry.registry import Registry
from promptpack.render import renderer as rnd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    path = os.path.join(ROOT, "corpora", name)
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def main() -> None:
    reg = Registry(_bootstrap.PACK)
    pol = default_preset()

    # 守卫语料：expect DENY / ALLOW（ASk 属于「PII 默认不阻断」预期，见 G14）
    guard = _load("guard_corpus.jsonl")
    for row in guard:
        rep = scan_text(row["text"], pol)
        if row["expect"] == "ASK":
            # ASK 是「需要人工确认」的档位：默认策略下 PII 不阻断 → ALLOW 也算对
            _bootstrap.check(rep.verdict in ("ASK", "ALLOW"),
                             "守卫 %s 期望 ASK/ALLOW 实际 %s" % (row["id"], rep.verdict))
        else:
            _bootstrap.check(rep.verdict == row["expect"],
                             "守卫 %s 期望 %s 实际 %s" % (row["id"], row["expect"], rep.verdict))

    # 变量语料：expect ok / error（含「模板不存在」这种 error 情形）
    vars_ = _load("vars_corpus.jsonl")
    ok_n = err_n = 0
    for row in vars_:
        try:
            unit = reg.get(row["template"])
        except KeyError:
            got = "error"
            err_n += 1
        else:
            try:
                rnd.render(unit, row["values"], fmt="text", loader=reg.get)
                got = "ok"
                ok_n += 1
            except PromptPackError:
                got = "error"
                err_n += 1
        _bootstrap.check(got == row["expect"],
                         "变量 %s 期望 %s 实际 %s" % (row["id"], row["expect"], got))

    # 渲染语料：must_contain 全部出现
    render = _load("render_corpus.jsonl")
    for row in render:
        unit = reg.get(row["template"])
        rp = rnd.render(unit, row["values"], fmt=row.get("fmt", "text"),
                        loader=reg.get)
        for needle in row["must_contain"]:
            _bootstrap.check(needle in rp.text,
                             "渲染 %s 缺 %r" % (row["id"], needle))

    print("  语料回放：守卫 %d / 变量 %d（ok %d, error %d）/ 渲染 %d"
          % (len(guard), len(vars_), ok_n, err_n, len(render)))


if __name__ == "__main__":
    main()
