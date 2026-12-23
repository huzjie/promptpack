"""16: 哈希链账本 —— 追加、校验、抓篡改（改字段 / 删一行 / 断链）。"""
import os

import _bootstrap
from promptpack.contract.errors import LedgerError
from promptpack.persistence.ledger import Ledger
from promptpack.persistence.paths import Workspace


def main() -> None:
    ws = Workspace(_bootstrap.fresh_workspace("ex16"))
    led = Ledger(ws)

    e0 = led.append("build", name="<pack>", digest="b" * 16, tokens=100, verdict="ALLOW")
    e1 = led.append("render", name="code-review", digest="d" * 16, tokens=50, verdict="ALLOW")
    e2 = led.append("render", name="triage", digest="e" * 16, tokens=30, verdict="DENY")
    _bootstrap.check(e0["seq"] == 0 and e1["seq"] == 1 and e2["seq"] == 2, "seq 从 0 连续")
    _bootstrap.check(e1["prev_hash"] == e0["entry_hash"], "prev_hash 衔接上一条")
    _bootstrap.check(len(e0["entry_hash"]) == 64, "entry_hash 是 sha256 十六进制")

    v = led.verify()
    _bootstrap.check(v["ok"] and v["count"] == 3, "verify 通过（3 条）")
    _bootstrap.check(led.count("render") == 2, "按 kind 计数")
    _bootstrap.check(led.head_hash() == e2["entry_hash"], "head_hash = 最后一条的 hash")

    # 篡改 1：改一个字段的 tokens → verify 抓出
    path = led.path
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    tampered = lines[1].replace('"tokens": 50', '"tokens": 999')
    _bootstrap.check(tampered != lines[1], "构造出被改的字段")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join([lines[0], tampered, lines[2]]) + "\n")
    try:
        led.verify()
        _bootstrap.check(False, "篡改后 verify 应抛 LedgerError")
    except LedgerError as exc:
        _bootstrap.check("第 2 条" in str(exc) or "entry_hash" in str(exc),
                         "改字段被抓：%s" % str(exc)[:60])

    # 篡改 2：删掉中间一条 → seq 断
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join([lines[0], lines[2]]) + "\n")
    try:
        led.verify()
        _bootstrap.check(False, "删行后 verify 应抛 LedgerError")
    except LedgerError as exc:
        _bootstrap.check("seq" in str(exc), "删行被 seq 不连续抓到")

    # 恢复：重新写回完整链
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    _bootstrap.check(led.verify()["ok"], "恢复后校验重新通过")


if __name__ == "__main__":
    main()
