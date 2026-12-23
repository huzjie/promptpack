"""Registry：一个模板目录的「完整视角」。

职责边界（ADR-0001：registry 是 L3，只能依赖 contract + persistence）：
  - 加载目录 → 编译 → 校验（语法 / 引用 / 环）
  - 写对象存储（每份编译单元一个内容寻址对象）
  - 写 manifest + snapshot
  - 提供查询：list / get / graph / impact / verify

不做渲染（那是 L4 render 层的事）—— 这样「编译」与「渲染」可以分开测。
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from ..contract.errors import ValidationError
from ..contract.ids import canonical_digest
from ..persistence.manifest import (Manifest, build_manifest,
                                    diff_manifests, make_build_id)
from ..persistence.paths import Workspace
from ..persistence.store import ObjectStore
from .graph import ReferenceGraph
from .loader import discover, load_unit, load_units


class Registry:
    def __init__(self, root: str, workspace: Optional[Workspace] = None) -> None:
        self.root = os.path.abspath(root)
        # Workspace(root) 自己会在 root 下建 .promptpack/ —— 这里只传 root，
        # 别传 root/.promptpack（那会套出 .promptpack/.promptpack 两层，
        # 对象写到深层目录，old_unit() 找不到旧版本 → 漂移对比误报「新增」）。
        self.ws = workspace or Workspace(self.root)
        self.ws.ensure()
        self.store = ObjectStore(self.ws)
        self.manifest = Manifest(self.ws)
        self._units: Optional[List[Any]] = None

    # ---- 目录 ----
    def source_paths(self) -> List[str]:
        return discover(self.root)

    def load(self, refresh: bool = False) -> List[Any]:
        if self._units is None or refresh:
            self._units = load_units(self.root)
        return self._units

    # ---- 查询 ----
    def names(self) -> List[str]:
        return sorted(u.meta.name for u in self.load())

    def get(self, name: str, version: Optional[str] = None):
        """按名字取编译单元（同名的多个版本：不指定时取最高版本）。"""
        cands = [u for u in self.load() if u.meta.name == name]
        if not cands:
            raise KeyError("模板不存在：%r（可用：%s）"
                           % (name, ", ".join(self.names())))
        if version:
            for u in cands:
                if u.meta.version == version:
                    return u
            raise KeyError("模板 %s 没有版本 %s（有：%s）"
                           % (name, version,
                              ", ".join(sorted(u.meta.version for u in cands))))
        from ..contract.ids import parse_version
        return max(cands, key=lambda u: parse_version(u.meta.version))

    def versions(self, name: str) -> List[str]:
        from ..contract.ids import parse_version
        return sorted((u.meta.version for u in self.load()
                       if u.meta.name == name), key=parse_version)

    def graph(self) -> ReferenceGraph:
        return ReferenceGraph.from_units(self.load())

    def impact(self, name: str) -> List[str]:
        return sorted(self.graph().impact(name))

    # ---- 校验 ----
    def validate(self) -> List[str]:
        issues: List[str] = []
        try:
            units = self.load(refresh=True)
        except ValidationError as exc:
            return [str(exc)]
        except Exception as exc:        # noqa: BLE001 - 校验要收集所有问题
            return ["加载失败：%s" % exc]
        if not units:
            issues.append("目录 %s 下没有 .prompt.md 模板" % self.root)
        g = ReferenceGraph.from_units(units)
        issues.extend(g.validate())
        # 重名（同 name 同 version 已在 loader 里报；这里再防一次）
        seen: Dict[Tuple[str, str], int] = {}
        for u in units:
            k = (u.meta.name, u.meta.version)
            seen[k] = seen.get(k, 0) + 1
        for (n, v), c in seen.items():
            if c > 1:
                issues.append("模板 %s@%s 出现 %d 次" % (n, v, c))
        # version 之间：同 name 必须至少有一个非预发布版本
        return issues

    # ---- 写入 ----
    def store_units(self, units: List[Any] = None) -> Dict[str, str]:
        """把编译单元写进对象存储 → {name: digest}。"""
        if units is None:
            units = self.load()
        out: Dict[str, str] = {}
        for u in units:
            # 用编译单元自己的 digest 当对象 key —— manifest 里记的就是它，
            # 只有按它存，old_unit(digest) 才找得回来（漂移对比才不误报「新增」）。
            self.store.put_keyed(u.digest, u.to_dict())
            out[u.meta.name] = u.digest
        return out

    def build(self, policy: Any = None, save_snapshot: bool = True
              ) -> Dict[str, Any]:
        """编译 + 存 + 写 manifest（+ snapshot）。返回 manifest。"""
        units = self.load(refresh=True)
        issues = self.validate()
        if issues:
            raise ValidationError("模板校验失败：%s" % "; ".join(issues))
        self.store_units(units)
        manifest = build_manifest(units, policy=policy)
        # 与上次比较（optional）
        prev = self.manifest.load()
        delta = diff_manifests(prev, manifest) if prev else None
        manifest["delta"] = delta
        # 记下「上一个 build」：drift 的时候要拿它当基线
        # （不能拿刚写的 manifest —— 那就永远比出「没变」）
        if prev and prev.get("build_id") and prev.get("build_id") != manifest["build_id"]:
            manifest["prev_build_id"] = prev["build_id"]
        elif prev and prev.get("prev_build_id"):
            manifest["prev_build_id"] = prev["prev_build_id"]
        self.manifest.save(manifest)
        if save_snapshot:
            self.manifest.save_snapshot(manifest)
        return manifest

    def old_unit(self, digest: str) -> Optional[Dict[str, Any]]:
        """按 digest 从对象存储取旧编译单元（漂移分析用）。"""
        if not self.store.exists(digest):
            return None
        try:
            return self.store.get_json(digest)
        except Exception:               # noqa: BLE001
            return None

    def snapshot(self) -> Optional[Dict[str, Any]]:
        return self.manifest.load()

    def snapshots(self) -> List[Dict[str, Any]]:
        return self.manifest.snapshots()
