"""工作区布局：所有落盘路径只在这里定义（一处改，处处跟着改）。

    <ws>/
      .promptpack/
        ledger.jsonl     哈希链账本（逐条 append）
        manifest.json    最后一份兼容清单（快照入口）
        snapshots/       每次 build 的 manifest 快照
        objects/         内容寻址对象（2 级分桶，避免一个目录放几万文件）
        cache/           渲染缓存
        counter.json     轻量计数器
"""

from __future__ import annotations

import hashlib
import os
from typing import List


class Workspace:
    def __init__(self, root: str) -> None:
        self.root = os.path.abspath(root)

    # ---- 目录 ----
    @property
    def meta_dir(self) -> str:
        return os.path.join(self.root, ".promptpack")

    @property
    def ledger_path(self) -> str:
        return os.path.join(self.meta_dir, "ledger.jsonl")

    @property
    def manifest_path(self) -> str:
        return os.path.join(self.meta_dir, "manifest.json")

    @property
    def snapshots_dir(self) -> str:
        return os.path.join(self.meta_dir, "snapshots")

    @property
    def objects_dir(self) -> str:
        return os.path.join(self.meta_dir, "objects")

    @property
    def cache_dir(self) -> str:
        return os.path.join(self.meta_dir, "cache")

    def ensure(self) -> None:
        for d in (self.meta_dir, self.snapshots_dir, self.objects_dir,
                  self.cache_dir):
            os.makedirs(d, exist_ok=True)

    # ---- 对象路径 ----
    def object_path(self, digest: str) -> str:
        """两级分桶：objects/<前2位>/<后2位>/<digest>.json"""
        d = os.path.join(self.objects_dir, digest[:2], digest[2:4])
        return os.path.join(d, digest + ".json")

    def snapshot_path(self, build_id: str) -> str:
        return os.path.join(self.snapshots_dir, build_id + ".json")

    # ---- 枚举 ----
    def object_digests(self) -> List[str]:
        out: List[str] = []
        if not os.path.isdir(self.objects_dir):
            return out
        for d1 in sorted(os.listdir(self.objects_dir)):
            p1 = os.path.join(self.objects_dir, d1)
            if not os.path.isdir(p1):
                continue
            for d2 in sorted(os.listdir(p1)):
                p2 = os.path.join(p1, d2)
                if not os.path.isdir(p2):
                    continue
                for fn in sorted(os.listdir(p2)):
                    if fn.endswith(".json"):
                        out.append(fn[:-5])
        return out

    def snapshot_ids(self) -> List[str]:
        if not os.path.isdir(self.snapshots_dir):
            return []
        return sorted(f[:-5] for f in os.listdir(self.snapshots_dir)
                      if f.endswith(".json"))


def sha_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ensure_workspace(root: str) -> Workspace:
    ws = Workspace(root)
    ws.ensure()
    return ws
