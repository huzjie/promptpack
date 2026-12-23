"""基线（baseline）：给每个模板存一份「期望渲染输出」，回归时比对。

比 snapshot 更细：snapshot 比的是「模板文件变没变」，baseline 比的是
「同样的变量值，渲染出来的文本变没变」。两个都要，因为：
  - 改模板没改输出（重构）→ snapshot 报变更，baseline 说没变 → 放心；
  - 改模板改了输出 → 两个都报 → 要人review。

baseline 文件：`.promptpack/baselines/<name>.json`
  {name, version, digest, values, text, tokens}
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

from ..persistence.paths import Workspace


class BaselineStore:
    def __init__(self, ws: Workspace) -> None:
        self.ws = ws
        self.dir = os.path.join(ws.meta_dir, "baselines")
        os.makedirs(self.dir, exist_ok=True)

    def _path(self, name: str) -> str:
        return os.path.join(self.dir, name + ".json")

    def save(self, name: str, record: Dict[str, Any]) -> None:
        path = self._path(name)
        tmp = "%s.tmp.%d" % (path, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, sort_keys=True, indent=2)
        os.replace(tmp, path)

    def load(self, name: str) -> Optional[Dict[str, Any]]:
        path = self._path(name)
        if not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def names(self) -> List[str]:
        if not os.path.isdir(self.dir):
            return []
        return sorted(f[:-5] for f in os.listdir(self.dir) if f.endswith(".json"))

    def compare(self, name: str, text: str, tokens: int) -> Dict[str, Any]:
        old = self.load(name)
        if old is None:
            return {"name": name, "status": "new", "changed": False,
                    "token_delta": 0, "old_tokens": 0, "new_tokens": tokens}
        changed = old.get("text") != text
        return {
            "name": name,
            "status": "changed" if changed else "same",
            "changed": changed,
            "token_delta": tokens - int(old.get("tokens", 0)),
            "old_tokens": int(old.get("tokens", 0)),
            "new_tokens": tokens,
            "version_before": old.get("version", ""),
        }
