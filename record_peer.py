import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3


def create_peer(port, path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS replies (id TEXT PRIMARY KEY, data TEXT, at TEXT)")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, value):
            encoded = json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self):
            if not self.path.startswith("/receipts/"):
                return self.reply(404, {"error": "无此访问入口"})
            with sqlite3.connect(path) as db:
                row = db.execute("SELECT data, at FROM replies WHERE id=?", (self.path[10:],)).fetchone()
            if not row:
                return self.reply(404, {"error": "未收到此意见"})
            self.reply(200, {"payload": json.loads(row[0]), "accepted_at": row[1]})

        def do_POST(self):
            if self.path != "/records":
                return self.reply(404, {"error": "无此访问入口"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 8192:
                    raise ValueError("输入长度无效")
                item = json.loads(self.rfile.read(length))
                if not isinstance(item["id"], str) or not item["id"]:
                    raise ValueError("编号无效")
                text = json.dumps(item["payload"], ensure_ascii=False, sort_keys=True)
            except (ValueError, TypeError, KeyError):
                return self.reply(400, {"error": "需要包含提交号和意见的 JSON"})
            with sqlite3.connect(path) as db:
                db.execute("INSERT OR IGNORE INTO replies VALUES(?,?,?)",
                           (item["id"], text, datetime.now(timezone.utc).isoformat()))
                incoming, at = db.execute("SELECT data, at FROM replies WHERE id=?", (item["id"],)).fetchone()
            if text != incoming:
                return self.reply(409, {"error": "提交号对应不同意见"})
            if self.headers.get("X-Lab-Reply") == "drop":
                self.close_connection = True
                return
            self.reply(200, {"payload": item["payload"], "accepted_at": at})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="车间记录端的本地联调入口")
    parser.add_argument("port", type=int)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    with create_peer(args.port, args.path) as peer:
        print(peer.server_port, flush=True)
        peer.serve_forever()
