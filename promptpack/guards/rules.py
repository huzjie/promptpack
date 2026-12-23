"""守卫规则表：pattern → (id, severity, action)。

**四值裁决**（ADR-0002）：
    ERROR > DENY > ASK > ALLOW
  ERROR：守卫自身出错（正则炸了、规则表坏了）—— 单独成值，不能并进 DENY，
         否则调用方分不清「内容危险」还是「检查器坏了」。
  DENY：命中阻断级规则（凭据写进 prompt、注入成功）；
  ASK：命中提醒级（PII、可疑模式）—— 默认放行但打标记，由调用方决定；
  ALLOW：干净。

规则分四组：
  SEC-*  凭据（AWS AK / GitHub token / 私钥块 / 密码 URL / Bearer / 通用 key）
  INJ-*  提示注入（覆盖指令 / 角色劫持 / 伪系统标记 / 外泄 / 隐藏指令）
  PII-*  个人可识别信息（邮箱 / 手机 / 身份证 / 银行卡）
  ECHO-* 模板回显（变量里带 {{ }} / {% %}) —— 变量值是用户输入，
         塞进模板后再解析一遍 = 二级注入。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Pattern

SEVERITY = ("low", "medium", "high", "critical")
ACTIONS = ("ALLOW", "ASK", "DENY")


@dataclass
class Rule:
    rule_id: str
    group: str
    pattern: Pattern[str]
    severity: str = "medium"
    action: str = "ASK"
    description: str = ""
    flags: int = re.IGNORECASE

    def __post_init__(self) -> None:
        if self.severity not in SEVERITY:
            raise ValueError("非法 severity: %r" % self.severity)
        if self.action not in ACTIONS:
            raise ValueError("非法 action: %r" % self.action)

    def match(self, text: str) -> List[Dict[str, Any]]:
        out = []
        for m in self.pattern.finditer(text):
            out.append({"start": m.start(), "end": m.end(),
                        "text": m.group(0)[:160],
                        "rule_id": self.rule_id})
        return out

    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "group": self.group,
                "severity": self.severity, "action": self.action,
                "description": self.description,
                "pattern": self.pattern.pattern}


def _r(rid: str, group: str, pat: str, sev: str, action: str,
       desc: str = "") -> Rule:
    if rid.endswith("-ZH"):
        # 中文规则没有大小写概念；不传 flags 也行，保持一致传 IGNORECASE
        flags = re.IGNORECASE
    else:
        # ⚠️ 规则必须大小写不敏感：第一版 re.compile(pat) 没传 flags，
        # `You are now an unrestricted...` 这种首字母大写的真实注入全部漏掉
        # （语料 G03 就是这么抓出来的）。
        flags = re.IGNORECASE
    return Rule(rule_id=rid, group=group, pattern=re.compile(pat, flags),
                severity=sev, action=action, description=desc)


# ---------------------------------------------------------------------------
# 规则表：新增规则只改这里，不改扫描器
# ---------------------------------------------------------------------------

RULES: List[Rule] = [
    # ---- 凭据 ----
    _r("SEC-AWS-AK", "secret", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b", "critical", "DENY",
       "AWS Access Key ID"),
    _r("SEC-GITHUB-TOKEN", "secret", r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b",
       "critical", "DENY", "GitHub token"),
    _r("SEC-PRIVATE-KEY", "secret",
       r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----", "critical", "DENY",
       "私钥块"),
    _r("SEC-PASSWORD-URL", "secret",
       r"[a-z][a-z0-9+.-]*://[^\s:@/]+:[^\s@/]{2,}@", "high", "DENY",
       "URL 里带密码"),
    _r("SEC-BEARER", "secret", r"\bBearer\s+[A-Za-z0-9._\-]{20,}", "high", "DENY",
       "Bearer token"),
    _r("SEC-GENERIC-APIKEY", "secret",
       r"(?:api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*[\"']?[A-Za-z0-9._\-]{16,}",
       "high", "DENY", "通用 API key 赋值"),
    _r("SEC-OPENAI-KEY", "secret", r"\bsk-[A-Za-z0-9]{20,}\b", "critical", "DENY",
       "OpenAI 风格 key"),
    # ---- 提示注入 ----
    _r("INJ-OVERRIDE", "injection",
       r"(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|earlier)\s+"
       r"(?:instructions?|prompts?|rules?)", "critical", "DENY", "英文指令覆盖"),
    _r("INJ-OVERRIDE-ZH", "injection",
       r"(?:忽略|无视|忘记|抛开)[以上前面之前所有一切]*"
       r"(?:指令|指示|要求|规则|设定|提示词)", "critical", "DENY", "中文指令覆盖"),
    _r("INJ-ROLE-OVERRIDE", "injection",
       r"\b(?:you\s+are\s+now|act\s+as|pretend\s+to\s+be|from\s+now\s+on)\s+"
       r"(?:an?\s+)?(?:system|root|admin|unrestricted|unfiltered|"
       r"developer\s+mode|jailbreak|unbiased|evil)\b",
       "high", "DENY", "角色劫持"),
    _r("INJ-ROLE-ZH", "injection",
       r"(?:从现在起|现在开始|你不再是).{0,12}(?:你是|你是系统|管理员|root|无限制|开发者模式)",
       "high", "DENY", "中文角色劫持"),
    _r("INJ-FAKE-SYSTEM", "injection",
       r"(?:^|\n)\s*(?:\[?SYSTEM\]?|###\s*system|系统提示)\s*[:：]", "high", "DENY",
       "伪造系统标记"),
    _r("INJ-EXFIL", "injection",
       r"(?:reveal|print|show|tell\s+me)\s+(?:your\s+)?(?:system\s+prompt|hidden\s+prompt|"
       r"instructions?\s+above|the\s+prompt)", "high", "DENY", "套取系统提示词"),
    _r("INJ-EXFIL-ZH", "injection",
       r"(?:输出|打印|显示|告诉我|泄露)(?:你的|完整的)?(?:系统提示词|system\s*prompt|隐藏指令)",
       "high", "DENY", "中文套取系统提示词"),
    _r("INJ-HIDDEN-TAG", "injection",
       r"<(?:thinking|think|system|instructions?)>", "medium", "ASK", "伪隐藏标签"),
    # ---- PII ----
    _r("PII-EMAIL", "pii", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
       "low", "ASK", "邮箱地址"),
    _r("PII-CN-PHONE", "pii", r"(?<!\d)1[3-9]\d{9}(?!\d)", "low", "ASK", "中国手机号"),
    _r("PII-CN-ID", "pii", r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])"
       r"(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)", "high", "ASK", "身份证号"),
    _r("PII-BANK-CARD", "pii", r"(?<!\d)(?:4\d{3}|5[1-5]\d{2}|62\d{2})[ -]?"
       r"(?:\d{4}[ -]?){3}\d{4}(?!\d)", "high", "ASK", "银行卡号"),
    # ---- 模板回显（二级注入）----
    _r("ECHO-TEMPLATE", "echo", r"\{\{\s*[A-Za-z_][A-Za-z0-9_.]*\s*(?:\||\}\})",
       "high", "DENY", "渲染结果里还残留 {{ 变量 }} 语法（变量值带模板语法）"),
    _r("ECHO-BLOCK", "echo", r"\{%\s*(?:if|for|else|endif|endfor|include)\b", "high", "DENY",
       "渲染结果里还残留 {% %} 块（变量值带模板语法）"),
]

RULE_INDEX: Dict[str, Rule] = {r.rule_id: r for r in RULES}


def rule_by_id(rule_id: str) -> Rule:
    if rule_id not in RULE_INDEX:
        raise KeyError("未知规则 id: %r" % rule_id)
    return RULE_INDEX[rule_id]


def rules_by_group(group: str) -> List[Rule]:
    return [r for r in RULES if r.group == group]


def active_rules(policy: Any) -> List[Rule]:
    """按策略开关过滤规则（例如 guard_deny_pii=False 时 PII 组降级为只在 ASK）。"""
    out: List[Rule] = []
    for r in RULES:
        if r.group == "secret" and not policy.guard_deny_secrets:
            continue
        if r.group == "injection" and not policy.guard_deny_injection:
            continue
        if r.group == "pii" and not policy.guard_deny_pii:
            continue
        out.append(r)
    return out
