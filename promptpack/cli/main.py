"""promptpack CLI。

    promptpack build    [--pack DIR] [--preset NAME] [--json]
    promptpack list     [--pack DIR] [--json]
    promptpack render   NAME -v language=python -v diff=@diff.txt [--fmt text|chat|json]
    promptpack lint     [--pack DIR] [--strict] [--json]
    promptpack guard    --text "..." [--json] | --from-file FILE
    promptpack drift    [--since BUILD] [--json]
    promptpack impact   NAME [--json]
    promptpack ledger   [--verify] [--json]
    promptpack cost     [--json]
    promptpack graph    [--json]
    promptpack serve    [--port 8765]
    promptpack doctor   [--json]

统一退出码：0 成功 / 2 用法 / 3 校验 / 4 运行 / 5 外部。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

from ..contract.errors import PromptPackError, UsageError, ValidationError
from ..contract.policy import Policy
from ..config.loader import load_policy, default_preset, preset_names
from ..guards.scanner import explain, scan_text
from ..persistence.paths import Workspace
from ..registry.registry import Registry
from ..report import render as rep
from ..report.linter import lint_unit
from ..runtime import drift as drift_mod
from ..runtime.engine import Engine
from ..runtime.baseline import BaselineStore

DEFAULT_PACK = "pack"


# ---------------------------------------------------------------------------
# 参数解析
# ---------------------------------------------------------------------------

def _parse_kv(items: List[str]) -> Dict[str, Any]:
    """-v k=v → {k: v}；@file 表示从文件读；可重复（同名后者覆盖）。"""
    out: Dict[str, Any] = {}
    for item in items or []:
        if "=" not in item:
            raise UsageError("-v 需要 key=value 形式，得到 %r" % item)
        k, v = item.split("=", 1)
        k = k.strip()
        if v.startswith("@"):
            path = v[1:]
            if not os.path.isfile(path):
                raise UsageError("找不到变量文件 %r" % path)
            with open(path, encoding="utf-8") as f:
                out[k] = f.read()
        elif v.startswith("{") or v.startswith("["):
            try:
                out[k] = json.loads(v)
            except ValueError:
                out[k] = v
        else:
            out[k] = v
    return out


def _resolve_policy(args: argparse.Namespace) -> Policy:
    if getattr(args, "preset", None):
        return load_policy(args.preset)
    return default_preset()


def _pack_dir(args: argparse.Namespace) -> str:
    return os.path.abspath(getattr(args, "pack", None) or DEFAULT_PACK)


def _out(args: argparse.Namespace, obj: Any, text: str) -> None:
    if getattr(args, "json", False):
        print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))
    else:
        print(text)


def _engine(args: argparse.Namespace) -> Engine:
    ws = Workspace(os.path.join(_pack_dir(args), ".promptpack"))
    return Engine(_pack_dir(args), _resolve_policy(args), workspace=ws)


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------

def cmd_build(args: argparse.Namespace) -> int:
    eng = _engine(args)
    manifest = eng.build()
    text = "已构建 %d 个模板（build_id=%s）" % (manifest["count"], manifest["build_id"])
    _out(args, manifest, text)
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    eng = _engine(args)
    items = eng.list_templates()
    _out(args, {"templates": items}, rep.text_templates(items))
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    eng = _engine(args)
    values = _parse_kv(args.var)
    res = eng.render(args.name, values, fmt=args.fmt, strict=args.strict,
                     version=args.version)
    if args.json:
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
    elif args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(res.text)
        print("已写出 %s（%d token）" % (args.out, res.tokens))
    else:
        print(res.text)
    if args.verbose:
        print("\n--- 统计：%d token / %d 字符 / verdict=%s / %dms ---"
              % (res.tokens, res.chars, res.verdict, res.elapsed_ms),
              file=sys.stderr)
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    reg = Registry(_pack_dir(args))
    issues: List[Dict[str, Any]] = []
    units = reg.load(refresh=True)
    for u in units:
        for it in lint_unit(u):
            issues.append({"template": u.meta.name, **it})
    errors = [i for i in issues if i["level"] == "error"]
    warnings = [i for i in issues if i["level"] == "warning"]
    infos = [i for i in issues if i["level"] == "info"]
    summary = {"templates": len(units), "errors": len(errors),
               "warnings": len(warnings), "infos": len(infos), "issues": issues}
    text = "lint：%d 个模板，error %d / warning %d / info %d" % (
        len(units), len(errors), len(warnings), len(infos))
    if errors:
        text += "\n" + "\n".join("  - [%s] %s: %s" % (i["rule"], i["template"], i["msg"])
                                 for i in errors)
    if warnings:
        text += "\n" + "\n".join("  - [%s] %s: %s" % (i["rule"], i["template"], i["msg"])
                                 for i in warnings)
    _out(args, summary, text)
    if args.strict and errors:
        return 3
    return 0


def cmd_guard(args: argparse.Namespace) -> int:
    pol = _resolve_policy(args)
    text = args.text or ""
    if args.from_file:
        with open(args.from_file, encoding="utf-8") as f:
            text = f.read()
    if not text and not args.text:
        raise UsageError("guard 需要 --text 或 --from-file")
    report = scan_text(text, pol)
    _out(args, report.to_dict(), explain(report))
    return 1 if report.verdict == "DENY" else 0


def cmd_drift(args: argparse.Namespace) -> int:
    reg = Registry(_pack_dir(args))
    reg.load(refresh=True)
    rep_obj = drift_mod.drift_report(reg, since=args.since)
    _out(args, rep_obj, rep.text_drift(rep_obj))
    return 0


def cmd_impact(args: argparse.Namespace) -> int:
    reg = Registry(_pack_dir(args))
    reg.load(refresh=True)
    info = drift_mod.change_impact(reg, args.name)
    text = "修改 %s 会影响 %d 个模板：%s" % (
        args.name, info["impact_count"],
        ", ".join(info["impact"]) or "（无）")
    _out(args, info, text)
    return 0


def cmd_ledger(args: argparse.Namespace) -> int:
    eng = _engine(args)
    if args.verify:
        try:
            res = eng.ledger.verify()
        except PromptPackError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}) if args.json
                  else "账本校验失败：%s" % exc)
            return 4
        _out(args, res, "账本校验通过（%d 条）" % res["count"])
        return 0
    summary = eng.ledger.summarize()
    _out(args, summary, rep.text_ledger(summary))
    return 0


def cmd_cost(args: argparse.Namespace) -> int:
    eng = _engine(args)
    summary = eng.cost_summary()
    _out(args, summary, rep.text_cost(summary))
    return 0


def cmd_graph(args: argparse.Namespace) -> int:
    reg = Registry(_pack_dir(args))
    reg.load(refresh=True)
    graph = reg.graph()
    data = graph.to_dict()
    data["cycles"] = graph.find_cycles()
    data["order"] = graph.topological_order() if not graph.find_cycles() else []
    text = "引用图：%d 节点 / %d 边\n" % (data["nodes"], data["edges"])
    for name, deps in data["deps"].items():
        if deps:
            text += "  %s → %s\n" % (name, ", ".join(deps))
    _out(args, data, text.rstrip())
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from ..web.server import create_server
    eng = _engine(args)
    httpd = create_server(eng, host=args.host, port=args.port)
    print("promptpack 看板: http://%s:%d/" % (args.host, httpd.server_address[1]))
    print("Ctrl-C 退出")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    from ..evals import doctor
    results = doctor.run_all(_pack_dir(args))
    passed = sum(1 for r in results if r["ok"])
    if args.json:
        print(json.dumps({"passed": passed, "total": len(results),
                          "checks": results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print("%s %-38s %s" % ("PASS" if r["ok"] else "FAIL",
                                    r["name"], r.get("detail", "")))
        print("doctor：%d/%d 通过" % (passed, len(results)))
    return 0 if passed == len(results) else 3


# ---------------------------------------------------------------------------
# 组装 parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="promptpack",
                                 description="可版本化 Prompt 资产编译器")
    ap.add_argument("--version", action="version", version="promptpack 1.0.0")
    sub = ap.add_subparsers(dest="cmd")

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--pack", default=None, help="模板目录（默认 pack）")
        p.add_argument("--preset", default=None,
                       help="策略预设名（%s）" % ", ".join(preset_names()[:4]) + " …")
        p.add_argument("--json", action="store_true")

    p = sub.add_parser("build", help="校验 + 编译 + 存 + 写 manifest")
    add_common(p); p.set_defaults(func=cmd_build)

    p = sub.add_parser("list", help="列出模板")
    add_common(p); p.set_defaults(func=cmd_list)

    p = sub.add_parser("render", help="渲染一个模板")
    add_common(p)
    p.add_argument("name")
    p.add_argument("-v", "--var", action="append", default=[], help="变量 k=v，可重复")
    p.add_argument("--fmt", default=None, choices=["text", "chat", "json"])
    p.add_argument("--strict", action="store_true")
    p.add_argument("--version", default=None, help="指定模板版本")
    p.add_argument("--out", default=None, help="输出到文件")
    p.add_argument("--verbose", action="store_true")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("lint", help="模板静态检查")
    add_common(p)
    p.add_argument("--strict", action="store_true", help="有 error 即退出码 3")
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser("guard", help="守卫扫描一段文本")
    add_common(p)
    p.add_argument("--text", default=None)
    p.add_argument("--from-file", default=None)
    p.set_defaults(func=cmd_guard)

    p = sub.add_parser("drift", help="漂移报告")
    add_common(p); p.add_argument("--since", default=None); p.set_defaults(func=cmd_drift)

    p = sub.add_parser("impact", help="改一个模板的影响面")
    add_common(p); p.add_argument("name"); p.set_defaults(func=cmd_impact)

    p = sub.add_parser("ledger", help="查看/校验账本")
    add_common(p); p.add_argument("--verify", action="store_true")
    p.set_defaults(func=cmd_ledger)

    p = sub.add_parser("cost", help="成本核算")
    add_common(p); p.set_defaults(func=cmd_cost)

    p = sub.add_parser("graph", help="引用图")
    add_common(p); p.set_defaults(func=cmd_graph)

    p = sub.add_parser("serve", help="启动 HTTP 看板")
    add_common(p)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("doctor", help="自检套件")
    p.add_argument("--pack", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_doctor)

    return ap


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    try:
        return int(args.func(args))
    except PromptPackError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"error": str(exc), "code": exc.exit_code},
                             ensure_ascii=False))
        else:
            print("错误：%s" % exc, file=sys.stderr)
        return exc.exit_code
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
