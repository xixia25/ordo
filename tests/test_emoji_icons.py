"""Fluent Emoji colour-icon tests: 72 templates / 13 categories / items,
embedded zero-external, brand icons retained, MIT attribution."""
import json, os, re, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
html = (ROOT / "app/index.html").read_text()
log = []
def check(name, cond, extra=""):
    log.append(f"{'PASS' if cond else 'FAIL'} {name} {extra}"); assert cond, name + " " + str(extra)

# embedded emoji set
m = re.search(r"/\*EMOJI-BEGIN\*/(.*?)/\*EMOJI-END\*/", html, re.S)
check("emoji snippet embedded", bool(m))
snippet = m.group(1)
assets = json.loads(re.search(r"const EMOJI_ASSETS=(\{.*?\});\nconst EMOJI_KEY=", snippet, re.S).group(1))
keys = json.loads(re.search(r"const EMOJI_KEY=(\{.*?\});", snippet, re.S).group(1))
check("166 icon keys", len(keys) == 166, len(keys))
check("150 unique colour assets", len(assets) == 150, len(assets))
check("every key resolves to an asset", all(v in assets for v in keys.values()))
check("assets are colour svg paths", all("<path" in v and "fill=" in v for v in assets.values()))
check("zero external refs in emoji snippet",
      "http://" not in snippet.replace("https://github.com/microsoft/fluentui-emoji", "")
      and "https://" not in snippet.replace("https://github.com/microsoft/fluentui-emoji", "")
      and "<img" not in snippet)
check("MIT attribution in code", "Fluent Emoji (Flat), MIT License" in snippet
      and "Copyright (c) Microsoft Corporation" in snippet)
check("MIT attribution in README", "Fluent Emoji" in (ROOT / "README.md").read_text()
      and "MIT" in (ROOT / "README.md").read_text())
manifest = json.loads((ROOT / "assets/emoji-manifest.json").read_text())
check("manifest license", manifest["license"] == "MIT" and manifest["unique_assets"] == 150)

# 13 categories + common items + species covered
cats = ["digital","appliance","home","document","ai_sub","ai_api","cloud_infra",
        "software","media","housing","utility","insurance","other_bill"]
check("13 categories have emoji", all(c in keys for c in cats))
items = ["washer","fridge","ac","tv","robot","coffee","sofa","bed","bike","car","phone",
         "laptop","camera","headphones","router","server","gamepad","globe","music","book",
         "dog","cat","fish","bird","bathtub","bug","syringe"]
check("common items/species have emoji", all(i in keys for i in items))
check("pet bath is bathtub emoji", keys["bathtub"] == "bathtub")
check("dog/cat distinct", keys["dog"] != keys["cat"])
# appliances: self-drawn real-object icons, no emoji approximations
appliances = {"washer":"appliance_washer","fridge":"appliance_fridge","ac":"appliance_ac",
 "tv":"appliance_tv","oven":"appliance_oven","microwave":"appliance_microwave",
 "robot":"appliance_robot_vacuum","vacuum":"appliance_vacuum",
 "coffee_machine":"appliance_coffee_machine","purifier":"appliance_purifier",
 "water_purifier":"appliance_water_purifier","water_heater":"appliance_water_heater",
 "dishwasher":"appliance_dishwasher","dryer":"appliance_dryer",
 "range_hood":"appliance_range_hood","ac_filter":"appliance_ac_filter"}
check("appliances map to real-object assets",
      all(keys.get(k) == v for k, v in appliances.items()),
      {k: keys.get(k) for k in appliances})
check("appliance assets distinct", len(set(appliances.values())) == len(appliances))
check("no bubbles/ice approximations left",
      "bubbles" not in assets and "ice" not in assets
      and keys["washer"] != "bubbles" and keys["fridge"] != "ice" and keys["ac"] != "snowflake")
check("washer/fridge/ac drawn as objects",
      "<rect" in assets["appliance_washer"] and "<circle" in assets["appliance_washer"]
      and "<rect" in assets["appliance_fridge"] and "<rect" in assets["appliance_ac"])
for kw, icon in [("洗衣机","washer"),("冰箱","fridge"),("空调","ac"),("电视","tv"),
                 ("烤箱","oven"),("微波炉","microwave"),("扫地机","robot"),("吸尘器","vacuum"),
                 ("咖啡机","coffee_machine"),("空气净化器","purifier"),("净水器","water_purifier"),
                 ("热水器","water_heater"),("洗碗机","dishwasher"),("烘干机","dryer"),
                 ("油烟机","range_hood")]:
    check(f"keyword {kw}->{icon}", f"['{kw}'" in html or f"'{kw}'" in html)
check("microwave split from oven", "[['微波炉','microwave'],'microwave']" in html)
check("dishwasher/dryer keywords", "'dishwasher'" in html and "'dryer'" in html)

# frontend wiring: emoji everywhere, no line-icon rendering left
check("emojiSvg used for items/categories/routines/picker", html.count("emojiSvg(") >= 6,
      html.count("emojiSvg("))
check("no lineSvg rendering", "lineSvg(" not in html)
check("brand icons retained", "const BRANDS=" in html and "kind:'brand'" in html
      and "Simple Icons" in html)
picker = re.search(r"const ROUTINE_ICONS=\[(.*?)\];", html).group(1)
check("75 picker icons", picker.count("'") // 2 == 75)
check("picker keys all in emoji map",
      all(k in keys for k in re.findall(r"'(\w+)'", picker)))

# backend: 72 templates each with distinct valid emoji icon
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
try:
    for _ in range(50):
        try: req("/health"); break
        except Exception: time.sleep(0.2)
    s, d = req("/api/setup", "POST", {"password": "testpass123"}); tok = d["token"]
    s, d = req("/api/routine-templates", tok=tok)
    tpls = d["templates"]
    check("72 templates", len(tpls) == 72, len(tpls))
    check("every template icon in emoji map", all(t["icon"] in keys for t in tpls),
          [t["icon"] for t in tpls if t["icon"] not in keys])
    check("72 distinct template icons", len({t["icon"] for t in tpls}) == 72)
    bath = [t for t in tpls if t["id"] == "pet_bath"][0]
    check("pet_bath icon bathtub", bath["icon"] == "bathtub", bath)
    tpl_icon = {t["id"]: t["icon"] for t in tpls}
    check("appliance templates use real-object icons",
          tpl_icon["home_washer_clean"] == "washer" and tpl_icon["home_fridge"] == "fridge"
          and tpl_icon["home_ac_clean"] == "ac" and tpl_icon["home_hood"] == "range_hood"
          and tpl_icon["home_robot"] == "robot" and tpl_icon["cons_filter"] == "purifier"
          and tpl_icon["home_water_filter"] == "water_purifier"
          and tpl_icon["veh_ac_filter"] == "ac_filter", tpl_icon)
    check("api icon keys 166", len(d["icons"]) == 166)
    s, d = req("/api/routines", "POST", {"template_id": "pet_bath"}, tok)
    check("create routine from template keeps emoji icon", s == 200 and d.get("routine",{}).get("icon") == "bathtub", d)
    s, d = req("/api/custom-categories", "POST", {"name": "我家柯基", "icon": "dog", "color": "amber"}, tok)
    check("custom category with dog emoji", s == 200, d)
finally:
    p.terminate()
(ROOT / "tests/emoji-test-log.txt").write_text("\n".join(log) + "\n")
print(f"ALL PASS ({len(log)} checks)")
