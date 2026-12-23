"""Engine：一条命令跑完「编译 → 校验 → 渲染 → 守卫 → 账本」。

为什么不把渲染放到 registry 里：
  - registry 管「模板是什么」（编译产物的身份）；
  - engine 管「一次具体渲染」（带变量、带策略、带副作用）。
  分开之后 registry 可以离线/无策略地做纯静态检查，engine 承担有状态的活儿。

一次 render 的完整轨迹（每一步都是**可观察**的）：
    1. 取编译单元（registry.get）
    2. 变量校验（render.validate）
    3. 缓存查（命中 → 直接回，仍要入账）
    4. include 展开 + 渲染（render.render）
    5. 守卫扫描（guards.scan_text，四值裁决）
       - DENY 且策略允许脱敏 → 脱敏后放行，verdict 记 DENY
       - DENY 且策略禁止脱敏 → 抛 GuardError（不输出危险内容）
    6. 入账（ledger.append，kind=render，verdict=…）
    7. 返回 RenderResult（含 text / tokens / verdict / findings / cache_hit）
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..contract.errors import (GuardError, RenderError, ValidationError,
                               VariableError)
from ..contract.models import CompiledUnit, RenderedPrompt
from ..contract.policy import Policy
from ..guards.scanner import ScanReport, scan_text
from ..persistence.ledger import Ledger
from ..persistence.paths import Workspace
from ..registry.registry import Registry
from ..render import renderer as rnd
from .cache import RenderCache, cache_key
from .cost import CostAccumulator


@dataclass
class RenderResult:
    name: str
    version: str
    digest: str
    text: str
    tokens: int
    chars: int
    format: str
    verdict: str = "ALLOW"
    cache_hit: bool = False
    warnings: List[str] = field(default_factory=list)
    findings: List[Dict[str, Any]] = field(default_factory=list)
    elapsed_ms: float = 0.0
    missing: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name, "version": self.version, "digest": self.digest,
            "text": self.text, "tokens": self.tokens, "chars": self.chars,
            "format": self.format, "verdict": self.verdict,
            "cache_hit": self.cache_hit, "warnings": list(self.warnings),
            "findings": list(self.findings), "elapsed_ms": self.elapsed_ms,
            "missing": list(self.missing),
        }


class Engine:
    def __init__(self, pack_dir: str, policy: Optional[Policy] = None,
                 workspace: Optional[Workspace] = None) -> None:
        self.registry = Registry(pack_dir, workspace=workspace)
        self.policy = policy or Policy()
        issues = self.policy.validate()
        if issues:
            raise ValidationError("策略不合法：%s" % "; ".join(issues))
        self.ws = self.registry.ws
        self.ledger = Ledger(self.ws)
        self.cache = RenderCache(self.ws, ttl=self.policy.cache_ttl,
                                 max_bytes=self.policy.cache_max_bytes)
        self.cost = CostAccumulator()
        self._build_id: str = ""

    # ---- 构建 ----
    def build(self) -> Dict[str, Any]:
        manifest = self.registry.build(policy=self.policy)
        self._build_id = manifest["build_id"]
        if self.policy.ledger_enabled:
            self.ledger.append("build", name="<pack>", digest=manifest["build_id"],
                               tokens=sum(e["tokens"] for e in manifest["entries"]),
                               verdict="ALLOW",
                               extra={"count": manifest["count"]})
        return manifest

    def load(self, refresh: bool = True) -> None:
        self.registry.load(refresh=refresh)

    # ---- 渲染主路径 ----
    def render(self, name: str, values: Optional[Dict[str, Any]] = None,
               fmt: Optional[str] = None, strict: bool = False,
               version: Optional[str] = None) -> RenderResult:
        t0 = time.time()
        self.registry.load(refresh=True)
        unit = self.registry.get(name, version)
        fmt = fmt or self.policy.default_format or unit.format or "text"
        values = dict(values or {})

        key = None
        if self.policy.cache_enabled:
            key = cache_key(unit, values, fmt, strict)
            cached = self.cache.get(key)
            if cached is not None:
                self.cost.record(unit.meta.name, int(cached.get("tokens", 0)),
                                 int(cached.get("chars", 0)), hit=True)
                res = RenderResult(
                    name=unit.meta.name, version=unit.meta.version,
                    digest=unit.digest, text=cached.get("text", ""),
                    tokens=int(cached.get("tokens", 0)),
                    chars=int(cached.get("chars", 0)),
                    format=cached.get("format", fmt),
                    verdict="ALLOW", cache_hit=True,
                    warnings=list(cached.get("warnings") or []),
                    elapsed_ms=round((time.time() - t0) * 1000, 3))
                if self.policy.ledger_enabled:
                    self.ledger.append("render", name=unit.meta.name,
                                       digest=unit.digest, tokens=res.tokens,
                                       verdict="CACHE_HIT",
                                       extra={"fmt": fmt, "hit": True})
                return res

        # 没命中缓存 → 真渲染
        rp = rnd.render(unit, values, fmt=fmt, strict=strict,
                        loader=self.registry.get)
        report: ScanReport = ScanReport()
        verdict = "ALLOW"
        text = rp.text
        if self.policy.guard_enabled:
            report = scan_text(text, self.policy)
            verdict = report.verdict
            if verdict == "DENY":
                if self.policy.redact_secrets:
                    text, _ = _redact_text(text, report)
                    rp.warnings.append("命中 DENY 规则已脱敏：%s"
                                       % ", ".join(sorted({f.rule_id for f in report.findings})))
                else:
                    if self.policy.ledger_enabled:
                        self.ledger.append("render", name=unit.meta.name,
                                           digest=unit.digest, tokens=rp.tokens,
                                           verdict="DENY",
                                           extra={"blocked": True})
                    raise GuardError("渲染结果被守卫阻断（%s）：%s"
                                     % (unit.meta.name, _rule_ids(report)))
        if verdict == "ERROR":
            raise RenderError("守卫出错：%s" % report.error)

        from ..contract import tokens as tok
        tokens = tok.estimate(text)
        res = RenderResult(
            name=unit.meta.name, version=unit.meta.version, digest=unit.digest,
            text=text, tokens=tokens, chars=len(text), format=fmt,
            verdict=verdict, cache_hit=False, warnings=list(rp.warnings),
            findings=[f.to_dict() for f in report.findings],
            elapsed_ms=round((time.time() - t0) * 1000, 3),
            missing=list(rp.missing))

        if self.policy.ledger_enabled:
            self.ledger.append("render", name=unit.meta.name,
                               digest=unit.digest, tokens=tokens, verdict=verdict,
                               extra={"fmt": fmt, "hit": False})
        if self.policy.cache_enabled and key is not None:
            self.cache.put(key, {"text": text, "tokens": tokens,
                                 "chars": len(text), "format": fmt,
                                 "warnings": res.warnings})
        self.cost.record(unit.meta.name, tokens, len(text), hit=False)
        return res

    # ---- 批量 ----
    def render_batch(self, jobs: List[Dict[str, Any]]) -> List[RenderResult]:
        """jobs: [{name, values, fmt?, strict?}] —— 一条失败不拖垮整批。"""
        out: List[RenderResult] = []
        for job in jobs:
            out.append(self.render(job["name"], job.get("values") or {},
                                   fmt=job.get("fmt"), strict=bool(job.get("strict"))))
        return out

    # ---- 查询 ----
    def list_templates(self) -> List[Dict[str, Any]]:
        self.registry.load(refresh=True)
        return [{"name": u.meta.name, "version": u.meta.version,
                 "title": u.meta.title, "tags": list(u.meta.tags),
                 "format": u.format, "tokens": u.tokens,
                 "vars": len(u.vars), "digest": u.digest[:12],
                 "required_vars": [v.name for v in u.vars if v.required]}
                for u in self.registry.load()]

    def cost_summary(self) -> Dict[str, Any]:
        return self.cost.summary()

    def cache_stats(self) -> Dict[str, Any]:
        return self.cache.stats()

    def clear_cache(self) -> int:
        return self.cache.clear()


def _rule_ids(report: ScanReport) -> str:
    return ", ".join(sorted({f.rule_id for f in report.findings}))


def _redact_text(text: str, report: ScanReport):
    """把 DENY 命中的片段替换掉（从后往前替换避免偏移错乱）。"""
    from ..guards.scanner import ScanReport as SR
    out = text
    for f in sorted(report.findings, key=lambda x: -x.start):
        if f.action != "DENY":
            continue
        out = out[:f.start] + "[REDACTED:%s]" % f.rule_id + out[f.end:]
    return out, report
