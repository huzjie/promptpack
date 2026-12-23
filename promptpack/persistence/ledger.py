"""哈希链账本：每次 build / render / guard / cache 都追加一条，链不可改。

    entry_hash = H(seq | ts | kind | name | digest | tokens | verdict | prev_hash)

`verify()` 的检查（ADR-0007）：
  - seq 必须从 0 连续（删一条会断）；
  - prev_hash 必须等于上一条的 entry_hash（改一条会断）；
  - entry_hash 必须等于字段重算值（改字段会断）。

三条只要有一条过不去就 LedgerError，并指出第几行。
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, List, Optional

from ..contract.errors import LedgerError
from .paths import Workspace

_GENESIS = "0" * 64


def _canon(payload: Dict[str, Any]) -> str:
    """键排序 + 紧凑分隔：跨平台/跨版本 hash 一致。"""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def entry_hash(entry: Dict[str, Any]) -> str:
    body = {k: entry.get(k) for k in (
        "seq", "ts", "kind", "name", "digest", "tokens", "verdict", "prev_hash")}
    return hashlib.sha256(_canon(body).encode("utf-8")).hexdigest()


class Ledger:
    def __init__(self, ws: Workspace) -> None:
        self.ws = ws
        self.path = ws.ledger_path
        self.ws.ensure()

    # ---- 读 ----
    def entries(self) -> List[Dict[str, Any]]:
        if not os.path.isfile(self.path):
            return []
        out: List[Dict[str, Any]] = []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError as exc:
                    raise LedgerError("账本第 %d 行不是合法 JSON：%s"
                                      % (len(out) + 1, exc))
        return out

    def tail(self) -> Optional[Dict[str, Any]]:
        rows = self.entries()
        return rows[-1] if rows else None

    def head_hash(self) -> str:
        t = self.tail()
        return t["entry_hash"] if t else _GENESIS

    def next_seq(self) -> int:
        t = self.tail()
        return (t["seq"] + 1) if t else 0

    # ---- 写 ----
    def append(self, kind: str, name: str = "", digest: str = "",
               tokens: int = 0, verdict: str = "", ts: Optional[str] = None,
               extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        from datetime import datetime, timezone
        seq = self.next_seq()
        entry: Dict[str, Any] = {
            "seq": seq,
            "ts": ts or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "kind": kind, "name": name, "digest": digest,
            "tokens": int(tokens), "verdict": verdict,
            "prev_hash": self.head_hash() if seq else _GENESIS,
        }
        if extra:
            entry["extra"] = extra
        entry["entry_hash"] = entry_hash(entry)
        line = json.dumps(entry, ensure_ascii=False, sort_keys=True)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
        return entry

    # ---- 校验 ----
    def verify(self) -> Dict[str, Any]:
        rows = self.entries()
        prev = _GENESIS
        for i, e in enumerate(rows):
            if e.get("seq") != i:
                raise LedgerError("账本第 %d 条 seq 不连续（期望 %d，实际 %s）"
                                  % (i + 1, i, e.get("seq")))
            if e.get("prev_hash") != prev:
                raise LedgerError("账本第 %d 条 prev_hash 与上一条不衔接" % (i + 1))
            expect = entry_hash(e)
            if e.get("entry_hash") != expect:
                raise LedgerError("账本第 %d 条 entry_hash 不符（疑似被改动）" % (i + 1))
            prev = e["entry_hash"]
        return {"ok": True, "count": len(rows), "head": prev}

    def count(self, kind: Optional[str] = None) -> int:
        rows = self.entries()
        if kind is None:
            return len(rows)
        return sum(1 for r in rows if r.get("kind") == kind)

    def summarize(self) -> Dict[str, Any]:
        rows = self.entries()
        by_kind: Dict[str, int] = {}
        verdicts: Dict[str, int] = {}
        tokens = 0
        for r in rows:
            by_kind[r.get("kind", "?")] = by_kind.get(r.get("kind", "?"), 0) + 1
            v = r.get("verdict") or "-"
            verdicts[v] = verdicts.get(v, 0) + 1
            tokens += int(r.get("tokens", 0))
        return {"entries": len(rows), "by_kind": by_kind,
                "verdicts": verdicts, "tokens": tokens,
                "head": rows[-1]["entry_hash"] if rows else _GENESIS}
