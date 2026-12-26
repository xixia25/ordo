"""Category system tests: 3 domains / 13 categories, subscription dual mode,
quota adjust, bill fields, legacy migration compatibility."""
import json, os, sqlite3, subprocess, sys, tempfile, time, urllib.request, urllib.error
from datetime import date, timedelta
from pathlib import Path

# --- Seed a LEGACY (pre-v4) database to verify migration ---
data = tempfile.mkdtemp()
legacy = sqlite3.connect(Path(data) / "ordo.db")
legacy.executescript("""
CREATE TABLE settings(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE assets(id INTEGER PRIMARY KEY, name TEXT, category TEXT, purchase_date TEXT,
  price REAL DEFAULT 0, warranty_months INTEGER DEFAULT 0, serial TEXT, note TEXT, created TEXT);
CREATE TABLE bills(id INTEGER PRIMARY KEY, name TEXT, category TEXT, amount REAL DEFAULT 0,
  cycle TEXT DEFAULT 'monthly', next_due TEXT, note TEXT, created TEXT);
CREATE TABLE attachments(id INTEGER PRIMARY KEY, asset_id INTEGER, filename TEXT, stored TEXT,
  size INTEGER, created TEXT);
INSERT INTO assets(name,category,purchase_date,price,warranty_months) VALUES('旧冰箱','家电','2025-01-15',3650,36);
INSERT INTO assets(name,category,purchase_date,price,warranty_months) VALUES('旧手机','数码','2026-01-01',5999,12);
INSERT INTO bills(name,category,amount,cycle,next_due) VALUES('旧宽带','网络',1200,'yearly','2027-01-01');
INSERT INTO bills(name,category,amount,cycle,next_due) VALUES('旧会员','订阅',15,'monthly','2027-01-05');
""")
legacy.commit(); legacy.close()

env = {**os.environ, "ORDO_DATA": data, "PORT": "18799"}
p = subprocess.Popen([sys.executable, "app/app.py"], env=env,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
B = "http://localhost:18799"
def req(path, method="GET", body=None, tok=None):
    r = urllib.request.Request(B + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json",
                 **({"Authorization": "Bearer " + tok} if tok else {})})
    try:
        with urllib.request.urlopen(r) as resp: return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

log = []
def check(name, cond, extra=""):
    log.append(f"{'PASS' if cond else 'FAIL'} {name} {extra}"); assert cond, name + " " + str(extra)

try:
    for _ in range(50):
        try: req("/health"); break
        except Exception: time.sleep(0.2)
    s, d = req("/api/setup", "POST", {"password": "testpass123"}); tok = d["token"]

    # 13 categories / 3 domains
    s, d = req("/api/categories", tok=tok)
    check("categories total 13", d["total"] == 13, d)
    check("asset 4 cats", [c["id"] for c in d["domains"]["asset"]] ==
          ["digital", "appliance", "home", "document"])
    check("subscription 5 cats", [c["id"] for c in d["domains"]["subscription"]] ==
          ["ai_sub", "ai_api", "cloud_infra", "software", "media"])
    check("bill 4 cats", [c["id"] for c in d["domains"]["bill"]] ==
          ["housing", "utility", "insurance", "other_bill"])

    # Legacy migration
    s, assets = req("/api/assets", tok=tok)
    by_name = {a["name"]: a for a in assets}
    check("legacy appliance migrated", by_name["旧冰箱"]["category"] == "appliance"
          and by_name["旧冰箱"]["domain"] == "asset" and by_name["旧冰箱"]["currency"] == "CNY")
    check("legacy digital migrated", by_name["旧手机"]["category"] == "digital")
    s, d = req("/api/bills", tok=tok)
    bb = {b["name"]: b for b in d["bills"]}
    check("legacy utility bill migrated", bb["旧宽带"]["category"] == "utility"
          and bb["旧宽带"]["domain"] == "bill" and bb["旧宽带"]["mode"] == "recurring")
    check("legacy subscription inferred", bb["旧会员"]["category"] == "software"
          and bb["旧会员"]["domain"] == "subscription")

    soon = (date.today() + timedelta(days=5)).isoformat()
    # Create one of each remaining category
    for cat in ["home", "document"]:
        s, d = req("/api/assets", "POST", {"name": cat, "category": cat, "price": 100,
                   "purchase_date": "2026-01-01", "warranty_months": 12}, tok)
        check(f"create asset {cat}", s == 200, d)
    for cat in ["ai_sub", "cloud_infra", "media"]:
        s, d = req("/api/subscriptions", "POST", {"name": cat, "category": cat, "amount": 20,
                   "cycle": "monthly", "next_due": soon, "currency": "USD"}, tok)
        check(f"create subscription {cat}", s == 200 and d["domain"] == "subscription", d)
    for cat in ["housing", "insurance", "other_bill"]:
        s, d = req("/api/bills", "POST", {"name": cat, "category": cat, "amount": 300,
                   "cycle": "monthly", "next_due": soon, "due_day": 5, "auto_pay": True,
                   "amount_type": "variable" if cat == "other_bill" else "fixed"}, tok)
        check(f"create bill {cat}", s == 200 and d["domain"] == "bill", d)

    # AI API prepaid quota mode
    s, d = req("/api/subscriptions", "POST",
               {"name": "OpenAI API", "category": "ai_api", "mode": "prepaid", "amount": 100,
                "currency": "USD", "quota_total": 1000000, "quota_used": 200000,
                "quota_unit": "tokens", "low_threshold": 100000, "reset_day": 1}, tok)
    aid = d["id"]; check("create ai_api prepaid", s == 200, d)
    s, d = req("/api/subscriptions", tok=tok)
    api = [b for b in d["subscriptions"] if b["id"] == aid][0]
    check("quota remaining/pct", api["quota_remaining"] == 800000 and api["quota_pct"] == 80.0, api)
    check("prepaid excluded from monthly", api["monthly_equiv"] == 0.0)
    # quick +/- adjust
    s, d = req(f"/api/subscriptions/{aid}/quota", "POST", {"delta": 750000}, tok)
    check("quota consume", d["quota_used"] == 950000 and d["quota_low"] is True, d)
    s, d = req(f"/api/subscriptions/{aid}/quota", "POST", {"delta": -500000}, tok)
    check("quota refund", d["quota_used"] == 450000 and d["quota_low"] is False, d)
    s, d = req(f"/api/subscriptions/{aid}/quota", "POST", {"topup": 1000000}, tok)
    check("quota topup", d["quota_total"] == 2000000, d)
    s, d = req(f"/api/subscriptions/{aid}/quota", "POST", {"delta": 99999999}, tok)
    check("quota clamps at total", d["quota_used"] == 2000000, d)
    req(f"/api/subscriptions/{aid}/quota", "POST", {"used": 1950000}, tok)

    # Recurring AI membership with quota reset on paid
    s, d = req("/api/subscriptions", "POST",
               {"name": "ChatGPT Plus", "category": "ai_sub", "mode": "recurring", "amount": 20,
                "currency": "USD", "cycle": "monthly", "next_due": soon,
                "quota_total": 100, "quota_used": 80, "quota_unit": "次", "reset_day": 1}, tok)
    rid = d["id"]; check("create ai_sub recurring quota", s == 200, d)
    s, d = req(f"/api/subscriptions/{rid}/paid", "POST", {}, tok)
    check("paid rolls + records", d["next_due"] > soon and d["last_paid"] == date.today().isoformat(), d)
    s, d = req("/api/subscriptions", tok=tok)
    rec = [b for b in d["subscriptions"] if b["id"] == rid][0]
    check("quota reset on renewal", rec["quota_used"] == 0 and rec["paid_period"] ==
          date.today().strftime("%Y-%m"), rec)

    # Bill fields round-trip
    s, d = req("/api/bills?domain=bill", tok=tok)
    housing = [b for b in d["bills"] if b["category"] == "housing"][0]
    check("bill fields", housing["due_day"] == 5 and housing["auto_pay"] is True
          and housing["amount_type"] == "fixed", housing)

    # Invalid category / cross-domain rejected
    s, d = req("/api/assets", "POST", {"name": "x", "category": "ai_api"}, tok)
    check("cross-domain category rejected", s == 400, d)
    s, d = req("/api/subscriptions", "POST", {"name": "x", "category": "nope"}, tok)
    check("unknown category rejected", s == 400, d)
    s, d = req("/api/subscriptions", "POST", {"name": "x", "category": "media", "mode": "weird"}, tok)
    check("invalid mode rejected", s == 400, d)

    # Unified items + upcoming feed mixes domains, includes quota_low
    s, d = req("/api/items", tok=tok)
    domains = {i["domain"] for i in d["items"]}
    check("items cover 3 domains", domains == {"asset", "subscription", "bill"}, domains)
    s, up = req("/api/upcoming", tok=tok)
    types = {u["type"] for u in up}
    check("upcoming has quota_low", "quota_low" in types, types)
    check("upcoming mixes renewal+bill", {"renewal", "bill"} <= types, types)

    # Export/import round-trip keeps new fields, no double-import of subscriptions
    s, exp = req("/api/export.json", tok=tok)
    check("export has subscriptions", len(exp["subscriptions"]) >= 5)
    before = len(exp["bills"])
    s, d = req("/api/import.json", "POST", exp, tok)
    s, exp2 = req("/api/export.json", tok=tok)
    check("import no subscription duplication", len(exp2["bills"]) == before * 2,
          f"{before} -> {len(exp2['bills'])}")

    Path("tests/category-test-log.txt").write_text("\n".join(log) + "\nALL PASS\n", encoding="utf-8")
    print("\n".join(log)); print(f"ALL PASS ({len(log)} checks)")
finally:
    p.terminate()
