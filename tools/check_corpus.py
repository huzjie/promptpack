#!/usr/bin/env python3
"""语料门禁：corpora/*.jsonl 里的每一条期望值都必须与实测一致。

三类语料：
  guard_corpus.jsonl    → 守卫 verdict 期望
  vars_corpus.jsonl     → 渲染成功/失败期望（ok / error）
  render_corpus.jsonl   → 渲染文本必须包含的片段（must_contain）

经验（来自 memlane）：**给规则引擎写语料，而不是给正则写单测**——
单测句子照着正则编，正则多窄测试就多窄。语料写「真实会遇到的句子」，
才抓得到语义 bug。
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from promptpack.guards.scanner import scan_text  # noqa: E402
from promptpack.registry.registry import Registry  # noqa: E402
from promptpack.render.renderer import render  # noqa: E402


def _load(fn):
    path = os.path.join(ROOT, "corpora", fn)
    rows = []
    if not os.path.isfile(path):
        return rows
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def check_guard():
    rows = _load("guard_corpus.jsonl")
    bad = 0
    for r in rows:
        got = scan_text(r["text"]).verdict
        if got != r["expect"]:
            print("  [guard] %s 期望 %s 实际 %s —— %s" % (r["id"], r["expect"], got, r.get("note", "")))
            bad += 1
    return len(rows), bad


def check_vars():
    rows = _load("vars_corpus.jsonl")
    reg = Registry(os.path.join(ROOT, "pack"))
    reg.load(refresh=True)
    bad = 0
    for r in rows:
        try:
            unit = reg.get(r["template"])
        except KeyError:
            got = "ok" if False else "error"
        else:
            try:
                render(unit, r.get("values") or {}, loader=reg.get)
                got = "ok"
            except Exception:           # noqa: BLE001
                got = "error"
        if got != r["expect"]:
            print("  [vars] %s %s 期望 %s 实际 %s —— %s"
                  % (r["id"], r["template"], r["expect"], got, r.get("note", "")))
            bad += 1
    return len(rows), bad


def check_render():
    rows = _load("render_corpus.jsonl")
    reg = Registry(os.path.join(ROOT, "pack"))
    reg.load(refresh=True)
    bad = 0
    for r in rows:
        try:
            unit = reg.get(r["template"])
            rp = render(unit, r.get("values") or {}, fmt=r.get("fmt", "text"),
                        loader=reg.get)
        except Exception as exc:       # noqa: BLE001
            print("  [render] %s 渲染失败：%s" % (r["id"], exc))
            bad += 1
            continue
        for needle in r.get("must_contain") or []:
            if needle not in rp.text:
                print("  [render] %s 缺少片段 %r" % (r["id"], needle))
                bad += 1
    return len(rows), bad


def main() -> int:
    total = 0
    bad = 0
    for fn, label in ((check_guard, "守卫"), (check_vars, "变量"), (check_render, "渲染")):
        n, b = fn()
        total += n
        bad += b
        print("  %s语料：%d 条，失败 %d" % (label, n, b))
    if total == 0:
        print("语料检查：0 条语料 —— 检查器失效了")
        return 1
    if bad:
        print("语料检查：%d/%d 条失败" % (bad, total))
        return 1
    print("语料检查：%d 条全部通过" % total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
