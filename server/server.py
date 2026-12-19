# -*- coding: utf-8 -*-
"""HTTP 服务：对话 API + 任务/记忆查看 + 静态页面。标准库 http.server。"""
import json
import os
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
from assistant import ASSISTANT

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            payload = json.loads(raw or "{}")
        except json.JSONDecodeError:
            payload = {}
        if path == "/api/chat":
            agent_id = payload.get("agent", "coordinator")
            text = payload.get("text", "")
            result = {}

            def run():
                try:
                    result["reply"] = ASSISTANT.route(agent_id, text)
                except Exception as e:
                    result["reply"] = "出错：%s" % e

            th = threading.Thread(target=run, daemon=True)
            th.start()
            # 等待最多 90 秒；普通对话同步返回，任务由步骤流推送过程
            for _ in range(180):
                if "reply" in result:
                    break
                time.sleep(0.5)
            self._send(200, json.dumps(
                {"reply": result.get("reply", "处理中，步骤见上方。")},
                ensure_ascii=False))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/state":
            with ASSISTANT.lock:
                tasks = [t.to_dict() for t in ASSISTANT.tasks.values()]
            self._send(200, json.dumps(
                {"tasks": tasks,
                 "supervisor_log": [{"t": t, "msg": m} for t, m in ASSISTANT.supervisor_log]},
                ensure_ascii=False))
        elif path == "/api/memory":
            self._send(200, json.dumps(
                {"long_term": config.read_text(config.long_term_path()),
                 "tasks": config.read_text(config.tasks_path())},
                ensure_ascii=False))
        elif path == "/api/stream":
            self._stream()
        elif path == "/":
            self._serve_static("index.html")
        elif path.startswith("/static/"):
            self._serve_static(path[len("/static/"):])
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def _stream(self):
        """SSE：实时推送助理步骤（协调/分身/监督）。"""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        seq = 0
        try:
            while True:
                new = ASSISTANT.steps_since(seq)
                if new:
                    for s in new:
                        seq = s[0]
                        payload = json.dumps(
                            {"who": s[1], "t": s[2], "msg": s[3]},
                            ensure_ascii=False)
                        self.wfile.write(("data: %s\n\n" % payload).encode("utf-8"))
                    self.wfile.flush()
                else:
                    time.sleep(0.5)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_static(self, name):
        fp = os.path.join(STATIC, name)
        if os.path.isfile(fp):
            ctype = "text/html; charset=utf-8" if name.endswith(".html") else \
                    "text/css; charset=utf-8" if name.endswith(".css") else \
                    "application/javascript; charset=utf-8"
            with open(fp, "rb") as f:
                self._send(200, f.read(), ctype)
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, *a):
        pass


def main():
    port = 9900
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("assistant running at http://localhost:%d" % port)
    srv.serve_forever()


if __name__ == "__main__":
    main()