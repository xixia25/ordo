import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path
data = tempfile.mkdtemp()
env = {**os.environ, "ORDO_DATA": data, "PORT": "18787"}
p = subprocess.Popen([sys.executable, "app/app.py"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
B = "http://localhost:18787"
def req(path, method="GET", body=None, tok=None, raw=None):
    r = urllib.request.Request(B+path, method=method,
        data=raw if raw is not None else (json.dumps(body).encode() if body is not None else None),
        headers={"Content-Type":"application/json", **({"Authorization":"Bearer "+tok} if tok else {})})
    try:
        with urllib.request.urlopen(r) as resp: return resp.status, resp.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
try:
    for _ in range(50):
        try:
            s,_ = req("/health"); break
        except Exception: time.sleep(0.2)
    log=[]
    def check(name, cond, extra=""):
        log.append(f"{'PASS' if cond else 'FAIL'} {name} {extra}"); assert cond, name
    s,b = req("/health"); check("health", s==200)
    s,b = req("/api/state"); check("state setup false", json.loads(b)["setup_done"]==False)
    s,b = req("/api/assets"); check("unauthorized blocked", s==401)
    s,b = req("/api/setup","POST",{"password":"testpass123"}); tok=json.loads(b)["token"]; check("setup", s==200)
    s,b = req("/api/login","POST",{"password":"wrong"}); check("wrong pw rejected", s==401)
    s,b = req("/api/assets","POST",{"name":"冰箱","category":"家电","purchase_date":"2025-01-15","price":3650,"warranty_months":36,"serial":"SN1"},tok)
    aid=json.loads(b)["id"]; check("add asset", s==200)
    s,b = req("/api/assets",tok=tok); a=json.loads(b)[0]
    check("warranty calc", a["warranty_until"]=="2028-01-15" and a["days_left"]>0, str(a))
    check("daily cost", a["daily_cost"]>0)
    s,b = req("/api/bills","POST",{"name":"宽带","category":"网络","amount":1200,"cycle":"yearly","next_due":"2027-01-01"},tok)
    bid=json.loads(b)["id"]; check("add bill", s==200)
    s,b = req("/api/bills",tok=tok); bd=json.loads(b)
    check("monthly equiv", bd["monthly_total"]==100.0 and bd["yearly_total"]==1200.0, str(bd))
    s,b = req(f"/api/bills/{bid}/paid","POST",{},tok); check("paid rolls forward", json.loads(b)["next_due"]>"2027-01-01")
    s,b = req(f"/api/upload?asset_id={aid}&filename=../../evil.pdf","POST",tok=tok,raw=b"%PDF-fake")
    check("upload traversal name sanitized", s==200 and json.loads(b)["filename"]=="evil.pdf", b.decode())
    s,b = req(f"/api/upload?asset_id={aid}&filename=x.exe","POST",tok=tok,raw=b"MZ")
    check("bad ext rejected", s==400)
    s,b = req("/api/export.json",tok=tok); check("export json", len(json.loads(b)["assets"])==1)
    s,b = req("/api/export.csv",tok=tok); check("export csv", "冰箱" in b.decode("utf-8-sig"))
    s,b = req("/api/import.json","POST",{"assets":[{"name":"电视","price":2000}],"bills":[]},tok)
    check("import json", json.loads(b)["assets"]==1)
    s,b = req("/api/settings","POST",{"webhook_url":"https://example.com/hook"},tok); check("settings", s==200)
    s,b = req("/api/upcoming",tok=tok); check("upcoming", s==200)
    s,b = req(f"/api/assets/{aid}","DELETE",tok=tok); check("delete asset", s==200)
    Path("tests/test-log.txt").write_text("\n".join(log)+"\nALL PASS\n", encoding="utf-8")
    print("\n".join(log)); print("ALL PASS, data dir:", data)
finally:
    p.terminate()
