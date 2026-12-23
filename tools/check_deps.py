#!/usr/bin/env python3
"""依赖门禁：扫全仓 import，只允许标准库 + 本包 promptpack.*。"""
import ast
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = set(getattr(sys, "stdlib_module_names", ()))
SKIP = {"__pycache__", ".git", ".venv", "node_modules"}
SKIP_REL = ("tools/", "tests/", "examples/")


def main() -> int:
    scanned = 0
    total = 0
    bad = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            if rel.startswith(SKIP_REL):
                continue
            scanned += 1
            tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    mods = [node.module.split(".")[0]]
                for m in mods:
                    total += 1
                    if m != "promptpack" and m not in ALLOWED:
                        bad.append((rel, m))
    if scanned == 0 or total == 0:
        print("依赖检查：扫到 %d 文件 / %d 条 import —— 检查器失效了" % (scanned, total))
        return 1
    if bad:
        print("依赖检查：发现 %d 处非标准库依赖" % len(bad))
        for rel, m in bad[:20]:
            print("  %s -> %s" % (rel, m))
        return 1
    print("依赖检查：%d 个模块只用标准库，通过" % scanned)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
