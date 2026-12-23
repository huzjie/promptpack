"""报告渲染器：把 dict 变成可读文本 / JSON / HTML。

**HTML 必须转义**（ADR-0011）：模板正文与变量值都可能含 `<script>`，
变量值是用户输入。`_e()` 做 html.escape；`_json_in_html` 只用于 <pre> 文本。
"""

from __future__ import annotations

import html
import json
from typing import Any, Dict, List


def _e(s: Any) -> str:
    return html.escape(str(s), quote=True)


def render_json(report: Dict[str, Any]) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2, default=str, sort_keys=True)


# ---------------------------------------------------------------------------
# 文本报告
# ---------------------------------------------------------------------------

def text_templates(templates: List[Dict[str, Any]]) -> str:
    lines = ["模板（%d）" % len(templates), ""]
    for t in templates:
        lines.append("- %-16s v%-8s %5d tok  %s  [%s]"
                     % (t["name"], t["version"], t["tokens"],
                        t.get("title", "") or "-",
                        ",".join(t.get("tags") or []) or "-"))
        req = t.get("required_vars") or []
        if req:
            lines.append("    必填: %s" % ", ".join(req))
    return "\n".join(lines)


def text_lint(issues: List[str], name: str = "") -> str:
    head = "lint: %s" % (name or "包")
    if not issues:
        return "%s —— 通过（0 个问题）" % head
    return "%s —— %d 个问题\n%s" % (head, len(issues),
                                    "\n".join("  - %s" % i for i in issues))


def text_drift(report: Dict[str, Any]) -> str:
    rows = report.get("changed") or []
    head = "漂移报告（基线 %s）：%d 个模板有变化" % (
        (report.get("snapshot_build") or "-")[:16], len(rows))
    if not rows:
        return head + "\n  （无变化）"
    out = [head, ""]
    for r in rows:
        flags = "!" if r.get("significant") else " "
        out.append("%s %s  字段: %s  token %+d"
                   % (flags, r["name"], ", ".join(r.get("changed_fields") or []) or "-",
                      r.get("token_delta", 0)))
        for s in r.get("sections") or []:
            out.append("    · %s  %s → %s" % (s["section_id"], s["before"], s["after"]))
        if r.get("whitespace_only"):
            out.append("    · 仅空白变化（不视为重大变更）")
    return "\n".join(out)


def text_cost(summary: Dict[str, Any]) -> str:
    return ("成本核算：%d 次渲染（缓存命中 %d，命中率 %.0f%%）\n"
            "  送出 token  %d\n  缓存 token  %d\n  毛计 token  %d\n  节省比例  %.1f%%"
            % (summary.get("renders", 0), summary.get("cache_hits", 0),
               summary.get("hit_rate", 0) * 100,
               summary.get("rendered_tokens", 0),
               summary.get("cached_tokens", 0),
               summary.get("gross_tokens", 0),
               summary.get("saving_ratio", 0) * 100))


def text_ledger(ledger_summary: Dict[str, Any], verified: bool = True) -> str:
    lines = ["账本：%d 条（校验%s）" % (ledger_summary.get("entries", 0),
                                       "通过" if verified else "失败")]
    for k, v in sorted((ledger_summary.get("by_kind") or {}).items()):
        lines.append("  %-12s %d" % (k, v))
    vs = ledger_summary.get("verdicts") or {}
    if vs:
        lines.append("  verdicts: " + ", ".join("%s=%d" % (k, v) for k, v in sorted(vs.items())))
    lines.append("  head: %s" % (ledger_summary.get("head") or "")[:16])
    return "\n".join(lines)


def text_render_result(res: Any) -> str:
    """单次渲染结果的摘要（不含正文）。"""
    return ("渲染 %s@%s  %d token / %d 字符  verdict=%s  %s"
            % (res.name, res.version, res.tokens, res.chars, res.verdict,
               "(cached)" if res.cache_hit else ""))


# ---------------------------------------------------------------------------
# HTML 报告
# ---------------------------------------------------------------------------

_CSS = """
:root{--bg:#ffffff;--fg:#1f2328;--muted:#6b7280;--line:#e5e7eb;
--accent:#e60012;--ok:#15803d;--warn:#b45309;--bad:#b91c1c}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,"Segoe UI",Roboto,"Helvetica Neue",sans-serif;
color:var(--fg);background:var(--bg);line-height:1.55}
main{max-width:960px;margin:0 auto;padding:32px 24px}
h1{font-size:22px;margin:0 0 4px}
h2{font-size:16px;margin:28px 0 10px;padding-bottom:6px;border-bottom:1px solid var(--line)}
.muted{color:var(--muted);font-size:13px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;
vertical-align:top}
th{background:#f9fafb;font-weight:600}
code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px}
pre{background:#f6f8fa;border:1px solid var(--line);border-radius:6px;
padding:12px;overflow:auto;white-space:pre-wrap}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;
font-weight:600;border:1px solid transparent}
.ALLOW{background:#ecfdf5;color:var(--ok);border-color:#a7f3d0}
.ASK{background:#fffbeb;color:var(--warn);border-color:#fde68a}
.DENY,.ERROR{background:#fef2f2;color:var(--bad);border-color:#fecaca}
.kv{display:flex;flex-wrap:wrap;gap:24px}
.kv div{min-width:120px}
.kv .n{font-size:20px;font-weight:700}
.kv .l{font-size:12px;color:var(--muted)}
"""


def render_html(title: str, sections: List[Dict[str, Any]]) -> str:
    """sections: [{heading, kind: text|table|pre, body}] —— 统一转义。"""
    parts = ["<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">",
             "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
             "<title>%s</title><style>%s</style></head><body><main>" % (_e(title), _CSS),
             "<h1>%s</h1>" % _e(title)]
    for sec in sections:
        parts.append("<h2>%s</h2>" % _e(sec.get("heading", "")))
        kind = sec.get("kind", "text")
        if kind == "table":
            rows = sec.get("rows") or []
            cols = sec.get("columns") or []
            parts.append("<table><thead><tr>%s</tr></thead><tbody>"
                         % "".join("<th>%s</th>" % _e(c) for c in cols))
            for r in rows:
                cells = []
                for i, c in enumerate(cols):
                    v = r[i] if i < len(r) else ""
                    cells.append("<td>%s</td>" % _e(v))
                parts.append("<tr>%s</tr>" % "".join(cells))
            parts.append("</tbody></table>")
        elif kind == "pre":
            parts.append("<pre>%s</pre>" % _e(sec.get("body", "")))
        elif kind == "kv":
            parts.append("<div class=\"kv\">")
            for k, v in sec.get("pairs") or []:
                parts.append("<div><div class=\"n\">%s</div><div class=\"l\">%s</div></div>"
                             % (_e(v), _e(k)))
            parts.append("</div>")
        else:
            parts.append("<p>%s</p>" % _e(sec.get("body", "")))
    parts.append("</main></body></html>")
    return "".join(parts)


def render_bundle_html(manifest: Dict[str, Any], ledger_summary: Dict[str, Any],
                       cost: Dict[str, Any]) -> str:
    """构建报告：清单 + 账本 + 成本 三块。"""
    entries = manifest.get("entries") or []
    rows = [[e["name"], e["version"], e["tokens"], e["digest"][:12],
             ",".join(e.get("refs") or []) or "-"] for e in entries]
    sections = [
        {"heading": "概况", "kind": "kv",
         "pairs": [("模板数", manifest.get("count", 0)),
                   ("build", manifest.get("build_id", "")),
                   ("账本条数", ledger_summary.get("entries", 0)),
                   ("缓存命中率", "%.0f%%" % (cost.get("hit_rate", 0) * 100))]},
        {"heading": "模板清单", "kind": "table",
         "columns": ["名称", "版本", "tokens", "digest", "引用"], "rows": rows},
        {"heading": "账本", "kind": "pre", "body": text_ledger(ledger_summary)},
        {"heading": "成本", "kind": "pre", "body": text_cost(cost)},
    ]
    return render_html("promptpack 构建报告", sections)
