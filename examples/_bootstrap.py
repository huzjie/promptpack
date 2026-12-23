"""示例公共垫片：让 `python examples/xx.py` 能从仓库根 import promptpack。

另外提供：
  - `check(cond, msg)`：断言 + 打印 ok 行（示例失败就抛 AssertionError）；
  - `fresh_workspace(name)`：在系统临时目录开一个干净工作区（不污染仓库）；
  - `fresh_pack(name)`：把仓库的 pack 拷一份到临时目录（改它不影响原 pack）。
"""
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ok:", msg)


def fresh_workspace(name):
    base = os.path.join(tempfile.gettempdir(), "promptpack-examples")
    os.makedirs(base, exist_ok=True)
    d = os.path.join(base, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    return d


def fresh_pack(name):
    d = os.path.join(fresh_workspace(name), "pack")
    shutil.copytree(os.path.join(ROOT, "pack"), d)
    return d


PACK = os.path.join(ROOT, "pack")
