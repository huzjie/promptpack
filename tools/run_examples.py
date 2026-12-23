#!/usr/bin/env python3
"""逐个跑 examples/*.py（编号开头），统计通过数。

⚠️ examples/ 里不能放常驻服务脚本（起 HTTP server 不退出）——
agent.py 逐个跑 examples 会 300s 超时判 FAIL。常驻示例要写成
`xx_selftest.py`：起服务 → 断言 → 退出。
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    ex = os.path.join(ROOT, "examples")
    if not os.path.isdir(ex):
        print("run_examples：examples 目录不存在")
        return 1
    files = sorted(f for f in os.listdir(ex) if f[:2].isdigit() and f.endswith(".py"))
    if not files:
        print("run_examples：没有编号示例")
        return 1
    failed = []
    t0 = time.time()
    for fn in files:
        p = subprocess.run([sys.executable, os.path.join(ex, fn)], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=300)
        if p.returncode != 0:
            failed.append(fn)
            print("FAIL %s" % fn)
            tail = (p.stdout or "")[-300:] + (p.stderr or "")[-500:]
            print("   " + tail.replace("\n", "\n   ")[:600])
    dur = time.time() - t0
    print("run_examples：%d/%d 通过（%.1fs）" % (len(files) - len(failed), len(files), dur))
    if failed:
        print("失败：" + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
