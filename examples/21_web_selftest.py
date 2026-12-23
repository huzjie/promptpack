"""21: Web 看板 —— 起服务 → 打接口 → 断言 → 退出（不常驻）。"""
import json
import urllib.request

import _bootstrap
from promptpack.config.loader import load_policy
from promptpack.persistence.paths import Workspace
from promptpack.runtime.engine import Engine
from promptpack.web.server import ServerThread


def _get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.status, r.read().decode("utf-8")


def _post(url, payload):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.status, r.read().decode("utf-8")


def main() -> None:
    root = _bootstrap.fresh_pack("ex21")
    ws = Workspace(root + "/.promptpack")
    eng = Engine(root, policy=load_policy("default"), workspace=ws)
    eng.build()

    with ServerThread(eng, port=0) as srv:
        # 首页看板是 HTML
        status, html = _get(srv.url + "/")
        _bootstrap.check(status == 200 and "<table" in html, "首页返回 HTML 表格")
        _bootstrap.check("promptpack 看板" in html, "看板标题对")

        # 模板列表 API
        status, body = _get(srv.url + "/api/templates")
        data = json.loads(body)
        _bootstrap.check(status == 200 and len(data["templates"]) == 8,
                         "/api/templates 列出 8 个")

        # 单模板详情
        status, body = _get(srv.url + "/api/templates/code-review")
        one = json.loads(body)
        _bootstrap.check(status == 200 and one["name"] == "code-review",
                         "/api/templates/<name> 返回详情")

        # 渲染 API
        status, body = _post(srv.url + "/api/render",
                             {"name": "support-reply",
                              "values": {"customer_name": "赵六",
                                         "question": "退款怎么走"}})
        res = json.loads(body)
        _bootstrap.check(status == 200 and "赵六" in res["text"],
                         "/api/render 返回渲染文本")

        # 渲染失败 → 400 with error
        try:
            _post(srv.url + "/api/render", {"name": "code-review", "values": {}})
            _bootstrap.check(False, "缺必填应返回 400")
        except urllib.error.HTTPError as exc:
            _bootstrap.check(exc.code == 400, "缺必填返回 400")

        # 健康检查 + 账本 + 成本
        status, body = _get(srv.url + "/healthz")
        _bootstrap.check(status == 200 and "ok" in body.lower(), "/healthz 正常")
        status, body = _get(srv.url + "/api/ledger")
        led = json.loads(body)
        _bootstrap.check(status == 200 and led.get("verified") is True,
                         "/api/ledger 返回 verified=True：%s" % led)
        _bootstrap.check(led.get("summary", {}).get("entries", 0) >= 1,
                         "/api/ledger 带账本摘要")
        status, body = _get(srv.url + "/api/cost")
        cost = json.loads(body)
        _bootstrap.check(status == 200 and "renders" in cost,
                         "/api/cost 返回成本摘要")


if __name__ == "__main__":
    main()
