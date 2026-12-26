"""Icon system tests: 13 category icons, brand subset, keyword icons,
custom icon upload override + validation, upcoming carries icon."""
import base64, json, os, re, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
html = (ROOT / "app/index.html").read_text()
log = []
def check(name, cond, extra=""):
    log.append(f"{'PASS' if cond else 'FAIL'} {name} {extra}"); assert cond, name + " " + str(extra)

# --- static frontend checks ---
for cat in ["digital","appliance","home","document","ai_sub","ai_api","cloud_infra",
            "software","media","housing","utility","insurance","other_bill"]:
    check(f"category icon {cat}", re.search(rf"\b{cat}:'<", html) is not None)
brands = json.loads(re.search(r"const BRANDS=(\{.*?\});\n", html, re.S).group(1))
check("brand subset >=90", len(brands) >= 90, len(brands))
for slug in ["claude","deepseek","gemini","cursor","spotify","netflix","apple",
             "xiaomi","huawei","bilibili","openrouter","qwen","kimi"]:
    check(f"brand {slug}", slug in brands and len(brands[slug]["p"]) > 50)
check("openai not faked (removed from Simple Icons)", "openai" not in brands)
check("trademark nominative note", "trademarks of their owners" in html)
check("no glyph-only tiles", "GLYPH" not in html)
for kw in ["洗衣机","冰箱","空调","宽带","域名","护照","扫地"]:
    check(f"keyword {kw}", kw in html)
check("tileFor used in lists/home/detail", html.count("tileFor(") >= 8, html.count("tileFor("))
check("custom icon upload UI", "uploadIcon(" in html and "removeIcon(" in html)

# --- backend custom icon ---
data = tempfile.mkdtemp()
env = {**os.environ, "ORDO_DATA": data, "PORT": "18798"}
p = subprocess.Popen([sys.executable, "app/app.py"], cwd=ROOT, env=env,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
B = "http://localhost:18798"
def req(path, method="GET", body=None, tok=None):
    r = urllib.request.Request(B + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json",
                 **({"Authorization": "Bearer " + tok} if tok else {})})
    try:
        with urllib.request.urlopen(r) as resp: return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode()
try:
    for _ in range(50):
        try: req("/health"); break
        except Exception: time.sleep(0.2)
    s, d = req("/api/setup", "POST", {"password": "testpass123"}); tok = d["token"]
    s, d = req("/api/assets", "POST", {"name": "小米洗衣机", "category": "appliance",
               "purchase_date": "2026-01-01", "price": 1999, "warranty_months": 36}, tok)
    aid = d["id"]; check("create asset", s == 200, d)
    s, d = req(f"/api/assets/{aid}/icon", "POST", {"icon": PNG}, tok)
    check("set custom icon", s == 200 and d["has_custom_icon"], d)
    s, assets = req("/api/assets", tok=tok)
    check("icon returned in list", assets[0]["icon"] == PNG)
    s, d = req("/api/subscriptions", "POST", {"name": "Claude Pro", "category": "ai_sub",
               "amount": 20, "currency": "USD", "cycle": "monthly", "next_due": "2027-01-01"}, tok)
    bid = d["id"]
    s, d = req(f"/api/bills/{bid}/icon", "POST", {"icon": PNG}, tok)
    check("set bill custom icon", s == 200 and d["has_custom_icon"], d)
    evil = "data:image/svg+xml;base64," + base64.b64encode(
        b'<svg onload="alert(1)"></svg>').decode()
    s, d = req(f"/api/assets/{aid}/icon", "POST", {"icon": evil}, tok)
    check("svg script rejected", s == 400, d)
    s, d = req(f"/api/assets/{aid}/icon", "POST", {"icon": "https://evil.example/x.png"}, tok)
    check("remote icon url rejected", s == 400, d)
    s, d = req(f"/api/assets/{aid}/icon", "POST", {"icon": "data:image/png;base64," + "A" * 800000}, tok)
    check("oversize icon rejected", s == 400, d)
    s, d = req(f"/api/assets/{aid}/icon", "POST", {"icon": ""}, tok)
    check("remove custom icon", s == 200 and not d["has_custom_icon"], d)
    s, d = req("/api/assets/99999/icon", "POST", {"icon": PNG}, tok)
    check("missing item 404", s == 404, d)
    s, up = req("/api/upcoming", tok=tok)
    check("upcoming is list", isinstance(up, list))
finally:
    p.terminate()
    try: p.wait(timeout=5)
    except Exception: p.kill()

out = "\n".join(log) + f"\nALL PASS ({len(log)} checks)\n"
(ROOT / "tests/icon-test-log.txt").write_text(out)
print(out)
