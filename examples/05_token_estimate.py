"""05: token 估算 —— 确定性启发式（中英分开算、宁高不低）。"""
import _bootstrap
from promptpack.contract import tokens as tok


def main() -> None:
    _bootstrap.check(tok.estimate("") == 0, "空串 0 token")
    _bootstrap.check(tok.estimate("hello world") > 0, "英文 > 0")

    block = tok.estimate_block("你好世界 hello world")
    print("  分项:", block)
    _bootstrap.check(block["cjk"] == 4 and block["words"] == 2, "分项计数")
    _bootstrap.check(block["tokens"] >= 1, "总计 >= 1")

    # 确定性
    _bootstrap.check(tok.estimate("确定的消息") == tok.estimate("确定的消息"),
                     "同文本 → 同数（可复现）")

    # 中文密度高于英文
    _bootstrap.check(tok.estimate("你好你好你好") > tok.estimate("hi"),
                     "中文 6 字 > 英文 2 字母")

    # 消息列表：每条有固定开销
    msgs = [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
    est = tok.estimate_messages(msgs)
    plain = tok.estimate("sys") + tok.estimate("hi")
    _bootstrap.check(est > plain, "消息列表含每条 4 token 的固定开销")


if __name__ == "__main__":
    main()
