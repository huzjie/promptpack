"""门禁脚本公共垫片：让 `python tools/xx.py` 能从仓库根 import promptpack。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
