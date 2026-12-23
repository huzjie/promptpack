#!/usr/bin/env python3
"""预设门禁：每份 configs/*.json 能加载 + 校验通过 + 彼此有区分度。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from promptpack.config.loader import load_all  # noqa: E402


def main() -> int:
    rows = load_all()
    if not rows:
        print("预设检查：configs/ 下没有预设")
        return 1
    errors = []
    budgets = set()
    formats = set()
    for r in rows:
        if not r["ok"]:
            errors.append((r["name"], r["issues"]))
        else:
            budgets.add(r["policy"].budget_tokens)
            formats.add(r["policy"].default_format)
    if errors:
        print("预设检查：%d 份预设不合法" % len(errors))
        for name, issues in errors:
            print("  %s: %s" % (name, issues))
        return 1
    if len(budgets) < min(3, len(rows)):
        print("预设检查：预算取值太单一（%d 种）" % len(budgets))
        return 1
    if len(formats) < 2:
        print("预设检查：渲染形态太单一（%d 种）" % len(formats))
        return 1
    print("预设检查：%d 份预设全部合法且有区分度（%d 种预算 / %d 种形态）"
          % (len(rows), len(budgets), len(formats)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
