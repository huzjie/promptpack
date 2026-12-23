"""08: 守卫脱敏 —— DENY 命中替换成 [REDACTED:RULE_ID]，保留其余文本。"""
import _bootstrap
from promptpack.guards.scanner import scan_with_redaction
from promptpack.contract.policy import Policy


def main() -> None:
    text = "请用这个 token 调接口：ghp_abcdefghijklmnopqrstuvwxyz0123 ，谢谢"
    out, report = scan_with_redaction(text, Policy())
    _bootstrap.check(report.verdict == "DENY", "verdict=DENY")
    _bootstrap.check("[REDACTED:SEC-GITHUB-TOKEN]" in out, "token 被替换")
    _bootstrap.check("ghp_" not in out, "原文里的 token 不在了")
    _bootstrap.check("谢谢" in out, "其余文本保留")
    print("  脱敏后:", out)

    # 多条命中：从后往前替换（避免偏移错乱）
    text2 = "AKIAIOSFODNN7EXAMPLE 和 ghp_abcdefghijklmnopqrstuvwxyz0123"
    out2, r2 = scan_with_redaction(text2, Policy())
    _bootstrap.check(r2.verdict == "DENY", "两条命中")
    _bootstrap.check("AKIA" not in out2 and "ghp_" not in out2, "两条都替换")
    _bootstrap.check("[REDACTED:" in out2 and out2.count("[REDACTED:") == 2,
                     "两个 REDACTED 标记")

    # 干净文本原样返回
    out3, r3 = scan_with_redaction("正常文本", Policy())
    _bootstrap.check(out3 == "正常文本" and r3.verdict == "ALLOW", "干净文本不动")


if __name__ == "__main__":
    main()
