"""Mock-server tests for all reminder channels (domestic + international)."""
import json, os, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

hits = []
class Mock(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); raw = self.rfile.read(n)
        hits.append({"path": self.path, "headers": dict(self.headers), "body": raw.decode()})
        b = b'{"ok":true}'; self.send_response(200)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

mock = ThreadingHTTPServer(("127.0.0.1", 0), Mock)
threading.Thread(target=mock.serve_forever, daemon=True).start()
M = f"http://127.0.0.1:{mock.server_address[1]}"

data = tempfile.mkdtemp()
env = {**os.environ, "ORDO_DATA": data, "PORT": "18991"}
p = subprocess.Popen([sys.executable, "app/app.py"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
B = "http://localhost:18991"
def req(path, method="GET", body=None, tok=None):
    r = urllib.request.Request(B+path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"Authorization": "Bearer "+tok} if tok else {})})
    try:
        with urllib.request.urlopen(r) as resp: return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

log = []
def check(name, cond, extra=""):
    log.append(f"{'PASS' if cond else 'FAIL'} {name} {extra}"); assert cond, name + " " + extra

try:
    for _ in range(50):
        try: req("/health"); break
        except Exception: time.sleep(0.2)
    s, d = req("/api/setup", "POST", {"password": "testpass123"}); tok = d["token"]
    cases = [
        ("wecom", {"webhook_url": M+"/wecom"}, "/wecom", lambda h: json.loads(h["body"])["msgtype"] == "text"),
        ("dingtalk", {"webhook_url": M+"/ding"}, "/ding", lambda h: "content" in json.loads(h["body"])["text"]),
        ("feishu", {"webhook_url": M+"/feishu"}, "/feishu", lambda h: json.loads(h["body"])["msg_type"] == "text"),
        ("bark", {"webhook_url": M+"/bark"}, "/bark", lambda h: "body" in json.loads(h["body"])),
        ("telegram", {"bot_token": "TESTTOKEN", "chat_id": "42", "api_base": M}, "/botTESTTOKEN/sendMessage",
         lambda h: json.loads(h["body"])["chat_id"] == "42"),
        ("discord", {"webhook_url": M+"/discord"}, "/discord", lambda h: "content" in json.loads(h["body"])),
        ("slack", {"webhook_url": M+"/slack"}, "/slack", lambda h: "text" in json.loads(h["body"])),
        ("ntfy", {"server": M, "topic": "ordo-test", "token": "tk"}, "/ordo-test",
         lambda h: h["headers"].get("Authorization") == "Bearer tk" and "Ordo" in h["body"]),
        ("gotify", {"server": M, "token": "gtok"}, "/message?token=gtok",
         lambda h: json.loads(h["body"])["priority"] == 5),
        ("pushover", {"api_token": "at", "user_key": "uk", "api_base": M}, "/1/messages.json",
         lambda h: urllib.parse.parse_qs(h["body"])["user"] == ["uk"]),
    ]
    for channel, cfg, path, verify in cases:
        before = len(hits)
        s, d = req("/api/remind/test", "POST", {"channel": channel, "config": cfg}, tok)
        check(f"channel {channel}", s == 200 and d.get("ok") and len(hits) == before+1
              and hits[-1]["path"] == path and verify(hits[-1]), f"{s} {d} {hits[-1] if hits else ''}")
    s, d = req("/api/remind/test", "POST", {"channel": "nope", "config": {}}, tok)
    check("unknown channel rejected", s == 400)
    s, d = req("/api/settings", "POST", {"channels": {"ntfy": {"server": M, "topic": "saved", "enabled": True}}}, tok)
    check("save channels", s == 200)
    s, d = req("/api/settings", tok=tok)
    check("settings exposes channels", d["channels"]["ntfy"]["topic"] == "saved" and "telegram" in d["channel_list"])
    Path("tests/channel-test-log.txt").write_text("\n".join(log)+"\nALL PASS\n", encoding="utf-8")
    print("\n".join(log)); print("ALL PASS")
finally:
    p.terminate(); mock.shutdown()
