#!/usr/bin/env python3
"""一键全量验证：单测 / doctor / lint / 依赖 / 分层 / 预设 / schema / 语料 /
口径 / healthcheck（+ 示例）。

    python scripts/verify_all.py            # 全量
    python scripts/verify_all.py --fast     # 跳过示例（示例由 agent 单独跑）
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STEPS = [
    ("单元测试", ["-m", "unittest", "discover", "-s", "tests", "-q"]),
    ("doctor 自检", ["-m", "promptpack", "doctor", "--pack", "pack"]),
    ("模板 lint", ["-m", "promptpack", "lint", "--pack", "pack", "--strict"]),
    ("依赖检查", ["tools/check_deps.py"]),
    ("分层检查", ["tools/check_layers.py"]),
    ("预设检查", ["tools/check_presets.py"]),
    ("schema 检查", ["tools/check_schema.py"]),
    ("语料检查", ["tools/check_corpus.py"]),
    ("口径检查", ["tools/check_claims.py"]),
    ("健康检查", ["tools/healthcheck.py"]),
]


def _run(args):
    p = subprocess.run([sys.executable] + args, cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=900)
    lines = [ln for ln in (p.stdout or "").strip().splitlines() if ln.strip()]
    tail = lines[-1][:150] if lines else ""
    return p.returncode, tail, (p.stdout or "") + (p.stderr or "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true")
    args = ap.parse_args()

    steps = list(STEPS)
    if not args.fast:
        steps.append(("示例", ["tools/run_examples.py"]))

    passed = 0
    t0 = time.time()
    for i, (label, cmd) in enumerate(steps, 1):
        code, tail, full = _run(cmd)
        ok = code == 0
        print("%2d. %-12s %-4s  %s" % (i, label, "PASS" if ok else "FAIL", tail))
        if not ok:
            print("   --- 输出尾部 ---")
            print("   " + full[-1200:].replace("\n", "\n   "))
        passed += 1 if ok else 0

    dur = time.time() - t0
    if passed == len(steps):
        print("verify_all：%d/%d 步骤全部通过（%.1fs）" % (passed, len(steps), dur))
        return 0
    print("verify_all：%d/%d 通过，有失败（%.1fs）" % (passed, len(steps), dur))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
