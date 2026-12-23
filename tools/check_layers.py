#!/usr/bin/env python3
"""分层门禁：包内跨层 import 只能「向上」；evals 是旁路层，只有 cli 能 import。"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "promptpack")

LAYERS = {
    "contract": 0,
    "guards": 1,
    "config": 1,
    "persistence": 2,
    "registry": 3,
    "render": 4,
    "runtime": 5,
    "report": 6,
    "web": 7,
    "cli": 8,
}
BYPASS = "evals"


def rel_target(rel: str, level: int, module: str) -> str:
    base = rel.split("/")
    # level=1 → 当前目录；level=2 → 上一层；…
    keep = base[:-level] if level > 1 else base[:-1]
    parts = [p for p in keep if p]
    if not parts:
        return module.split(".")[0]
    top = parts[0]
    if top in ("__init__.py", "__main__.py"):
        return module.split(".")[0]
    return top


def imports_of(path: str, rel: str):
    tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.startswith("promptpack."):
                    out.append((a.name.split(".")[1], a.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.module:
                out.append((rel_target(rel, node.level, node.module),
                            "." * node.level + node.module))
            elif node.level == 0 and node.module and node.module.startswith("promptpack."):
                out.append((node.module.split(".")[1], node.module))
    return out


def main() -> int:
    checked = 0
    seen = set()
    issues = []
    for dirpath, dirnames, filenames in os.walk(PKG):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, PKG).replace("\\", "/")
            top = rel.split("/")[0]
            if top == BYPASS or top in ("__init__.py", "__main__.py"):
                # evals 旁路 / 顶层引导文件：不参与「层」判定
                continue
            seen.add(top)
            src = LAYERS.get(top, 0)
            for dst, raw in imports_of(path, rel):
                checked += 1
                if dst == BYPASS:
                    if top != "cli":
                        issues.append("%s: 非 cli 层(%s)禁止 import evals" % (rel, top))
                    continue
                if dst not in LAYERS:
                    issues.append("%s: 未知包内模块 %s（%s）" % (rel, dst, raw))
                    continue
                if LAYERS[dst] > src:
                    issues.append("%s: 反向依赖 %s(%d) -> %s(%d)"
                                  % (rel, top, src, dst, LAYERS[dst]))
    if checked == 0:
        print("分层检查：扫到 0 条 import —— 检查器失效了")
        return 1
    if issues:
        print("分层检查：发现 %d 处违规" % len(issues))
        for x in issues[:30]:
            print("  - " + x)
        return 1
    print("分层检查：%d 条 import 全部合规（%d 个层被扫到）" % (checked, len(seen)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
