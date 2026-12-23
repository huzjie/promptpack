#!/usr/bin/env python3
"""部署前健康检查：项目结构 / 关键文件 / 可导入 / 版本 / 规模齐全。"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

CHECKS = []


def _add(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


@_add("pyproject.toml 存在且可解析")
def _c1():
    p = os.path.join(ROOT, "pyproject.toml")
    if not os.path.isfile(p):
        return False, "不存在"
    txt = open(p, encoding="utf-8").read()
    return ("[project]" in txt and "promptpack" in txt), "ok"


@_add("包可导入且版本号存在")
def _c2():
    import promptpack
    v = getattr(promptpack, "__version__", "")
    return isinstance(v, str) and bool(v), v or "空"


@_add("configs 下预设 >= 8 份")
def _c3():
    d = os.path.join(ROOT, "configs")
    n = len([x for x in os.listdir(d) if x.endswith(".json")]) if os.path.isdir(d) else 0
    return n >= 8, "%d 份" % n


@_add("pack 下模板 >= 6 个")
def _c4():
    d = os.path.join(ROOT, "pack")
    n = len([x for x in os.listdir(d) if x.endswith(".prompt.md")]) if os.path.isdir(d) else 0
    return n >= 6, "%d 个" % n


@_add("examples 目录 >= 20 个示例")
def _c5():
    d = os.path.join(ROOT, "examples")
    n = len([x for x in os.listdir(d) if x[:2].isdigit() and x.endswith(".py")]) if os.path.isdir(d) else 0
    return n >= 20, "%d 个" % n


@_add("docs/adr 含 >= 10 篇 ADR")
def _c6():
    d = os.path.join(ROOT, "docs", "adr")
    n = len([x for x in os.listdir(d) if x.endswith(".md")]) if os.path.isdir(d) else 0
    return n >= 10, "%d 篇" % n


@_add("deploy 五套部署配置齐全")
def _c7():
    d = os.path.join(ROOT, "deploy")
    need = ("docker", "k8s", "helm", "systemd", "nginx")
    miss = [x for x in need if not os.path.isdir(os.path.join(d, x))]
    return not miss, "缺 %s" % ", ".join(miss) if miss else "齐全"


@_add("schemas 含 >= 3 个 schema")
def _c8():
    d = os.path.join(ROOT, "schemas")
    n = len([x for x in os.listdir(d) if x.endswith(".json")]) if os.path.isdir(d) else 0
    return n >= 3, "%d 个" % n


@_add("corpora 语料 >= 30 条")
def _c9():
    d = os.path.join(ROOT, "corpora")
    n = 0
    if os.path.isdir(d):
        for f in os.listdir(d):
            if f.endswith(".jsonl"):
                for line in open(os.path.join(d, f), encoding="utf-8"):
                    if line.strip():
                        n += 1
    return n >= 30, "%d 条" % n


@_add("README 存在且含安装说明")
def _c10():
    p = os.path.join(ROOT, "README.md")
    if not os.path.isfile(p):
        return False, "不存在"
    txt = open(p, encoding="utf-8").read()
    return ("pip install" in txt or "python -m promptpack" in txt), "ok"


@_add("README 含仓库主题徽章/标题")
def _c11():
    p = os.path.join(ROOT, "README.md")
    if not os.path.isfile(p):
        return False, "不存在"
    txt = open(p, encoding="utf-8").read()
    return txt.startswith("# promptpack"), "ok"


@_add("LICENSE 存在")
def _c12():
    return os.path.isfile(os.path.join(ROOT, "LICENSE")), "ok"


@_add("工程约束：contract 层不 import 其他层")
def _c13():
    import ast
    d = os.path.join(ROOT, "promptpack", "contract")
    for fn in os.listdir(d):
        if not fn.endswith(".py"):
            continue
        tree = ast.parse(open(os.path.join(d, fn), encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level >= 2:
                return False, "%s 有跨层相对 import" % fn
    return True, "ok"


def main() -> int:
    ok = 0
    for name, fn in CHECKS:
        try:
            passed, detail = fn()
        except Exception as exc:        # noqa: BLE001
            passed, detail = False, "异常：%s" % exc
        print("%s %-34s %s" % ("PASS" if passed else "FAIL", name, detail))
        ok += 1 if passed else 0
    print("healthcheck：%d/%d 通过" % (ok, len(CHECKS)))
    return 0 if ok == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
