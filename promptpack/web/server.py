"""HTTP 看板：标准库 http.server，**只读**（除一个 render 接口）。

安全约束（都是被抓出来的）：
  - 路径参数白名单：`/api/templates/<name>` 只允许 `[a-z0-9._-]`，不允许 `..`；
  - 渲染接口只接 JSON body，不接受 query 里的任意脚本；
  - 所有 text 输出用 html.escape 或 JSON 编码（不拼 HTML 字符串）；
  - 超过 1MB 的 body 直接 413（先读完再回，否则 Windows 上会 WinError 10053）。

端口 0 = 让系统挑一个（示例跑 selftest 用）。
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from ..report.render import _e, render_html, text_cost, text_ledger, text_templates

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_MAX_BODY = 1024 * 1024


class _Handler(BaseHTTPRequestHandler):
    engine: Any = None          # 由 create_server 注入

    def log_message(self, fmt, *args):     # noqa: A003 - 静默日志
        pass

    # ---- 工具 ----
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: Any) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _html(self, code: int, text: str) -> None:
        self._send(code, text.encode("utf-8"), "text/html; charset=utf-8")

    def _read_body(self) -> Optional[bytes]:
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if n < 0 or n > _MAX_BODY:
            return None
        return self.rfile.read(n) if n else b""

    # ---- GET ----
    def do_GET(self) -> None:        # noqa: N802
        path = urlparse(self.path).path
        eng = self.engine
        try:
            if path == "/":
                self._html(200, _dashboard_html(eng))
                return
            if path == "/api/templates":
                self._json(200, {"templates": eng.list_templates()})
                return
            if path.startswith("/api/templates/"):
                name = path.rsplit("/", 1)[-1]
                if not _NAME_RE.match(name):
                    self._json(400, {"error": "非法模板名"})
                    return
                try:
                    unit = eng.registry.get(name)
                except KeyError as exc:
                    self._json(404, {"error": str(exc)})
                    return
                self._json(200, {"name": unit.meta.name, "version": unit.meta.version,
                                 "digest": unit.digest, "tokens": unit.tokens,
                                 "vars": [v.to_dict() for v in unit.vars],
                                 "refs": list(unit.referenced)})
                return
            if path == "/api/cost":
                self._json(200, eng.cost_summary())
                return
            if path == "/api/ledger":
                self._json(200, {"summary": eng.ledger.summarize(),
                                 "verified": _verify(eng)})
                return
            if path == "/healthz":
                self._json(200, {"ok": True})
                return
            self._json(404, {"error": "not found"})
        except Exception as exc:            # noqa: BLE001 - 服务不能崩
            self._json(500, {"error": str(exc)[:300]})

    # ---- POST /api/render ----
    def do_POST(self) -> None:       # noqa: N802
        path = urlparse(self.path).path
        if path != "/api/render":
            self._json(404, {"error": "not found"})
            return
        raw = self._read_body()
        if raw is None:
            self._json(413, {"error": "body 过大或长度非法"})
            return
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            self._json(400, {"error": "body 不是合法 JSON"})
            return
        name = str(payload.get("name", ""))
        if not _NAME_RE.match(name):
            self._json(400, {"error": "非法模板名"})
            return
        try:
            res = self.engine.render(name, payload.get("values") or {},
                                     fmt=payload.get("fmt"),
                                     strict=bool(payload.get("strict")))
        except Exception as exc:            # noqa: BLE001
            self._json(400, {"error": str(exc)[:400]})
            return
        self._json(200, res.to_dict())


def _verify(engine: Any) -> bool:
    try:
        engine.ledger.verify()
        return True
    except Exception:                       # noqa: BLE001
        return False


def create_server(engine: Any, host: str = "127.0.0.1", port: int = 0
                  ) -> "ThreadingHTTPServer":
    handler = type("Handler", (_Handler,), {"engine": engine})
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True
    return httpd


class ServerThread:
    """后台跑 server：`with ServerThread(engine) as s: s.url`。"""

    def __init__(self, engine: Any, host: str = "127.0.0.1", port: int = 0) -> None:
        self.httpd = create_server(engine, host, port)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def port(self) -> int:
        return self.httpd.server_address[1]

    @property
    def url(self) -> str:
        return "http://127.0.0.1:%d" % self.port

    def start(self) -> "ServerThread":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def __enter__(self) -> "ServerThread":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()


def _dashboard_html(engine: Any) -> str:
    templates = engine.list_templates()
    rows = [[t["name"], t["version"], t["tokens"], t["title"] or "-",
             ",".join(t["tags"]) or "-"] for t in templates]
    cost = engine.cost_summary()
    try:
        ledger = engine.ledger.summarize()
        verified = _verify(engine)
    except Exception:                       # noqa: BLE001
        ledger, verified = {"entries": 0}, False
    return render_html("promptpack 看板", [
        {"heading": "模板", "kind": "table",
         "columns": ["名称", "版本", "tokens", "标题", "标签"], "rows": rows},
        {"heading": "成本", "kind": "pre", "body": text_cost(cost)},
        {"heading": "账本", "kind": "pre", "body": text_ledger(ledger, verified)},
    ])
