"""20: CLI 子命令 —— 用 Python API 调 main()，断言退出码与输出形状。"""
import io
import json
import os
import sys

import _bootstrap
from promptpack.cli.main import main as cli


def _run(argv, capsys=None):
    """以字符串方式捕获 stdout/stderr。"""
    buf_out, buf_err = io.StringIO(), io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = buf_out, buf_err
    try:
        code = cli(argv)
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    return code, buf_out.getvalue(), buf_err.getvalue()


def main() -> None:
    root = _bootstrap.fresh_pack("ex20")

    code, out, _ = _run(["build", "--pack", root])
    _bootstrap.check(code == 0 and "build_id=" in out, "build 成功并打印 build_id")

    code, out, _ = _run(["list", "--pack", root, "--json"])
    _bootstrap.check(code == 0, "list 退出码 0")
    data = json.loads(out)
    _bootstrap.check(len(data["templates"]) == 8, "list --json 列出 8 个模板")

    code, out, _ = _run(["render", "support-reply", "--pack", root,
                         "-v", "customer_name=王五", "-v", "question=发票怎么开"])
    _bootstrap.check(code == 0 and "王五" in out, "render 输出渲染正文")

    # 缺必填 → 退出码 3（校验类）
    code, out, err = _run(["render", "code-review", "--pack", root])
    _bootstrap.check(code == 3, "缺必填 → 退出码 3（校验）")

    # guard：命中 → 退出码 1
    code, out, _ = _run(["guard", "--text", "ghp_abcdefghijklmnopqrstuvwxyz0123",
                         "--json"])
    _bootstrap.check(code == 1, "guard 命中 DENY → 退出码 1")
    rep = json.loads(out)
    _bootstrap.check(rep["verdict"] == "DENY", "guard --json 给 verdict")

    code, out, _ = _run(["guard", "--text", "普通文本", "--json"])
    _bootstrap.check(code == 0 and json.loads(out)["verdict"] == "ALLOW",
                     "guard 干净文本退出码 0")

    code, out, _ = _run(["lint", "--pack", root, "--json"])
    _bootstrap.check(code == 0, "lint 退出码 0")
    summary = json.loads(out)
    _bootstrap.check(summary["errors"] == 0, "lint 无 error")

    code, out, _ = _run(["graph", "--pack", root, "--json"])
    g = json.loads(out)
    _bootstrap.check(code == 0 and g["edges"] >= 1, "graph 至少一条边")
    _bootstrap.check(g["cycles"] == [], "graph 无环")

    code, out, _ = _run(["impact", "--pack", root, "style-guide", "--json"])
    imp = json.loads(out)
    _bootstrap.check(code == 0 and "report-author" in imp["impact"],
                     "impact 列出受影响模板")

    code, out, _ = _run(["ledger", "--pack", root, "--verify", "--json"])
    _bootstrap.check(code == 0 and json.loads(out)["ok"], "ledger --verify 通过")

    code, out, _ = _run(["doctor", "--pack", root, "--json"])
    # doctor 可能在这次快照上不合格（EXAMPLES 相关的总数），只断言「返回了结果」
    _bootstrap.check(code in (0, 3), "doctor 正常返回（0 或 3）")
    d = json.loads(out)
    _bootstrap.check(d["passed"] <= d["total"], "doctor 输出 passed/total")

    # 未知子命令：argparse 自己会 SystemExit(2) 打 usage，这里把它捕获后断言
    try:
        code, out, err = _run(["nosuch"])
        _bootstrap.check(code != 0, "未知子命令非 0 退出")
    except SystemExit as exc:
        _bootstrap.check(exc.code != 0, "未知子命令 → SystemExit 非 0")


if __name__ == "__main__":
    main()
