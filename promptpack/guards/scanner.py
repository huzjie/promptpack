"""扫描器：把规则表扫到渲染后的文本上，给出 ScanReport。

ScanReport.verdict 是**现算的 property**（ADR-0004）：
改了 findings（比如人工排除了一条误报），verdict 立刻跟着变，
不需要额外调用「重新计算」。

优先级：ERROR > DENY > ASK > ALLOW。
`ASK` 的规则在 `action="ASK"`，命中后不是阻断，只在报告里留痕。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .rules import RULES, Rule, active_rules, rules_by_group

VERDICT_ORDER = {"ERROR": 4, "DENY": 3, "ASK": 2, "ALLOW": 1}

# 高置信度的「误报常见型」：纯数字/域名，比如 example.com 邮箱在文档里
_IGNORABLE_DOMAINS = ("example.com", "example.org", "example.net", "localhost")


@dataclass
class Finding:
    rule_id: str
    group: str
    severity: str
    action: str
    text: str
    start: int
    end: int

    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "group": self.group,
                "severity": self.severity, "action": self.action,
                "text": self.text, "start": self.start, "end": self.end}


@dataclass
class ScanReport:
    findings: List[Finding] = field(default_factory=list)
    error: str = ""          # 非空 = 守卫自身出错
    scanned_chars: int = 0
    excluded: List[str] = field(default_factory=list)   # 人工排除的 rule_id

    @property
    def verdict(self) -> str:
        if self.error:
            return "ERROR"
        if self.excluded:
            live = [f for f in self.findings if f.rule_id not in self.excluded]
        else:
            live = self.findings
        if any(f.action == "DENY" for f in live):
            return "DENY"
        if any(f.action == "ASK" for f in live):
            return "ASK"
        return "ALLOW"

    def counts(self) -> Dict[str, int]:
        out: Dict[str, int] = {"DENY": 0, "ASK": 0}
        for f in self.findings:
            if f.rule_id in self.excluded:
                continue
            if f.action in out:
                out[f.action] += 1
        out["total"] = len([f for f in self.findings if f.rule_id not in self.excluded])
        return out

    def groups_hit(self) -> List[str]:
        return sorted({f.group for f in self.findings if f.rule_id not in self.excluded})

    def to_dict(self) -> Dict[str, Any]:
        return {"verdict": self.verdict, "counts": self.counts(),
                "groups": self.groups_hit(), "error": self.error,
                "scanned_chars": self.scanned_chars,
                "excluded": list(self.excluded),
                "findings": [f.to_dict() for f in self.findings]}


def _is_doc_placeholder(f: Finding) -> bool:
    """示例域名/占位符不算泄露（规则仍会命中，这里只做 ASK 降级提示）。"""
    t = f.text.lower()
    if any(d in t for d in _IGNORABLE_DOMAINS):
        return True
    return False


def scan_text(text: str, policy: Any = None,
              extra_rules: Optional[List[Rule]] = None) -> ScanReport:
    """扫一段文本。policy 为 None 时用全量规则。"""
    report = ScanReport(scanned_chars=len(text or ""))
    if not isinstance(text, str) or not text:
        return report

    rules: List[Rule] = list(active_rules(policy)) if policy is not None else list(RULES)
    if extra_rules:
        rules.extend(extra_rules)

    try:
        seen: set = set()
        for r in rules:
            for m in r.match(text):
                key = (r.rule_id, m["start"], m["end"])
                if key in seen:
                    continue
                seen.add(key)
                report.findings.append(Finding(
                    rule_id=r.rule_id, group=r.group, severity=r.severity,
                    action=r.action, text=m["text"], start=m["start"], end=m["end"]))
    except re.error as exc:
        report.error = "守卫正则出错：%s" % exc
    except Exception as exc:          # noqa: BLE001 - 守卫不能把主流程打挂
        report.error = "守卫异常：%s" % exc
    return report


def scan_with_redaction(text: str, policy: Any = None
                        ) -> Tuple[str, ScanReport]:
    """扫描 + 脱敏：把 DENY 命中替换成 `[REDACTED:<rule_id>]`。"""
    report = scan_text(text, policy)
    if report.verdict != "DENY" or not getattr(policy, "redact_secrets", True):
        return text, report
    out = text
    # 从后往前替换，避免偏移错乱
    for f in sorted(report.findings, key=lambda x: -x.start):
        if f.action != "DENY":
            continue
        out = out[:f.start] + "[REDACTED:%s]" % f.rule_id + out[f.end:]
    return out, report


def redact(text: str, policy: Any = None) -> Tuple[str, ScanReport]:
    return scan_with_redaction(text, policy)


def explain(report: ScanReport) -> str:
    """给 CLI 用的一句话解释。"""
    if report.error:
        return "守卫 ERROR：%s" % report.error
    c = report.counts()
    if c["total"] == 0:
        return "通过（无命中）"
    hit = ", ".join(sorted({f.rule_id for f in report.findings
                           if f.rule_id not in report.excluded}))
    return "verdict=%s 命中 %d 条（DENY %d / ASK %d）：%s" % (
        report.verdict, c["total"], c["DENY"], c["ASK"], hit)
