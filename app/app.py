#!/usr/bin/env python3
"""物序 - household assets, warranty cards & recurring bills manager.
Zero-dependency: Python 3.10+ standard library + SQLite. No telemetry.
Data dir: $ORDO_DATA or /app/data (fallback ./data).
"""
import csv, hashlib, hmac, io, json, os, re, secrets, smtplib, sqlite3, threading, time
import urllib.request, urllib.parse
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

DATA = Path(os.environ.get("ORDO_DATA", "/app/data" if Path("/app").exists() else "./data"))
PORT = int(os.environ.get("PORT", "8787"))
UPLOAD_DIR = DATA / "uploads"
MAX_UPLOAD = 20 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".txt"}
SESSIONS = {}

# --- Category system: 3 domains, 13 categories (CATEGORIES.md) ---
CATEGORIES = {
    "asset": ["digital", "appliance", "home", "document"],
    "subscription": ["ai_sub", "ai_api", "cloud_infra", "software", "media"],
    "bill": ["housing", "utility", "insurance", "other_bill"],
}
CATEGORY_LABELS = {
    "digital": ("数码电子", "Digital"), "appliance": ("家用电器", "Appliances"),
    "home": ("家居出行", "Home & Travel"), "document": ("证照凭证", "Documents"),
    "ai_sub": ("AI 会员", "AI Memberships"), "ai_api": ("AI API / Token", "AI API / Tokens"),
    "cloud_infra": ("云服务域名", "Cloud & Domains"), "software": ("效率软件", "Software"),
    "media": ("影音内容", "Media"), "housing": ("居住物业", "Housing"),
    "utility": ("水电宽带", "Utilities"), "insurance": ("保险金融", "Insurance & Finance"),
    "other_bill": ("其他固定", "Other Bills"),
}
DOMAIN_OF = {cat: dom for dom, cats in CATEGORIES.items() for cat in cats}
# Legacy free-text categories (pre-v4) -> new category ids
LEGACY_CATEGORY = {
    "数码": "digital", "家电": "appliance", "家具": "home", "出行": "home", "家居": "home",
    "证照": "document", "证件": "document", "订阅": "software", "软件": "software",
    "网络": "utility", "宽带": "utility", "水电": "utility", "物业": "housing", "房租": "housing",
    "保险": "insurance", "其他": "other_bill", "": None,
}
def normalize_category(category, domain=None, default=None):
    """Map legacy/blank category to a valid id; return None if unknown."""
    cat = LEGACY_CATEGORY.get(category, category) if isinstance(category, str) else category
    if cat in DOMAIN_OF:
        if domain and DOMAIN_OF[cat] != domain:
            return None
        return cat
    return default

_ASSET_COLS = {"domain": "TEXT DEFAULT 'asset'", "currency": "TEXT DEFAULT 'CNY'",
               "status": "TEXT DEFAULT 'active'", "notes": "TEXT DEFAULT ''",
               "icon": "TEXT DEFAULT ''"}  # custom icon data URL override (empty = auto-match)
_BILL_COLS = {"domain": "TEXT DEFAULT 'bill'", "currency": "TEXT DEFAULT 'CNY'",
              "status": "TEXT DEFAULT 'active'", "notes": "TEXT DEFAULT ''",
              "mode": "TEXT DEFAULT 'recurring'",  # recurring | prepaid
              "quota_total": "REAL DEFAULT 0", "quota_used": "REAL DEFAULT 0",
              "quota_unit": "TEXT DEFAULT ''", "low_threshold": "REAL DEFAULT 0",
              "reset_day": "INTEGER DEFAULT 0",
              "amount_type": "TEXT DEFAULT 'fixed'",  # fixed | variable
              "due_day": "INTEGER DEFAULT 0", "auto_pay": "INTEGER DEFAULT 0",
              "last_paid": "TEXT DEFAULT ''", "paid_period": "TEXT DEFAULT ''",
              "icon": "TEXT DEFAULT ''"}

def _migrate(c):
    for table, cols in (("assets", _ASSET_COLS), ("bills", _BILL_COLS)):
        have = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
        for col, decl in cols.items():
            if col not in have:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    # Normalize legacy rows once (flag in settings): category ids, domain, notes.
    try:
        done = c.execute("SELECT v FROM settings WHERE k='schema_v4'").fetchone()
    except sqlite3.Error:
        done = None
    if done:
        c.commit(); return
    for r in c.execute("SELECT id, category, domain, note, notes FROM assets").fetchall():
        cat = normalize_category(r["category"], "asset", "home")
        c.execute("UPDATE assets SET category=?, domain='asset', currency=COALESCE(NULLIF(currency,''),'CNY'),"
                  " status=COALESCE(NULLIF(status,''),'active'), notes=COALESCE(NULLIF(notes,''),?) WHERE id=?",
                  (cat, r["note"] or "", r["id"]))
    for r in c.execute("SELECT id, category, domain, note, notes FROM bills").fetchall():
        cat = normalize_category(r["category"])
        if cat is None:  # unknown legacy label: keep as other_bill unless domain says subscription
            cat = "software" if r["domain"] == "subscription" else "other_bill"
        dom = DOMAIN_OF[cat]
        c.execute("UPDATE bills SET category=?, domain=?, currency=COALESCE(NULLIF(currency,''),'CNY'),"
                  " status=COALESCE(NULLIF(status,''),'active'), notes=COALESCE(NULLIF(notes,''),?),"
                  " mode=COALESCE(NULLIF(mode,''),'recurring') WHERE id=?",
                  (cat, dom, r["note"] or "", r["id"]))
    c.execute("INSERT INTO settings(k,v) VALUES('schema_v4','1') ON CONFLICT(k) DO UPDATE SET v='1'")
    c.commit()

def db():
    DATA.mkdir(parents=True, exist_ok=True); UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DATA / "ordo.db"); c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS assets(id INTEGER PRIMARY KEY, name TEXT, category TEXT,
      purchase_date TEXT, price REAL DEFAULT 0, warranty_months INTEGER DEFAULT 0,
      serial TEXT, note TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS bills(id INTEGER PRIMARY KEY, name TEXT, category TEXT,
      amount REAL DEFAULT 0, cycle TEXT DEFAULT 'monthly', next_due TEXT, note TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS attachments(id INTEGER PRIMARY KEY, asset_id INTEGER,
      filename TEXT, stored TEXT, size INTEGER, created TEXT);
    CREATE TABLE IF NOT EXISTS custom_categories(id INTEGER PRIMARY KEY, name TEXT,
      icon TEXT DEFAULT 'spark', color TEXT DEFAULT 'slate', sort INTEGER DEFAULT 0, created TEXT);
    CREATE TABLE IF NOT EXISTS routines(id INTEGER PRIMARY KEY, name TEXT, category_id INTEGER,
      icon TEXT DEFAULT 'spark', color TEXT DEFAULT 'slate',
      recurrence TEXT DEFAULT 'after_completion', interval_value INTEGER DEFAULT 7,
      interval_unit TEXT DEFAULT 'day', next_due TEXT, advance_days INTEGER DEFAULT 1,
      snooze_until TEXT DEFAULT '', status TEXT DEFAULT 'active', linked_asset_id INTEGER,
      notes TEXT DEFAULT '', template_id TEXT DEFAULT '', last_done TEXT DEFAULT '', created TEXT);
    CREATE TABLE IF NOT EXISTS routine_logs(id INTEGER PRIMARY KEY, routine_id INTEGER,
      done_date TEXT, note TEXT DEFAULT '', cost REAL DEFAULT 0, created TEXT);
    """)
    _migrate(c)
    return c

def setting(c, k, default=None):
    r = c.execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
    return r["v"] if r else default

def set_setting(c, k, v):
    c.execute("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v)); c.commit()

def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()
    return salt, h

def add_months(d, m):
    y = d.year + (d.month - 1 + m) // 12; mo = (d.month - 1 + m) % 12 + 1
    import calendar; day = min(d.day, calendar.monthrange(y, mo)[1])
    return date(y, mo, day)

def asset_view(r):
    d = dict(r); today = date.today()
    try: pd = date.fromisoformat(d["purchase_date"]) if d["purchase_date"] else None
    except ValueError: pd = None
    if pd:
        exp = add_months(pd, int(d["warranty_months"] or 0))
        d["warranty_until"] = exp.isoformat(); d["days_left"] = (exp - today).days
        used = max((today - pd).days, 1)
        d["daily_cost"] = round((d["price"] or 0) / used, 2)
    else:
        d["warranty_until"] = None; d["days_left"] = None; d["daily_cost"] = None
    return d

def bill_view(r):
    d = dict(r); today = date.today()
    d.setdefault("domain", DOMAIN_OF.get(d.get("category"), "bill"))
    d.setdefault("mode", "recurring")
    try: nd = date.fromisoformat(d["next_due"]) if d["next_due"] else None
    except ValueError: nd = None
    d["days_left"] = (nd - today).days if nd else None
    amt = d["amount"] or 0
    # Prepaid quota packs are not a monthly commitment.
    d["monthly_equiv"] = 0.0 if d.get("mode") == "prepaid" else round(
        amt if d["cycle"] == "monthly" else amt / 12 if d["cycle"] == "yearly" else amt * 52 / 12, 2)
    total, used = d.get("quota_total") or 0, d.get("quota_used") or 0
    d["quota_remaining"] = round(total - used, 4) if total else None
    d["quota_pct"] = round(max(0.0, min(100.0, (total - used) / total * 100)), 1) if total else None
    d["quota_low"] = bool(total and (total - used) <= (d.get("low_threshold") or 0))
    d["auto_pay"] = bool(d.get("auto_pay"))
    return d

def upcoming(c, days=30):
    """Unified feed: warranty expiry, renewals, bills, low quota, quota resets."""
    items = []; today = date.today()
    for r in c.execute("SELECT * FROM assets WHERE COALESCE(status,'active')='active'"):
        v = asset_view(r)
        if v["days_left"] is not None and -30 <= v["days_left"] <= days:
            items.append({"type": "warranty", "domain": "asset", "category": v["category"],
                          "id": v["id"], "name": v["name"], "icon": v.get("icon", ""), "date": v["warranty_until"],
                          "days_left": v["days_left"]})
    for r in c.execute("SELECT * FROM bills WHERE COALESCE(status,'active')='active'"):
        v = bill_view(r)
        if v["quota_low"]:
            items.append({"type": "quota_low", "domain": v["domain"], "category": v["category"],
                          "id": v["id"], "name": v["name"], "icon": v.get("icon", ""), "date": today.isoformat(), "days_left": 0,
                          "quota_remaining": v["quota_remaining"], "quota_unit": v.get("quota_unit", "")})
        if v["days_left"] is not None and -30 <= v["days_left"] <= days:
            items.append({"type": "renewal" if v["domain"] == "subscription" else "bill",
                          "domain": v["domain"], "category": v["category"], "id": v["id"],
                          "name": v["name"], "date": v["next_due"], "days_left": v["days_left"],
                          "amount": v["amount"], "currency": v.get("currency", "CNY")})
        rd = v.get("reset_day") or 0
        if rd and v.get("quota_total"):
            import calendar
            y, m = today.year, today.month
            cand = date(y, m, min(rd, calendar.monthrange(y, m)[1]))
            if cand < today:
                cand = add_months(cand, 1)
                cand = date(cand.year, cand.month, min(rd, calendar.monthrange(cand.year, cand.month)[1]))
            if (cand - today).days <= days:
                items.append({"type": "quota_reset", "domain": v["domain"], "category": v["category"],
                              "id": v["id"], "name": v["name"], "date": cand.isoformat(),
                              "days_left": (cand - today).days})
    for r in c.execute("SELECT r.*, cc.name AS category_name FROM routines r "
                       "LEFT JOIN custom_categories cc ON cc.id=r.category_id "
                       "WHERE COALESCE(r.status,'active')='active'"):
        v = routine_view(r)
        if v["days_left"] is not None and -30 <= v["days_left"] <= days:
            items.append({"type": "routine", "domain": "routine", "category": v["category"],
                          "id": v["id"], "name": v["name"], "icon": "", "icon_name": v["icon_name"],
                          "color": v["color"], "date": v["effective_due"],
                          "days_left": v["days_left"], "advance_days": v["advance_days"],
                          "recurrence": v["recurrence"]})
    return sorted(items, key=lambda x: x["days_left"])


ICON_RE = re.compile(r"^data:image/(png|jpeg|webp|gif|svg\+xml);base64,([A-Za-z0-9+/=\s]+)$")
def validate_icon(icon):
    """Custom icon override: small data URL only; SVG must be script-free."""
    if not icon:
        return ""
    if not isinstance(icon, str) or len(icon) > 700_000:
        raise ValueError("icon too large (max ~512KB)")
    m = ICON_RE.match(icon.strip())
    if not m:
        raise ValueError("icon must be a png/jpeg/webp/gif/svg data URL")
    if m.group(1) == "svg+xml":
        import base64
        try:
            raw = base64.b64decode(m.group(2)).decode("utf-8", "ignore").lower()
        except Exception:
            raise ValueError("invalid svg icon")
        if "<svg" not in raw or any(x in raw for x in ("<script", "javascript:", "onload=", "onerror=", "onclick=", "<foreignobject")):
            raise ValueError("svg icon contains forbidden content")
    return icon.strip()

def create_asset(c, d):
    cat = normalize_category(d.get("category"), "asset")
    if cat is None:
        raise ValueError(f"invalid asset category: {d.get('category')}")
    cur = c.execute(
        "INSERT INTO assets(name,category,purchase_date,price,warranty_months,serial,note,created,"
        "domain,currency,status,notes,icon) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (d.get("name", ""), cat, d.get("purchase_date", ""), float(d.get("price") or 0),
         int(d.get("warranty_months") or 0), d.get("serial", ""), d.get("note", d.get("notes", "")),
         datetime.now().isoformat(), "asset", d.get("currency", "CNY"),
         d.get("status", "active"), d.get("notes", d.get("note", "")), validate_icon(d.get("icon", ""))))
    c.commit(); return cur.lastrowid

def create_bill(c, d, domain=None):
    cat = normalize_category(d.get("category"), domain)
    if cat is None and d.get("category"):
        raise ValueError(f"invalid category: {d.get('category')}")
    if cat is None:
        cat = "software" if domain == "subscription" else "other_bill"
    dom = DOMAIN_OF[cat]
    mode = d.get("mode", "recurring")
    if mode not in ("recurring", "prepaid"):
        raise ValueError(f"invalid mode: {mode}")
    if dom == "bill":
        mode = "recurring"
    amount_type = d.get("amount_type", "fixed")
    if amount_type not in ("fixed", "variable"):
        raise ValueError(f"invalid amount_type: {amount_type}")
    cur = c.execute(
        "INSERT INTO bills(name,category,amount,cycle,next_due,note,created,domain,currency,status,notes,"
        "mode,quota_total,quota_used,quota_unit,low_threshold,reset_day,amount_type,due_day,auto_pay,"
        "last_paid,paid_period,icon) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (d.get("name", ""), cat, float(d.get("amount") or 0), d.get("cycle", "monthly"),
         d.get("next_due", ""), d.get("note", d.get("notes", "")), datetime.now().isoformat(), dom,
         d.get("currency", "CNY"), d.get("status", "active"), d.get("notes", d.get("note", "")), mode,
         float(d.get("quota_total") or 0), float(d.get("quota_used") or 0), d.get("quota_unit", ""),
         float(d.get("low_threshold") or 0), int(d.get("reset_day") or 0), amount_type,
         int(d.get("due_day") or 0), 1 if d.get("auto_pay") else 0,
         d.get("last_paid", ""), d.get("paid_period", ""), validate_icon(d.get("icon", ""))))
    c.commit(); return cur.lastrowid

# --- Routines: custom daily reminders (ROUTINE.md) ---
ROUTINE_ICONS = ["ac", "ac_filter", "ai_api", "ai_sub", "airplane", "alarm", "anatomical_heart", "apple", "appliance", "bank", "barber", "basket", "bathtub", "battery", "beach", "bed", "beer", "bell", "bike", "bird", "birthday", "bolt", "bone", "book", "bouquet", "bug", "building", "bus", "cactus", "cake", "calendar", "camera", "camera_flash", "car", "car_oncoming", "cart", "cat", "chair", "chat", "clipboard", "cloud", "cloud_infra", "coffee", "coffee_machine", "contract", "credit_card", "digital", "disk", "dishwasher", "document", "dog", "drop", "dryer", "edu", "extinguisher", "eye", "eyes", "film", "filter", "fish", "flame", "floppy", "flower", "fridge", "gamepad", "gear", "gift", "glasses", "globe", "grid", "gym", "handbag", "headphones", "heart", "heater", "herb", "home", "hospital", "house", "housing", "idcard", "insurance", "key", "keyboard", "lamp", "laptop", "life_buoy", "lock_key", "lotion", "low_battery", "luggage", "magnifier", "media", "microbe", "money", "microwave", "monitor", "moon", "mountain", "mouse", "music", "nail", "open_book", "other_bill", "oven", "paper_roll", "party", "passport", "passport_control", "paw", "phone", "pill", "plant", "printer", "purifier", "rabbit", "rainbow", "range_hood", "razor", "receipt", "robot", "robot_vacuum", "router", "scissors", "scroll", "seedling", "server", "shield", "ship", "shoe", "snowflake", "soap", "sofa", "software", "spark", "star", "stethoscope", "sun", "syringe", "tablet", "tea", "telephone", "tent", "thermometer", "ticket", "token", "toolbox", "tooth", "toothbrush", "train", "tree", "tshirt", "turtle", "tv", "two_hearts", "umbrella_rain", "utility", "vacuum", "washer", "watch", "water_heater", "water_purifier", "wifi", "wind", "window", "wrench"]  # keys -> frontend colour icons (Fluent Emoji MIT + self-drawn appliances)
ROUTINE_COLORS = ["slate","blue","green","amber","rose","violet","teal","orange"]
ROUTINE_DOMAINS = [("pet","宠物","Pets"),("health","健康","Health"),("vehicle","车辆","Vehicle"),
 ("home_maint","房屋维护","Home maintenance"),("documents","证件","Documents"),
 ("plants","绿植","Plants"),("social","人情往来","Social"),("work","工作","Work"),
 ("consumables","消耗品","Consumables"),("misc","杂项","Misc")]
# (id, domain, name_zh, name_en, icon, color, recurrence, interval_value, interval_unit, advance_days)
_T = [
 ("pet_bath","pet","给宠物洗澡","Bathe pet","bathtub","teal","after_completion",14,"day",1),
 ("pet_deworm_in","pet","宠物体内驱虫","Pet internal deworming","microbe","green","after_completion",3,"month",3),
 ("pet_deworm_out","pet","宠物体外驱虫","Pet external deworming","bug","green","after_completion",1,"month",3),
 ("pet_vaccine","pet","宠物疫苗","Pet vaccination","syringe","rose","fixed",1,"year",14),
 ("pet_nails","pet","给宠物剪指甲","Trim pet nails","nail","amber","after_completion",3,"week",1),
 ("pet_litter","pet","换猫砂/清理宠物厕所","Change litter / clean pet toilet","cat","slate","after_completion",7,"day",0),
 ("pet_vet","pet","宠物体检","Pet vet checkup","stethoscope","rose","after_completion",1,"year",14),
 ("pet_food","pet","宠物粮库存检查","Check pet food stock","bone","orange","after_completion",1,"month",3),
 ("health_physical","health","年度体检","Annual physical","hospital","rose","after_completion",1,"year",30),
 ("health_dental","health","洗牙","Dental cleaning","tooth","blue","after_completion",6,"month",14),
 ("health_eye","health","眼科/验光检查","Eye exam","eye","violet","after_completion",1,"year",14),
 ("health_medicine","health","常备药补货/查过期","Restock medicine / check expiry","pill","green","after_completion",3,"month",7),
 ("health_flu","health","流感疫苗","Flu shot","thermometer","blue","fixed",1,"year",14),
 ("health_bp","health","量血压记录","Blood pressure check","anatomical_heart","rose","after_completion",7,"day",0),
 ("health_skin","health","皮肤/痣检查","Skin check","magnifier","amber","after_completion",1,"year",14),
 ("health_glasses","health","眼镜保养/换镜片","Glasses service","glasses","slate","after_completion",1,"year",14),
 ("veh_service","vehicle","车辆保养","Car service","toolbox","slate","after_completion",6,"month",14),
 ("veh_inspection","vehicle","车辆年检","Vehicle inspection","car","blue","fixed",1,"year",30),
 ("veh_tires","vehicle","轮胎换位/查胎压","Tire rotation / pressure","life_buoy","amber","after_completion",6,"month",7),
 ("veh_wash","vehicle","洗车","Car wash","soap","blue","after_completion",2,"week",0),
 ("veh_battery","vehicle","电瓶检测","Car battery check","battery","orange","after_completion",6,"month",7),
 ("veh_wiper","vehicle","换雨刮/玻璃水","Wipers / washer fluid","umbrella_rain","teal","after_completion",1,"year",7),
 ("veh_ac_filter","vehicle","换空调滤芯","Cabin air filter","ac_filter","green","after_completion",1,"year",7),
 ("home_water_filter","home_maint","换净水器滤芯","Water filter cartridge","water_purifier","blue","after_completion",3,"month",7),
 ("home_ac_clean","home_maint","清洗空调","Clean air conditioner","ac","teal","after_completion",6,"month",7),
 ("home_hood","home_maint","清洗油烟机","Clean range hood","range_hood","orange","after_completion",3,"month",3),
 ("home_washer_clean","home_maint","洗衣机筒自洁","Washer drum clean","washer","blue","after_completion",2,"month",1),
 ("home_fridge","home_maint","冰箱除霜/清理","Defrost / clean fridge","fridge","teal","after_completion",6,"month",3),
 ("home_smoke","home_maint","烟雾报警器查电池","Smoke alarm battery","extinguisher","rose","after_completion",1,"year",7),
 ("home_robot","home_maint","扫地机清尘盒/换滤网","Robot vacuum dustbin/filter","robot","slate","after_completion",7,"day",0),
 ("home_curtain","home_maint","洗窗帘","Wash curtains","window","violet","after_completion",6,"month",3),
 ("home_mattress","home_maint","床垫翻面/除螨","Flip mattress / mite clean","bed","amber","after_completion",3,"month",3),
 ("doc_passport","documents","护照到期","Passport expiry","passport_control","blue","once",0,"day",180),
 ("doc_license","documents","驾驶证到期/换证","Driving licence expiry","car_oncoming","blue","once",0,"day",90),
 ("doc_id","documents","身份证到期","ID card expiry","idcard","slate","once",0,"day",90),
 ("doc_visa","documents","签证到期","Visa expiry","airplane","violet","once",0,"day",60),
 ("doc_contract","documents","合同/租约续签","Contract / lease renewal","scroll","amber","once",0,"day",30),
 ("doc_card","documents","会员卡/储值卡到期","Membership card expiry","credit_card","orange","once",0,"day",14),
 ("plant_water","plants","给绿植浇水","Water plants","drop","green","after_completion",3,"day",0),
 ("plant_succulent","plants","多肉浇水","Water succulents","cactus","teal","after_completion",2,"week",0),
 ("plant_fertilize","plants","绿植施肥","Fertilize plants","seedling","green","after_completion",1,"month",1),
 ("plant_repot","plants","换盆换土","Repot plants","plant","amber","after_completion",1,"year",14),
 ("plant_prune","plants","修剪枝叶","Prune plants","herb","green","after_completion",3,"month",3),
 ("social_birthday","social","生日提醒","Birthday","birthday","rose","fixed",1,"year",7),
 ("social_anniversary","social","纪念日","Anniversary","two_hearts","rose","fixed",1,"year",7),
 ("social_parents","social","给爸妈打电话","Call parents","telephone","amber","after_completion",7,"day",0),
 ("social_gift","social","准备礼物","Prepare a gift","gift","violet","once",0,"day",7),
 ("social_reunion","social","朋友聚会/联络","Catch up with friends","party","teal","after_completion",3,"month",7),
 ("social_thanks","social","回礼/致谢","Thank-you / return gift","bouquet","orange","once",0,"day",3),
 ("work_backup","work","重要文件备份","Back up important files","floppy","blue","after_completion",7,"day",0),
 ("work_password","work","更换重要密码","Rotate important passwords","lock_key","slate","after_completion",3,"month",3),
 ("work_disk","work","清理磁盘/整理文件","Disk cleanup","disk","slate","after_completion",1,"month",1),
 ("work_update","work","系统与软件更新","System & software updates","gear","blue","after_completion",2,"week",0),
 ("work_cert","work","证书/域名到期检查","Certificate / domain check","globe","violet","after_completion",1,"month",7),
 ("work_expense","work","报销/发票整理","Expenses / invoices","receipt","amber","after_completion",1,"month",3),
 ("work_review","work","周复盘","Weekly review","clipboard","teal","fixed",7,"day",0),
 ("cons_toothbrush","consumables","换牙刷/刷头","Replace toothbrush head","toothbrush","blue","after_completion",3,"month",3),
 ("cons_razor","consumables","换剃须刀头","Replace razor head","razor","slate","after_completion",1,"month",3),
 ("cons_lens","consumables","隐形眼镜更换/补货","Contact lenses","eyes","violet","after_completion",1,"month",7),
 ("cons_filter","consumables","空气净化器滤芯","Air purifier filter","purifier","teal","after_completion",6,"month",14),
 ("cons_batteries","consumables","电池库存检查","Check battery stock","low_battery","orange","after_completion",3,"month",3),
 ("cons_detergent","consumables","洗涤用品补货","Laundry supplies restock","basket","blue","after_completion",1,"month",3),
 ("cons_paper","consumables","纸巾/日用品补货","Household supplies restock","paper_roll","amber","after_completion",1,"month",3),
 ("cons_shampoo","consumables","洗护用品补货","Toiletries restock","lotion","rose","after_completion",2,"month",3),
 ("misc_haircut","misc","剪头发","Haircut","barber","violet","after_completion",1,"month",3),
 ("misc_book","misc","还书","Return borrowed book","open_book","amber","once",0,"day",2),
 ("misc_shoes","misc","鞋子清洁保养","Shoe care","shoe","slate","after_completion",1,"month",1),
 ("misc_bag","misc","包包保养","Bag care","handbag","rose","after_completion",3,"month",3),
 ("misc_watch_batt","misc","手表换电池","Watch battery","alarm","slate","after_completion",1,"year",14),
 ("misc_seasonal","misc","换季衣物整理","Seasonal wardrobe swap","tshirt","orange","after_completion",6,"month",7),
 ("misc_gym_gear","misc","运动装备检查","Sports gear check","gym","green","after_completion",3,"month",3),
 ("misc_photo","misc","照片备份整理","Photo backup & organize","camera_flash","blue","after_completion",1,"month",3),
]
ROUTINE_TEMPLATES = [{"id": t[0], "domain": t[1], "name_zh": t[2], "name_en": t[3], "icon": t[4],
    "color": t[5], "recurrence": t[6], "interval_value": t[7], "interval_unit": t[8],
    "advance_days": t[9]} for t in _T]
TEMPLATE_BY_ID = {t["id"]: t for t in ROUTINE_TEMPLATES}

def _parse_date(s, field="date"):
    if not s: return None
    try: return date.fromisoformat(str(s)[:10])
    except ValueError: raise ValueError(f"invalid {field}: {s}")

def add_interval(d, value, unit):
    value = int(value)
    if unit == "day": return d + timedelta(days=value)
    if unit == "week": return d + timedelta(weeks=value)
    if unit == "month": return add_months(d, value)
    if unit == "year": return add_months(d, value * 12)
    raise ValueError(f"invalid interval_unit: {unit}")

def routine_view(r):
    d = dict(r); today = date.today()
    eff = _parse_date(d.get("snooze_until")) or _parse_date(d.get("next_due"))
    d["effective_due"] = eff.isoformat() if eff else None
    d["days_left"] = (eff - today).days if eff else None
    d["overdue"] = bool(eff and eff < today and d.get("status") == "active")
    d["domain"] = "routine"
    d["category"] = d.get("category_name") or ""
    d["icon_name"] = d.get("icon") or "spark"
    return d

def _routine_row(c, rid):
    return c.execute("SELECT r.*, cc.name AS category_name FROM routines r "
                     "LEFT JOIN custom_categories cc ON cc.id=r.category_id WHERE r.id=?", (rid,)).fetchone()

def create_custom_category(c, d):
    name = str(d.get("name") or "").strip()
    if not name: raise ValueError("category name required")
    icon = d.get("icon") or "spark"; color = d.get("color") or "slate"
    if icon not in ROUTINE_ICONS: raise ValueError(f"invalid icon: {icon}")
    if color not in ROUTINE_COLORS: raise ValueError(f"invalid color: {color}")
    cur = c.execute("INSERT INTO custom_categories(name,icon,color,sort,created) VALUES(?,?,?,?,?)",
                    (name, icon, color, int(d.get("sort") or 0), datetime.now().isoformat()))
    c.commit(); return cur.lastrowid

def create_routine(c, d):
    tpl = TEMPLATE_BY_ID.get(d.get("template_id") or "")
    if d.get("template_id") and not tpl:
        raise ValueError(f"unknown template: {d.get('template_id')}")
    base = dict(tpl) if tpl else {}
    name = str(d.get("name") or base.get("name_zh") or "").strip()
    if not name: raise ValueError("routine name required")
    recurrence = d.get("recurrence") or base.get("recurrence") or "after_completion"
    if recurrence not in ("after_completion", "fixed", "once"):
        raise ValueError(f"invalid recurrence: {recurrence}")
    unit = d.get("interval_unit") or base.get("interval_unit") or "day"
    if unit not in ("day", "week", "month", "year"):
        raise ValueError(f"invalid interval_unit: {unit}")
    value = int(d.get("interval_value", base.get("interval_value", 7)) or 0)
    if recurrence != "once" and value <= 0:
        raise ValueError("interval_value must be > 0 for recurring routines")
    icon = d.get("icon") or base.get("icon") or "spark"
    color = d.get("color") or base.get("color") or "slate"
    if icon not in ROUTINE_ICONS: raise ValueError(f"invalid icon: {icon}")
    if color not in ROUTINE_COLORS: raise ValueError(f"invalid color: {color}")
    cat_id = d.get("category_id") or None
    if cat_id is not None:
        if not c.execute("SELECT id FROM custom_categories WHERE id=?", (cat_id,)).fetchone():
            raise ValueError(f"unknown custom category: {cat_id}")
        cat_id = int(cat_id)
    linked = d.get("linked_asset_id") or None
    if linked is not None:
        if not c.execute("SELECT id FROM assets WHERE id=?", (linked,)).fetchone():
            raise ValueError(f"unknown linked asset: {linked}")
        linked = int(linked)
    next_due = _parse_date(d.get("next_due"), "next_due") or date.today()
    status = d.get("status") or "active"
    if status not in ("active", "paused", "done"):
        raise ValueError(f"invalid status: {status}")
    cur = c.execute(
        "INSERT INTO routines(name,category_id,icon,color,recurrence,interval_value,interval_unit,"
        "next_due,advance_days,snooze_until,status,linked_asset_id,notes,template_id,created)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (name, cat_id, icon, color, recurrence, value, unit, next_due.isoformat(),
         int(d.get("advance_days", base.get("advance_days", 1)) or 0), "", status, linked,
         d.get("notes", ""), d.get("template_id", ""), datetime.now().isoformat()))
    c.commit(); return cur.lastrowid

def complete_routine(c, rid, d):
    r = _routine_row(c, rid)
    if not r: return None
    done_on = _parse_date(d.get("date"), "date") or date.today()
    cost = float(d.get("cost") or 0)
    cur = c.execute("INSERT INTO routine_logs(routine_id,done_date,note,cost,created) VALUES(?,?,?,?,?)",
                    (rid, done_on.isoformat(), d.get("note", ""), cost, datetime.now().isoformat()))
    if r["recurrence"] == "once":
        c.execute("UPDATE routines SET status='done', last_done=?, snooze_until='' WHERE id=?",
                  (done_on.isoformat(), rid))
    elif r["recurrence"] == "after_completion":
        nd = add_interval(done_on, r["interval_value"], r["interval_unit"])
        c.execute("UPDATE routines SET next_due=?, last_done=?, snooze_until='', status='active' WHERE id=?",
                  (nd.isoformat(), done_on.isoformat(), rid))
    else:  # fixed: advance the fixed schedule past completion (skip missed cycles)
        nd = _parse_date(r["next_due"]) or done_on
        nd = add_interval(nd, r["interval_value"], r["interval_unit"])
        while nd <= done_on:
            nd = add_interval(nd, r["interval_value"], r["interval_unit"])
        c.execute("UPDATE routines SET next_due=?, last_done=?, snooze_until='', status='active' WHERE id=?",
                  (nd.isoformat(), done_on.isoformat(), rid))
    c.commit()
    v = routine_view(_routine_row(c, rid)); v["log_id"] = cur.lastrowid
    return v

def snooze_routine(c, rid, d):
    r = _routine_row(c, rid)
    if not r: return None
    if d.get("until"):
        until = _parse_date(d["until"], "until")
    elif d.get("days") is not None:
        until = date.today() + timedelta(days=int(d["days"]))
    else:
        raise ValueError("provide days or until")
    c.execute("UPDATE routines SET snooze_until=? WHERE id=?", (until.isoformat(), rid)); c.commit()
    return routine_view(_routine_row(c, rid))


# --- Reminder channels: domestic + international, standard webhooks ---
CHANNELS = ["wecom","dingtalk","feishu","bark","telegram","discord","slack","ntfy","gotify","pushover","smtp"]

def _post(url, body, headers=None):
    req = urllib.request.Request(url, data=body, headers=headers or {}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status

def _post_json(url, payload, headers=None):
    return _post(url, json.dumps(payload).encode(), {"Content-Type":"application/json", **(headers or {})})

def send_channel(channel, cfg, title, text):
    """Send one message via a channel. cfg from saved settings or test payload.
    api_base/server may point to a mock server for testing."""
    cfg = cfg or {}
    msg = title + "\n" + text
    if channel == "wecom":
        return _post_json(cfg["webhook_url"], {"msgtype":"text","text":{"content":msg}})
    if channel == "dingtalk":
        return _post_json(cfg["webhook_url"], {"msgtype":"text","text":{"content":msg}})
    if channel == "feishu":
        return _post_json(cfg["webhook_url"], {"msg_type":"text","content":{"text":msg}})
    if channel == "bark":
        return _post_json(cfg["webhook_url"], {"title":title,"body":text})
    if channel == "telegram":
        base = (cfg.get("api_base") or "https://api.telegram.org").rstrip("/")
        return _post_json(f"{base}/bot{cfg['bot_token']}/sendMessage",
                          {"chat_id": cfg["chat_id"], "text": msg})
    if channel == "discord":
        return _post_json(cfg["webhook_url"], {"content": msg})
    if channel == "slack":
        return _post_json(cfg["webhook_url"], {"text": msg})
    if channel == "ntfy":
        server = (cfg.get("server") or "https://ntfy.sh").rstrip("/")
        headers = {"Title": "Ordo"}  # HTTP headers must be ASCII; body carries full text
        if cfg.get("token"): headers["Authorization"] = "Bearer " + cfg["token"]
        return _post(f"{server}/{cfg['topic']}", text.encode(), headers)
    if channel == "gotify":
        server = cfg["server"].rstrip("/")
        url = f"{server}/message?token={urllib.parse.quote(cfg['token'])}"
        return _post_json(url, {"title": title, "message": text, "priority": 5})
    if channel == "pushover":
        base = (cfg.get("api_base") or "https://api.pushover.net").rstrip("/")
        form = urllib.parse.urlencode({"token": cfg["api_token"], "user": cfg["user_key"],
                                       "title": title, "message": text}).encode()
        return _post(f"{base}/1/messages.json", form,
                     {"Content-Type":"application/x-www-form-urlencoded"})
    if channel == "smtp":
        m = EmailMessage(); m["Subject"] = title
        m["From"] = cfg.get("from") or cfg.get("smtp_from") or "ordo@localhost"
        m["To"] = cfg.get("to") or cfg["smtp_to"]; m.set_content(text)
        host = cfg.get("host") or cfg["smtp_host"]
        with smtplib.SMTP(host, int(cfg.get("port") or cfg.get("smtp_port") or 25), timeout=10) as sv:
            if str(cfg.get("tls") or cfg.get("smtp_tls") or "") == "1": sv.starttls()
            user = cfg.get("user") or cfg.get("smtp_user")
            if user: sv.login(user, cfg.get("pass") or cfg.get("smtp_pass") or "")
            sv.send_message(m)
        return 250
    raise ValueError(f"unknown channel: {channel}")

def load_channels(c):
    try: chans = json.loads(setting(c, "channels", "{}") or "{}")
    except Exception: chans = {}
    # legacy single-webhook + smtp settings migrate in-memory
    hook = setting(c, "webhook_url")
    if hook:
        kind = setting(c, "webhook_type", "wecom")
        chans.setdefault(kind, {"webhook_url": hook, "enabled": True})
    if setting(c, "smtp_host") and setting(c, "smtp_to"):
        chans.setdefault("smtp", {"smtp_host": setting(c,"smtp_host"), "smtp_port": setting(c,"smtp_port","25"),
            "smtp_tls": setting(c,"smtp_tls",""), "smtp_user": setting(c,"smtp_user",""),
            "smtp_pass": setting(c,"smtp_pass",""), "smtp_from": setting(c,"smtp_from",""),
            "smtp_to": setting(c,"smtp_to"), "enabled": True})
    return chans

def send_reminders():
    c = db()
    items = []
    for i in upcoming(c, 30):
        if i["type"] == "routine":
            adv = i.get("advance_days") or 0
            if i["days_left"] > adv: continue
            if i["days_left"] < 0 and (-i["days_left"]) % 3 != 0: continue  # overdue: every 3 days
            items.append(i)
        elif i["days_left"] <= 7:
            items.append(i)
    if not items: return {"sent": False, "reason": "nothing due within reminder window", "items": 0}
    text = "\n".join(f"[{i['type']}] {i['name']} due {i['date']} ({i['days_left']}d)" for i in items)
    results = {}
    for channel, cfg in load_channels(c).items():
        if channel not in CHANNELS or not cfg or cfg.get("enabled") is False: continue
        try:
            send_channel(channel, cfg, "物序 Ordo reminders", text); results[channel] = "ok"
        except Exception as e: results[channel] = f"error: {e}"
    return {"sent": bool(results), "items": len(items), "results": results}

def reminder_loop():
    while True:
        time.sleep(3600)
        try: send_reminders()
        except Exception: pass

INDEX = Path(__file__).with_name("index.html")

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n else b""
        try: return json.loads(raw or b"{}")
        except Exception: return {}
    def authed(self):
        tok = self.headers.get("Authorization", "").replace("Bearer ", "")
        return tok in SESSIONS
    def do_GET(self):
        u = urlparse(self.path); p = u.path; c = db()
        if p == "/health": return self.send_json({"status": "ok", "app": "ordo", "name_zh": "物序", "name_en": "Ordo"})
        if p in ("/", "/index.html"):
            b = INDEX.read_bytes(); self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if p == "/api/state":
            return self.send_json({"setup_done": bool(setting(c, "pw_hash")), "authed": self.authed()})
        if not self.authed(): return self.send_json({"error": "unauthorized"}, 401)
        if p == "/api/categories":
            return self.send_json({"domains": {dom: [{"id": cat, "label_zh": CATEGORY_LABELS[cat][0],
                "label_en": CATEGORY_LABELS[cat][1]} for cat in cats] for dom, cats in CATEGORIES.items()},
                "total": sum(len(v) for v in CATEGORIES.values()),
                "routine": {"templates": len(ROUTINE_TEMPLATES), "icons": ROUTINE_ICONS,
                            "colors": ROUTINE_COLORS}})
        if p == "/api/routine-templates":
            return self.send_json({"domains": [{"id": d[0], "label_zh": d[1], "label_en": d[2]}
                                                for d in ROUTINE_DOMAINS],
                                   "templates": ROUTINE_TEMPLATES, "total": len(ROUTINE_TEMPLATES),
                                   "icons": ROUTINE_ICONS, "colors": ROUTINE_COLORS})
        if p == "/api/custom-categories":
            return self.send_json([dict(r) for r in c.execute(
                "SELECT * FROM custom_categories ORDER BY sort, id")])
        if p == "/api/routines":
            qs = parse_qs(u.query)
            rows = c.execute("SELECT r.*, cc.name AS category_name FROM routines r "
                             "LEFT JOIN custom_categories cc ON cc.id=r.category_id")
            views = [routine_view(r) for r in rows]
            if qs.get("status"): views = [v for v in views if v["status"] == qs["status"][0]]
            if qs.get("category_id"):
                views = [v for v in views if str(v.get("category_id")) == qs["category_id"][0]]
            views.sort(key=lambda v: (v["status"] != "active", v["days_left"] is None,
                                      v["days_left"] if v["days_left"] is not None else 10**9))
            return self.send_json({"routines": views,
                "categories": [dict(r) for r in c.execute(
                    "SELECT * FROM custom_categories ORDER BY sort, id")],
                "templates_total": len(ROUTINE_TEMPLATES)})
        m = re.match(r"^/api/routines/(\d+)/logs$", p)
        if m:
            if not _routine_row(c, m.group(1)): return self.send_json({"error": "not found"}, 404)
            return self.send_json([dict(r) for r in c.execute(
                "SELECT * FROM routine_logs WHERE routine_id=? ORDER BY done_date DESC, id DESC",
                (m.group(1),))])
        if p == "/api/assets":
            return self.send_json([asset_view(r) for r in c.execute("SELECT * FROM assets ORDER BY id DESC")])
        if p in ("/api/bills", "/api/subscriptions"):
            dom = "subscription" if p == "/api/subscriptions" else parse_qs(u.query).get("domain", [None])[0]
            rows = c.execute("SELECT * FROM bills WHERE domain=? ORDER BY next_due", (dom,)) if dom in CATEGORIES \
                else c.execute("SELECT * FROM bills ORDER BY next_due")
            bills = [bill_view(r) for r in rows]
            return self.send_json({"bills": bills, "subscriptions": bills,
                "monthly_total": round(sum(b["monthly_equiv"] for b in bills), 2),
                "yearly_total": round(sum(b["monthly_equiv"] for b in bills) * 12, 2)})
        if p == "/api/items":
            dom = parse_qs(u.query).get("domain", [None])[0]
            items = []
            if dom in (None, "asset"):
                items += [asset_view(r) for r in c.execute("SELECT * FROM assets ORDER BY id DESC")]
            if dom in (None, "routine"):
                items += [routine_view(r) for r in c.execute(
                    "SELECT r.*, cc.name AS category_name FROM routines r "
                    "LEFT JOIN custom_categories cc ON cc.id=r.category_id")]
            if dom in (None, "subscription", "bill"):
                q = "SELECT * FROM bills WHERE domain=? ORDER BY next_due" if dom else \
                    "SELECT * FROM bills ORDER BY next_due"
                items += [bill_view(r) for r in c.execute(q, (dom,) if dom else ())]
            return self.send_json({"items": items})
        if p == "/api/upcoming": return self.send_json(upcoming(c, 90))
        if p == "/api/attachments":
            aid = parse_qs(u.query).get("asset_id", [None])[0]
            rows = c.execute("SELECT * FROM attachments WHERE asset_id=? ORDER BY id DESC", (aid,)) if aid \
                else c.execute("SELECT * FROM attachments ORDER BY id DESC")
            return self.send_json([dict(r) for r in rows])
        m = re.match(r"^/api/attachments/(\d+)/download$", p)
        if m:
            r = c.execute("SELECT * FROM attachments WHERE id=?", (m.group(1),)).fetchone()
            if not r: return self.send_json({"error": "not found"}, 404)
            f = (UPLOAD_DIR / r["stored"]).resolve()
            if UPLOAD_DIR.resolve() not in f.parents or not f.exists():
                return self.send_json({"error": "invalid path"}, 400)
            b = f.read_bytes(); self.send_response(200)
            self.send_header("Content-Disposition", f'attachment; filename="{r["filename"]}"')
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if p == "/api/export.json":
            all_bills = [dict(r) for r in c.execute("SELECT * FROM bills")]
            return self.send_json({"assets": [dict(r) for r in c.execute("SELECT * FROM assets")],
                                   "bills": all_bills,
                                   "subscriptions": [b for b in all_bills if b.get("domain") == "subscription"],
                                   "custom_categories": [dict(r) for r in c.execute("SELECT * FROM custom_categories")],
                                   "routines": [dict(r) for r in c.execute("SELECT * FROM routines")],
                                   "routine_logs": [dict(r) for r in c.execute("SELECT * FROM routine_logs")]})
        if p == "/api/export.csv":
            out = io.StringIO(); w = csv.writer(out)
            w.writerow(["domain", "name", "category", "date", "amount_or_price", "warranty_months_or_cycle",
                        "currency", "mode", "quota_total", "quota_used", "quota_unit", "note"])
            for r in c.execute("SELECT * FROM assets"):
                w.writerow(["asset", r["name"], r["category"], r["purchase_date"], r["price"],
                            r["warranty_months"], r["currency"], "", "", "", "", r["note"]])
            for r in c.execute("SELECT * FROM bills"):
                w.writerow([r["domain"], r["name"], r["category"], r["next_due"], r["amount"], r["cycle"],
                            r["currency"], r["mode"], r["quota_total"], r["quota_used"], r["quota_unit"], r["note"]])
            for r in c.execute("SELECT r.*, cc.name AS category_name FROM routines r "
                               "LEFT JOIN custom_categories cc ON cc.id=r.category_id"):
                w.writerow(["routine", r["name"], r["category_name"] or "", r["next_due"], "",
                            f"{r['recurrence']}:{r['interval_value']}{r['interval_unit']}", "", "", "", "", "", r["notes"]])
            b = out.getvalue().encode("utf-8-sig"); self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="ordo.csv"')
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if p == "/api/settings":
            keys = ["webhook_url", "webhook_type", "smtp_host", "smtp_port", "smtp_tls", "smtp_user", "smtp_from", "smtp_to"]
            out = {k: setting(c, k, "") for k in keys}
            out["channels"] = load_channels(c); out["channel_list"] = CHANNELS
            return self.send_json(out)
        return self.send_json({"error": "not found"}, 404)
    def do_POST(self):
        p = urlparse(self.path).path; c = db()
        if p == "/api/setup":
            if setting(c, "pw_hash"): return self.send_json({"error": "already setup"}, 400)
            pw = self.body().get("password", "")
            if len(pw) < 8: return self.send_json({"error": "password too short (min 8)"}, 400)
            salt, h = hash_pw(pw); set_setting(c, "pw_salt", salt); set_setting(c, "pw_hash", h)
            tok = secrets.token_hex(24); SESSIONS[tok] = time.time()
            return self.send_json({"token": tok})
        if p == "/api/login":
            pw = self.body().get("password", "")
            salt, stored = setting(c, "pw_salt"), setting(c, "pw_hash")
            if not stored: return self.send_json({"error": "not setup"}, 400)
            _, h = hash_pw(pw, salt)
            if not hmac.compare_digest(h, stored): return self.send_json({"error": "wrong password"}, 401)
            tok = secrets.token_hex(24); SESSIONS[tok] = time.time()
            return self.send_json({"token": tok})
        if not self.authed(): return self.send_json({"error": "unauthorized"}, 401)
        if p in ("/api/assets", "/api/bills", "/api/subscriptions", "/api/items"):
            d = self.body()
            try:
                if p == "/api/assets" or (p == "/api/items" and d.get("domain") == "asset"):
                    return self.send_json({"id": create_asset(c, d), "domain": "asset"})
                dom = "subscription" if p == "/api/subscriptions" else d.get("domain")
                if dom not in (None, "subscription", "bill"):
                    return self.send_json({"error": f"invalid domain: {dom}"}, 400)
                bid = create_bill(c, d, dom)
                row = c.execute("SELECT domain, category FROM bills WHERE id=?", (bid,)).fetchone()
                return self.send_json({"id": bid, "domain": row["domain"], "category": row["category"]})
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
        if p == "/api/custom-categories":
            try: return self.send_json({"id": create_custom_category(c, self.body())})
            except ValueError as e: return self.send_json({"error": str(e)}, 400)
        m = re.match(r"^/api/custom-categories/(\d+)$", p)
        if m:
            if not c.execute("SELECT id FROM custom_categories WHERE id=?", (m.group(1),)).fetchone():
                return self.send_json({"error": "not found"}, 404)
            d = self.body()
            if d.get("icon") and d["icon"] not in ROUTINE_ICONS:
                return self.send_json({"error": f"invalid icon: {d['icon']}"}, 400)
            if d.get("color") and d["color"] not in ROUTINE_COLORS:
                return self.send_json({"error": f"invalid color: {d['color']}"}, 400)
            for k in ("name", "icon", "color", "sort"):
                if k in d:
                    c.execute(f"UPDATE custom_categories SET {k}=? WHERE id=?", (d[k], m.group(1)))
            c.commit(); return self.send_json({"ok": True, "id": int(m.group(1))})
        if p == "/api/routines":
            try:
                rid = create_routine(c, self.body())
                return self.send_json({"id": rid, "domain": "routine",
                                       "routine": routine_view(_routine_row(c, rid))})
            except ValueError as e: return self.send_json({"error": str(e)}, 400)
        m = re.match(r"^/api/routines/(\d+)/(complete|snooze|pause)$", p)
        if m:
            rid, action = int(m.group(1)), m.group(2); d = self.body()
            try:
                if action == "complete": v = complete_routine(c, rid, d)
                elif action == "snooze": v = snooze_routine(c, rid, d)
                else:
                    if not _routine_row(c, rid): v = None
                    else:
                        paused = d.get("paused", True)
                        c.execute("UPDATE routines SET status=? WHERE id=? AND status!='done'",
                                  ("paused" if paused else "active", rid)); c.commit()
                        v = routine_view(_routine_row(c, rid))
            except ValueError as e: return self.send_json({"error": str(e)}, 400)
            if v is None: return self.send_json({"error": "not found"}, 404)
            return self.send_json({"ok": True, "routine": v})
        m = re.match(r"^/api/routines/(\d+)$", p)
        if m:  # update editable fields
            rid = int(m.group(1))
            if not _routine_row(c, rid): return self.send_json({"error": "not found"}, 404)
            d = self.body()
            try:
                if d.get("recurrence") and d["recurrence"] not in ("after_completion", "fixed", "once"):
                    raise ValueError(f"invalid recurrence: {d['recurrence']}")
                if d.get("interval_unit") and d["interval_unit"] not in ("day", "week", "month", "year"):
                    raise ValueError(f"invalid interval_unit: {d['interval_unit']}")
                if d.get("icon") and d["icon"] not in ROUTINE_ICONS:
                    raise ValueError(f"invalid icon: {d['icon']}")
                if d.get("color") and d["color"] not in ROUTINE_COLORS:
                    raise ValueError(f"invalid color: {d['color']}")
                if d.get("status") and d["status"] not in ("active", "paused", "done"):
                    raise ValueError(f"invalid status: {d['status']}")
                if d.get("next_due"): _parse_date(d["next_due"], "next_due")
                if d.get("category_id") and not c.execute(
                        "SELECT id FROM custom_categories WHERE id=?", (d["category_id"],)).fetchone():
                    raise ValueError(f"unknown custom category: {d['category_id']}")
            except ValueError as e: return self.send_json({"error": str(e)}, 400)
            for k in ("name", "category_id", "icon", "color", "recurrence", "interval_value",
                      "interval_unit", "next_due", "advance_days", "status", "linked_asset_id", "notes"):
                if k in d:
                    c.execute(f"UPDATE routines SET {k}=? WHERE id=?", (d[k] or None if k in
                              ("category_id", "linked_asset_id") else d[k], rid))
            c.commit(); return self.send_json({"ok": True, "routine": routine_view(_routine_row(c, rid))})
        m = re.match(r"^/api/(assets|bills|subscriptions)/(\d+)/icon$", p)
        if m:
            table = "assets" if m.group(1) == "assets" else "bills"
            r = c.execute(f"SELECT id FROM {table} WHERE id=?", (m.group(2),)).fetchone()
            if not r: return self.send_json({"error": "not found"}, 404)
            try:
                icon = validate_icon(self.body().get("icon", ""))
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            c.execute(f"UPDATE {table} SET icon=? WHERE id=?", (icon, m.group(2))); c.commit()
            return self.send_json({"ok": True, "id": int(m.group(2)), "has_custom_icon": bool(icon)})
        m = re.match(r"^/api/(?:bills|subscriptions)/(\d+)/quota$", p)
        if m:
            r = c.execute("SELECT * FROM bills WHERE id=?", (m.group(1),)).fetchone()
            if not r: return self.send_json({"error": "not found"}, 404)
            d = self.body(); total = r["quota_total"] or 0
            if "used" in d:
                used = float(d["used"])
            elif "delta" in d:  # delta = change in used amount (+ consumes, - refunds/tops back)
                used = (r["quota_used"] or 0) + float(d["delta"])
            elif "topup" in d:  # top up total quota
                total = total + float(d["topup"]); used = r["quota_used"] or 0
            else:
                return self.send_json({"error": "provide delta, used or topup"}, 400)
            used = max(0.0, min(used, total) if total else used)
            c.execute("UPDATE bills SET quota_used=?, quota_total=? WHERE id=?", (used, total, r["id"]))
            c.commit()
            v = bill_view(c.execute("SELECT * FROM bills WHERE id=?", (r["id"],)).fetchone())
            return self.send_json({"id": r["id"], "quota_total": v["quota_total"], "quota_used": v["quota_used"],
                                   "quota_remaining": v["quota_remaining"], "quota_pct": v["quota_pct"],
                                   "quota_low": v["quota_low"]})
        m = re.match(r"^/api/(?:bills|subscriptions)/(\d+)/paid$", p)
        if m:
            r = c.execute("SELECT * FROM bills WHERE id=?", (m.group(1),)).fetchone()
            if not r: return self.send_json({"error": "not found"}, 404)
            today = date.today()
            if r["mode"] == "prepaid":
                c.execute("UPDATE bills SET last_paid=?, paid_period=? WHERE id=?",
                          (today.isoformat(), today.strftime("%Y-%m"), r["id"])); c.commit()
                return self.send_json({"next_due": r["next_due"], "last_paid": today.isoformat()})
            nd = date.fromisoformat(r["next_due"]) if r["next_due"] else today
            step = {"weekly": lambda d: d + timedelta(weeks=1), "monthly": lambda d: add_months(d, 1),
                    "yearly": lambda d: add_months(d, 12)}.get(r["cycle"], lambda d: add_months(d, 1))
            nd = step(nd)
            while nd <= today: nd = step(nd)
            # quota resets on renewal when a reset cycle is configured
            used = 0 if (r["reset_day"] or r["quota_total"]) else r["quota_used"]
            c.execute("UPDATE bills SET next_due=?, last_paid=?, paid_period=?, quota_used=? WHERE id=?",
                      (nd.isoformat(), today.isoformat(), today.strftime("%Y-%m"), used, r["id"])); c.commit()
            return self.send_json({"next_due": nd.isoformat(), "last_paid": today.isoformat()})
        if p == "/api/upload":
            qs = parse_qs(urlparse(self.path).query)
            aid = qs.get("asset_id", [None])[0]; fname = unquote(qs.get("filename", ["file"])[0])
            ext = Path(fname).suffix.lower()
            if ext not in ALLOWED_EXT: return self.send_json({"error": f"extension not allowed: {ext}"}, 400)
            n = int(self.headers.get("Content-Length", 0))
            if n > MAX_UPLOAD: return self.send_json({"error": "file too large (max 20MB)"}, 400)
            raw = self.rfile.read(n)
            stored = secrets.token_hex(12) + ext
            dest = (UPLOAD_DIR / stored).resolve()
            if UPLOAD_DIR.resolve() not in dest.parents: return self.send_json({"error": "invalid path"}, 400)
            dest.write_bytes(raw)
            safe_name = Path(fname).name
            cur = c.execute("INSERT INTO attachments(asset_id,filename,stored,size,created) VALUES(?,?,?,?,?)",
                            (aid, safe_name, stored, len(raw), datetime.now().isoformat()))
            c.commit(); return self.send_json({"id": cur.lastrowid, "filename": safe_name, "size": len(raw)})
        if p == "/api/import.json":
            d = self.body(); na = nb = ns = 0
            try:
                for a in d.get("assets", []):
                    if not normalize_category(a.get("category"), "asset"):
                        a = {**a, "category": "home"}
                    create_asset(c, a); na += 1
                seen = set()
                for b in d.get("bills", []):
                    if not normalize_category(b.get("category")):
                        b = {**b, "category": "other_bill"}
                    bid = create_bill(c, b); seen.add(bid); nb += 1
                for s in d.get("subscriptions", []):
                    # export.json duplicates subscriptions inside bills; only import
                    # subscription rows that were not already imported via bills.
                    if d.get("bills"):
                        continue
                    if not normalize_category(s.get("category"), "subscription"):
                        s = {**s, "category": "software"}
                    create_bill(c, s, "subscription"); ns += 1
                cat_map = {}
                for cc in d.get("custom_categories", []):
                    cat_map[cc.get("id")] = create_custom_category(c, cc)
                nr = 0; routine_map = {}
                for r in d.get("routines", []):
                    r = {k: v for k, v in r.items() if k not in ("id", "created", "last_done")}
                    if r.get("category_id") in cat_map: r["category_id"] = cat_map[r["category_id"]]
                    elif r.get("category_id"): r["category_id"] = None
                    r["linked_asset_id"] = None  # asset ids are not stable across imports
                    if r.get("template_id") not in TEMPLATE_BY_ID: r["template_id"] = ""
                    routine_map[d["routines"][nr].get("id")] = create_routine(c, r); nr += 1
                for lg in d.get("routine_logs", []):
                    if lg.get("routine_id") in routine_map:
                        c.execute("INSERT INTO routine_logs(routine_id,done_date,note,cost,created)"
                                  " VALUES(?,?,?,?,?)", (routine_map[lg["routine_id"]], lg.get("done_date"),
                                  lg.get("note", ""), float(lg.get("cost") or 0), datetime.now().isoformat()))
                c.commit()
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            return self.send_json({"assets": na, "bills": nb, "subscriptions": ns, "routines": nr})
        if p == "/api/settings":
            d = self.body()
            for k in ["webhook_url", "webhook_type", "smtp_host", "smtp_port", "smtp_tls", "smtp_user", "smtp_from", "smtp_to"]:
                if k in d: set_setting(c, k, str(d[k]))
            if d.get("smtp_pass"): set_setting(c, "smtp_pass", d["smtp_pass"])
            if isinstance(d.get("channels"), dict):
                chans = {k: v for k, v in d["channels"].items() if k in CHANNELS and isinstance(v, dict)}
                set_setting(c, "channels", json.dumps(chans, ensure_ascii=False))
            return self.send_json({"ok": True})
        if p == "/api/remind/test":
            d = self.body(); channel = d.get("channel")
            if not channel: return self.send_json(send_reminders())
            if channel not in CHANNELS: return self.send_json({"error": "unknown channel"}, 400)
            cfg = d.get("config") or load_channels(c).get(channel) or {}
            try:
                status = send_channel(channel, cfg, "物序 Ordo test",
                                      "Test notification from 物序 Ordo. Reminder channel works.")
                return self.send_json({"ok": True, "channel": channel, "status": status})
            except Exception as e:
                return self.send_json({"ok": False, "channel": channel, "error": str(e)}, 502)
        return self.send_json({"error": "not found"}, 404)
    def do_DELETE(self):
        p = urlparse(self.path).path; c = db()
        if not self.authed(): return self.send_json({"error": "unauthorized"}, 401)
        m = re.match(r"^/api/routines/(\d+)$", p)
        if m:
            c.execute("DELETE FROM routine_logs WHERE routine_id=?", (m.group(1),))
            c.execute("DELETE FROM routines WHERE id=?", (m.group(1),)); c.commit()
            return self.send_json({"ok": True})
        m = re.match(r"^/api/custom-categories/(\d+)$", p)
        if m:
            c.execute("UPDATE routines SET category_id=NULL WHERE category_id=?", (m.group(1),))
            c.execute("DELETE FROM custom_categories WHERE id=?", (m.group(1),)); c.commit()
            return self.send_json({"ok": True})
        for table, pat in [("assets", r"^/api/assets/(\d+)$"), ("bills", r"^/api/(?:bills|subscriptions)/(\d+)$"),
                           ("attachments", r"^/api/attachments/(\d+)$")]:
            m = re.match(pat, p)
            if m:
                if table == "attachments":
                    r = c.execute("SELECT stored FROM attachments WHERE id=?", (m.group(1),)).fetchone()
                    if r:
                        f = (UPLOAD_DIR / r["stored"]).resolve()
                        if UPLOAD_DIR.resolve() in f.parents and f.exists(): f.unlink()
                c.execute(f"DELETE FROM {table} WHERE id=?", (m.group(1),)); c.commit()
                return self.send_json({"ok": True})
        return self.send_json({"error": "not found"}, 404)

if __name__ == "__main__":
    db(); threading.Thread(target=reminder_loop, daemon=True).start()
    print(f"物序 listening on :{PORT}, data={DATA}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
