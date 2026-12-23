"""包清单（manifest）：一次 build 的产物索引 + 跨 build 差分。

    manifest = {
      "build_id": "...", "created": "...", "count": N,
      "entries": [ {name, version, digest, tokens, vars, refs, sections} ... ]
    }

build_id 是内容寻址：由「entries 排序后的 (name, digest) 列表」算出 ——
相同输入 → 相同 build_id（幂等构建），改任何一个模板 → 换 build_id。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from ..contract.ids import canonical_digest
from .paths import Workspace


def make_build_id(entries: List[Dict[str, Any]]) -> str:
    parts = sorted([str(e.get("name", "")), str(e.get("digest", ""))]
                   for e in entries)
    return canonical_digest(parts)[:16]


class Manifest:
    def __init__(self, ws: Workspace) -> None:
        self.ws = ws
        self.path = ws.manifest_path

    def load(self) -> Optional[Dict[str, Any]]:
        if not os.path.isfile(self.path):
            return None
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def save(self, manifest: Dict[str, Any]) -> None:
        payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True,
                             indent=2).encode("utf-8")
        tmp = "%s.tmp.%d" % (self.path, os.getpid())
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(tmp, "wb") as f:
            f.write(payload)
        os.replace(tmp, self.path)

    def save_snapshot(self, manifest: Dict[str, Any]) -> str:
        build_id = manifest.get("build_id", "unknown")
        path = self.ws.snapshot_path(build_id)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True,
                             indent=2).encode("utf-8")
        with open(path, "wb") as f:
            f.write(payload)
        return path

    def load_snapshot(self, build_id: str) -> Optional[Dict[str, Any]]:
        path = self.ws.snapshot_path(build_id)
        if not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def snapshots(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for bid in self.ws.snapshot_ids():
            m = self.load_snapshot(bid)
            if m:
                out.append({"build_id": bid, "created": m.get("created", ""),
                            "count": m.get("count", 0)})
        return out


def build_manifest(units: List[Any], policy: Any = None) -> Dict[str, Any]:
    """从 CompiledUnit 列表构造 manifest。"""
    entries: List[Dict[str, Any]] = []
    for u in units:
        entries.append({
            "name": u.meta.name, "version": u.meta.version,
            "digest": u.digest, "tokens": u.tokens, "chars": u.chars,
            "vars": [v.name for v in u.vars],
            "refs": list(u.referenced), "format": u.format,
            "tags": list(u.meta.tags),
        })
    entries.sort(key=lambda e: (e["name"], e["version"]))
    return {
        "schema": "promptpack/manifest/v1",
        "build_id": make_build_id(entries),
        "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(entries),
        "entries": entries,
        "policy": policy.to_dict() if policy is not None else None,
    }


def diff_manifests(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    """比较两份 manifest → added / removed / changed / unchanged 列表。"""
    def index(m: Dict[str, Any]) -> Dict[str, str]:
        return {e["name"]: e["digest"] for e in (m.get("entries") or [])}

    a, b = index(old), index(new)
    added = sorted(set(b) - set(a))
    removed = sorted(set(a) - set(b))
    changed = sorted(k for k in (set(a) & set(b)) if a[k] != b[k])
    unchanged = sorted(k for k in (set(a) & set(b)) if a[k] == b[k])
    return {"added": added, "removed": removed, "changed": changed,
            "unchanged": unchanged,
            "is_same": not (added or removed or changed)}
