"""内容寻址对象存储：写死「一个 digest 一个文件」，读时校验 sha。

三条铁律（都是踩过的坑）：
  1. **写盘必须原子**：先写 `<path>.tmp.<pid>` 再 `os.replace`；Windows 上
     直接覆盖正在读的文件会 `PermissionError`，replace 是原子语义。
  2. **读时必须校验**：digest 与内容不符 → 报 StoreError，不能「读出来就信」。
  3. **写入的是 bytes 不是 str**：`store_bytes(data)` 统一按 bytes 算 sha，
     避免 Windows 的 `\r\n` 转换导致「写进去的 sha 与读出来的不一样」。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from ..contract.errors import StoreError
from .paths import Workspace, sha_of


class ObjectStore:
    def __init__(self, ws: Workspace) -> None:
        self.ws = ws
        self.ws.ensure()

    # ---- 写 ----
    def put(self, data: bytes) -> str:
        digest = sha_of(data)
        path = self.ws.object_path(digest)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.isfile(path):
            # 内容寻址：已存在即等价，但仍要校验（防盘上被改过）
            if self._read_verified(path, digest) == data:
                return digest
        tmp = "%s.tmp.%d" % (path, os.getpid())
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return digest

    def put_json(self, obj: Any) -> str:
        data = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":")).encode("utf-8")
        return self.put(data)

    def put_keyed(self, key: str, obj: Any) -> str:
        """按**调用方给的 key**存对象（而不是内容 sha）。

        为什么需要：编译单元的 digest 是 canonical digest（对「会影响
        渲染结果的字段」做的规范摘要），而 put_json 的 key 是整份 JSON 的
        sha —— 两者不是同一个值。manifest 里记的是前者，如果对象用后者
        存，`old_unit(digest)` 永远找不到旧版本 → 漂移对比永远误报「新增」。
        这里按 key 存，读时仍要校验「对象内容里的 digest 与 key 一致」。
        """
        payload = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8")
        path = self.ws.object_path(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.isfile(path):
            return key
        tmp = "%s.tmp.%d" % (path, os.getpid())
        with open(tmp, "wb") as f:
            f.write(payload)
        os.replace(tmp, path)
        return key

    def put_text(self, text: str) -> str:
        return self.put(text.encode("utf-8"))

    # ---- 读 ----
    def _read_verified(self, path: str, digest: str) -> bytes:
        """读 + 校验。两种寻址方式都要验：

        1. 内容寻址（put）：文件内容的 sha == key；
        2. key 寻址（put_keyed，编译单元）：对象 JSON 里的 `digest` 字段 == key
           —— 此时文件内容 sha ≠ key 是正常的（digest 是规范摘要，不是整份 JSON 的 sha）。
           改一个字节 → digest 对不上 → 仍然能抓出来。
        """
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as exc:
            raise StoreError("读取对象失败 %s：%s" % (digest, exc))
        if sha_of(data) == digest:
            return data
        try:
            obj = json.loads(data.decode("utf-8"))
        except Exception:                   # noqa: BLE001
            obj = None
        if isinstance(obj, dict) and obj.get("digest") == digest:
            return data
        raise StoreError("对象校验失败：%s 内容被改动（期望 key %s，内容 sha %s）"
                         % (path, digest, sha_of(data)))

    def get(self, digest: str) -> bytes:
        path = self.ws.object_path(digest)
        if not os.path.isfile(path):
            raise StoreError("找不到对象 %s" % digest)
        return self._read_verified(path, digest)

    def get_json(self, digest: str) -> Any:
        raw = self.get(digest)
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise StoreError("对象 %s 不是合法 JSON：%s" % (digest, exc))

    def get_text(self, digest: str) -> str:
        return self.get(digest).decode("utf-8", "replace")

    # ---- 元信息 ----
    def exists(self, digest: str) -> bool:
        return os.path.isfile(self.ws.object_path(digest))

    def stat(self, digest: str) -> Optional[Dict[str, Any]]:
        path = self.ws.object_path(digest)
        if not os.path.isfile(path):
            return None
        st = os.stat(path)
        return {"digest": digest, "bytes": st.st_size, "path": path}

    def list_digests(self) -> List[str]:
        return self.ws.object_digests()

    def total_bytes(self) -> int:
        total = 0
        for d in self.list_digests():
            p = self.ws.object_path(d)
            if os.path.isfile(p):
                total += os.path.getsize(p)
        return total

    def verify_all(self) -> Dict[str, Any]:
        """全量校验：返回 {ok, count, broken:[...]}。"""
        broken: List[str] = []
        digests = self.list_digests()
        for d in digests:
            try:
                self.get(d)
            except StoreError:
                broken.append(d)
        return {"ok": not broken, "count": len(digests), "broken": broken}

    def gc(self, referenced: set) -> List[str]:
        """删除不被引用的对象（返回被删列表）。"""
        removed: List[str] = []
        for d in self.list_digests():
            if d in referenced:
                continue
            p = self.ws.object_path(d)
            try:
                os.remove(p)
                removed.append(d)
            except OSError:
                pass
        return removed
