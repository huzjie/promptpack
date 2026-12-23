#!/usr/bin/env python3
"""文档口径门禁：README / project.json 里的数字必须与实测一致。

经验（12-13 todocode、12-15 policygate）：**规模数字必须在全部测试/示例
补完之后重新统计再定稿**，别沿用中途快照 —— 写 README 的时候测试数还是
152，后来加了 13 条就变成 165 了。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _count_tests():
    n = 0
    tests = os.path.join(ROOT, "tests")
    if not os.path.isdir(tests):
        return 0
    for f in os.listdir(tests):
        if f.startswith("test_") and f.endswith(".py"):
            with open(os.path.join(tests, f), encoding="utf-8") as fh:
                n += len(re.findall(r"^\s+def test_", fh.read(), re.M))
    return n


def _count_configs():
    d = os.path.join(ROOT, "configs")
    return len([x for x in os.listdir(d) if x.endswith(".json")]) if os.path.isdir(d) else 0


def _count_examples():
    d = os.path.join(ROOT, "examples")
    return len([x for x in os.listdir(d)
                if x[:2].isdigit() and x.endswith(".py")]) if os.path.isdir(d) else 0


def _count_doctor():
    from promptpack.evals.doctor import CHECKS
    return len(CHECKS)


def _count_templates():
    d = os.path.join(ROOT, "pack")
    return len([x for x in os.listdir(d)
                if x.endswith(".prompt.md")]) if os.path.isdir(d) else 0


def _count_corpus():
    d = os.path.join(ROOT, "corpora")
    n = 0
    if os.path.isdir(d):
        for f in os.listdir(d):
            if f.endswith(".jsonl"):
                for line in open(os.path.join(d, f), encoding="utf-8"):
                    if line.strip():
                        n += 1
    return n


def _count_adr():
    d = os.path.join(ROOT, "docs", "adr")
    return len([x for x in os.listdir(d) if x.endswith(".md")]) if os.path.isdir(d) else 0


def _count_py():
    n = 0
    for _d, _s, files in os.walk(os.path.join(ROOT, "promptpack")):
        if "__pycache__" in _d:
            continue
        n += len([x for x in files if x.endswith(".py")])
    return n


def main() -> int:
    actual = {
        "tests": _count_tests(),
        "configs": _count_configs(),
        "examples": _count_examples(),
        "doctor": _count_doctor(),
        "templates": _count_templates(),
        "corpus": _count_corpus(),
        "adr": _count_adr(),
        "py": _count_py(),
    }
    print("实测: %s" % json.dumps(actual, ensure_ascii=False))

    bad = 0
    pj = os.path.join(ROOT, "project.json")
    if os.path.isfile(pj):
        with open(pj, encoding="utf-8") as f:
            data = json.load(f)
        summary = data.get("summary", "")
        for rx, key, label in [
            (r"(\d+)\s*条单测", "tests", "条单测"),
            (r"(\d+)\s*份.*?预设", "configs", "份预设"),
            (r"(\d+)\s*个.*?示例", "examples", "个示例"),
            (r"(\d+)\s*项\s*doctor", "doctor", "项 doctor"),
            (r"(\d+)\s*个模板", "templates", "个模板"),
        ]:
            m = re.search(rx, summary)
            if m and int(m.group(1)) != actual[key]:
                print("  project.json 说 %s %s，实测 %d" % (m.group(1), label, actual[key]))
                bad += 1

    readme = os.path.join(ROOT, "README.md")
    if os.path.isfile(readme):
        txt = open(readme, encoding="utf-8").read()
        for rx, key, label in [
            (r"(\d+)\s*条单测", "tests", "条单测"),
            (r"(\d+)\s*份预设", "configs", "份预设"),
            (r"(\d+)\s*个可跑示例", "examples", "个可跑示例"),
            (r"(\d+)\s*项\s*doctor", "doctor", "项 doctor"),
            (r"(\d+)\s*条语料", "corpus", "条语料"),
            (r"(\d+)\s*篇\s*ADR", "adr", "篇 ADR"),
        ]:
            m = re.search(rx, txt)
            if m and int(m.group(1)) != actual[key]:
                print("  README 说 %s %s，实测 %d" % (m.group(1), label, actual[key]))
                bad += 1

    if bad:
        print("口径检查：%d 处不一致" % bad)
        return 1
    print("口径检查：通过（数字与实测一致）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
