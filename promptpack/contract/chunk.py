"""把渲染后的 prompt 切成「节」（section）—— 按标题 / 空行，围栏要跳过。

切片不是为分页，是为两件事：
  1. **漂移定位**：版本 A 与版本 B 的差异能定位到「哪一节变了」；
  2. **按节渲染**：chat 形态下把某一节变成独立 message（system/user）。

规则（都写进了 ADR-0006）：
  - 只认行首的 `# ` / `## ` / `### `（Markdown 标题层级 ≤ 3）；
  - 围栏代码块里的 `#` 不算标题（状态机跳过）；
  - 没有任何标题的文件 → 整份算 1 节，名为 `preamble`；
  - 空行不单独成节（空白节在漂移对比里制造噪音）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

from . import tokens as tok

_HEADING_RE = re.compile(r"^(#{1,3})\s+(.*\S)\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


@dataclass
class Section:
    section_id: str      # 如 "h1" / "h2-1" / "preamble"
    title: str
    level: int           # 0 = preamble
    text: str
    tokens: int = 0

    def __post_init__(self) -> None:
        if not self.tokens:
            self.tokens = tok.estimate(self.text)

    def to_dict(self) -> Dict[str, Any]:
        return {"section_id": self.section_id, "title": self.title,
                "level": self.level, "text": self.text, "tokens": self.tokens}

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Section":
        return cls(section_id=str(d["section_id"]), title=str(d.get("title", "")),
                   level=int(d.get("level", 0)), text=str(d.get("text", "")),
                   tokens=int(d.get("tokens", 0)))


def chunk(text: str) -> List[Section]:
    """按标题切节。返回的 section_id 用序号（不依赖行号：行号会漂）。"""
    lines = text.splitlines()
    sections: List[Section] = []
    buf: List[str] = []
    cur_title = ""
    cur_level = 0
    cur_id = "preamble"
    in_fence = False
    fence_marker = ""
    counter = 0

    def close() -> None:
        nonlocal buf
        body = "\n".join(buf).strip()
        if body:
            sections.append(Section(section_id=cur_id, title=cur_title,
                                    level=cur_level, text=body))
        buf = []

    for ln in lines:
        m = _FENCE_RE.match(ln)
        if m:
            mark = m.group(1)
            if not in_fence:
                in_fence = True
                fence_marker = mark
            elif mark == fence_marker:
                in_fence = False
            buf.append(ln)
            continue

        if not in_fence:
            hm = _HEADING_RE.match(ln)
            if hm:
                close()
                cur_level = len(hm.group(1))
                cur_title = hm.group(2).strip()
                counter += 1
                cur_id = "h%d-%d" % (cur_level, counter)
                buf = [ln]
                continue
        buf.append(ln)

    close()

    if not sections:
        # 空文本也返回一个空节，保证调用方不用再判空
        return [Section(section_id="preamble", title="", level=0, text="")]
    return sections


def find_section(sections: List[Section], title_contains: str
                 ) -> List[Section]:
    """按标题子串找节（大小写不敏感）。"""
    needle = title_contains.strip().lower()
    return [s for s in sections if needle and needle in s.title.lower()]


def total_tokens(sections: List[Section]) -> int:
    return sum(s.tokens for s in sections)
