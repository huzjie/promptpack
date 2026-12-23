"""渲染缓存：key = H(模板名|版本|digest|values 的 canonical 形式|fmt|strict)。

三条规则（ADR-0016）：
  1. **key 必须是内容寻址**：同一模板改了一个字，digest 变 → key 变 → 不命中；
  2. **写到盘上**（工作区 cache/），跨进程可复用；
  3. **过期按 ttl**：`ts + ttl < now` → 不命中（不是删了才不命中）。

缓存不是「性能优化」——它是**可复现性**的一部分：同样的输入在 ttl 内
必须给出同样的输出（含 tokens）。所以缓存存的是完整 RenderedPrompt。
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional

from ..contract.ids import canonical_digest
from ..persistence.paths import Workspace


def cache_key(unit: Any, values: Dict[str, Any], fmt: str, strict: bool) -> str:
    """缓存键：与「会被渲染出来的内容」强相关的东西全部参与。"""
    val_parts = []
    for k in sorted(values or {}):
        val_parts.append([k, json.dumps(values[k], ensure_ascii=False,
                                        sort_keys=True, default=str)])
    parts = [
        ["name", unit.meta.name], ["version", unit.meta.version],
        ["digest", unit.digest], ["fmt", fmt],
        ["strict", str(bool(strict))], ["values", val_parts],
    ]
    return canonical_digest(parts)[:32]


class RenderCache:
    def __init__(self, ws: Workspace, ttl: int = 1800,
                 max_bytes: int = 512 * 1024) -> None:
        self.ws = ws
        self.dir = ws.cache_dir
        self.ttl = ttl
        self.max_bytes = max_bytes
        os.makedirs(self.dir, exist_ok=True)

    def _path(self, key: str) -> str:
        return os.path.join(self.dir, key + ".json")

    def get(self, key: str, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        path = self._path(key)
        if not os.path.isfile(path):
            return None
        try:
            with open(path, encoding="utf-8") as f:
                obj = json.load(f)
        except (OSError, ValueError):
            return None
        ts = float(obj.get("ts", 0))
        now = time.time() if now is None else now
        if ts + self.ttl < now:
            return None
        return obj.get("payload")

    def put(self, key: str, payload: Dict[str, Any],
            now: Optional[float] = None) -> None:
        obj = {"ts": time.time() if now is None else now, "payload": payload}
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        if len(data) > self.max_bytes:
            return              # 超上限不缓存（缓存不该比结果还大）
        path = self._path(key)
        tmp = "%s.tmp.%d" % (path, os.getpid())
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)

    def clear(self) -> int:
        n = 0
        if os.path.isdir(self.dir):
            for fn in os.listdir(self.dir):
                if fn.endswith(".json"):
                    try:
                        os.remove(os.path.join(self.dir, fn))
                        n += 1
                    except OSError:
                        pass
        return n

    def stats(self) -> Dict[str, Any]:
        if not os.path.isdir(self.dir):
            return {"files": 0, "bytes": 0}
        files = [f for f in os.listdir(self.dir) if f.endswith(".json")]
        total = sum(os.path.getsize(os.path.join(self.dir, f)) for f in files)
        return {"files": len(files), "bytes": total}
