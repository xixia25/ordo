#!/usr/bin/env python3
"""Embed colour icons into app/index.html.

Most icons are a Microsoft Fluent Emoji (Flat, MIT) subset:
https://github.com/microsoft/fluentui-emoji (Copyright (c) Microsoft
Corporation). Home appliances use original self-drawn colour-filled
real-object SVGs below (APPLIANCE_ASSETS), because Unicode emoji has no
washer/fridge/air-conditioner glyph and approximations (bubbles / ice /
snowflake) are not recognisable. Everything is inlined between
/*EMOJI-BEGIN*/ .. /*EMOJI-END*/ markers, so the shipped app has zero
external requests. Re-run to refresh.
"""
import json, re, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/"

# icon key -> Fluent Emoji asset folder name
EMOJI_MAP = {
    # 13 categories
    "digital": "Mobile phone", "appliance": "Electric plug", "home": "House with garden",
    "document": "Identification card", "ai_sub": "Sparkles", "ai_api": "Coin",
    "cloud_infra": "Cloud", "software": "Laptop", "media": "Clapper board",
    "housing": "Office building", "utility": "High voltage", "insurance": "Shield",
    "other_bill": "Receipt",
    # common items (keyword-matched); appliances are custom real-object
    # SVGs in APPLIANCE_ASSETS below, not emoji approximations
    "lamp": "Light bulb", "sofa": "Couch and lamp", "bed": "Bed",
    "chair": "Chair", "bike": "Bicycle", "car": "Automobile", "watch": "Watch",
    "phone": "Mobile phone", "laptop": "Laptop", "monitor": "Desktop computer",
    "tablet": "Mobile phone", "camera": "Camera", "headphones": "Headphone",
    "keyboard": "Keyboard", "mouse": "Computer mouse", "printer": "Printer",
    "router": "Satellite antenna", "server": "File cabinet", "gamepad": "Video game",
    "passport": "Passport control", "contract": "Memo", "key": "Key",
    "globe": "Globe with meridians", "music": "Musical notes", "film": "Film frames",
    "book": "Books", "gym": "Boxing glove", "edu": "Graduation cap", "paw": "Paw prints",
    "plant": "Potted plant", "luggage": "Luggage", "glasses": "Glasses", "drop": "Droplet",
    "flame": "Fire", "bolt": "High voltage", "wifi": "Antenna bars", "house": "House",
    "shield": "Shield", "receipt": "Receipt", "cart": "Shopping cart", "chat": "Speech balloon",
    "spark": "Sparkles", "token": "Coin", "cloud": "Cloud", "grid": "Gear",
    "building": "Office building", "idcard": "Identification card", "heart": "Red heart",
    "tooth": "Tooth", "pill": "Pill", "scissors": "Scissors", "gift": "Wrapped gift",
    "wrench": "Wrench", "filter": "Potable water",
    # animals / life (picker + keyword)
    "dog": "Dog", "cat": "Cat", "fish": "Tropical fish", "bird": "Bird", "rabbit": "Rabbit",
    "turtle": "Turtle", "flower": "Sunflower", "tree": "Deciduous tree", "apple": "Red apple",
    "cake": "Shortcake", "beer": "Beer mug", "tea": "Bubble tea", "sun": "Sun",
    "moon": "Crescent moon", "star": "Star", "rainbow": "Rainbow", "bell": "Bell",
    "calendar": "Calendar", "money": "Money bag", "bank": "Bank", "ticket": "Ticket",
    "airplane": "Airplane", "train": "Train", "bus": "Bus", "ship": "Ship", "tent": "Tent",
    "mountain": "Mountain", "beach": "Beach with umbrella",
    # 72 routine templates, one representative emoji each
    "bathtub": "Bathtub", "microbe": "Microbe", "bug": "Bug", "syringe": "Syringe",
    "nail": "Nail polish/Default", "stethoscope": "Stethoscope", "bone": "Bone",
    "hospital": "Hospital", "thermometer": "Face with thermometer",
    "anatomical_heart": "Anatomical heart", "magnifier": "Magnifying glass tilted left",
    "toolbox": "Toolbox", "life_buoy": "Ring buoy", "battery": "Battery",
    "umbrella_rain": "Umbrella with rain drops", "wind": "Wind face", "snowflake": "Snowflake",
    "soap": "Soap", "extinguisher": "Fire extinguisher", "window": "Window",
    "passport_control": "Passport control", "car_oncoming": "Oncoming automobile",
    "scroll": "Scroll", "credit_card": "Credit card", "cactus": "Cactus",
    "seedling": "Seedling", "herb": "Herb", "birthday": "Birthday cake",
    "two_hearts": "Two hearts", "telephone": "Telephone", "party": "Party popper",
    "bouquet": "Bouquet", "floppy": "Floppy disk", "lock_key": "Locked with key",
    "disk": "Computer disk", "gear": "Gear", "clipboard": "Clipboard",
    "toothbrush": "Toothbrush", "razor": "Razor", "eyes": "Eyes", "low_battery": "Low battery",
    "basket": "Basket", "paper_roll": "Roll of paper", "lotion": "Lotion bottle",
    "barber": "Barber pole", "open_book": "Open book", "shoe": "Running shoe",
    "handbag": "Handbag", "alarm": "Alarm clock", "tshirt": "T-shirt",
    "camera_flash": "Camera with flash", "eye": "Eye",
}

# Original self-drawn appliance icons: colour-filled real-object silhouettes
# on the same 32x32 canvas as Fluent Emoji, flat fills + soft slate outline
# so they sit naturally beside the emoji set. No bubbles/ice/snowflake
# stand-ins: every appliance is drawn as itself.
_B = 'fill="#EDF2F7" stroke="#8FA3B5" stroke-width="1.3"'
_D = 'fill="#334155"'
APPLIANCE_ASSETS = {
 "appliance_washer":
  f'<rect x="6" y="2.8" width="20" height="26.4" rx="3" {_B}/>'
  '<path d="M6 9.2h20" stroke="#C3D0DC" stroke-width="1.3"/>'
  '<circle cx="10" cy="6" r="1.7" fill="#64748B"/><rect x="16.5" y="4.8" width="6.5" height="2.6" rx="1" fill="#38BDF8"/>'
  '<circle cx="16" cy="19" r="7.4" fill="#475569"/><circle cx="16" cy="19" r="5.9" fill="#7DD3FC"/>'
  '<path d="M11.5 21.5c2.4-2.2 4.6 1 7-1 1-.9 2-.4 2.8.6-1.6 2.6-8.2 2.8-9.8.4z" fill="#2563EB" opacity=".75"/>'
  '<path d="M12.2 15.2a5.4 5.4 0 0 1 3-2" stroke="#E0F2FE" stroke-width="1.6" fill="none" stroke-linecap="round"/>',
 "appliance_fridge":
  f'<rect x="9" y="2.5" width="14" height="27" rx="2.6" {_B}/>'
  '<path d="M9 11.5h14" stroke="#C3D0DC" stroke-width="1.3"/>'
  '<rect x="11" y="5.5" width="2" height="4" rx="1" fill="#64748B"/><rect x="11" y="13.5" width="2" height="6" rx="1" fill="#64748B"/>'
  '<rect x="16.8" y="5.2" width="4" height="4.6" rx="1" fill="#475569"/><rect x="17.8" y="6.2" width="2" height="1.6" rx=".6" fill="#38BDF8"/>'
  '<circle cx="19.5" cy="16" r="1.5" fill="#F59E0B"/><circle cx="17" cy="20.5" r="1.5" fill="#34D399"/><circle cx="20" cy="24" r="1.5" fill="#F472B6"/>',
 "appliance_ac":
  f'<rect x="2.8" y="6.5" width="26.4" height="11.5" rx="3.2" {_B}/>'
  '<path d="M5.5 14.8h21" stroke="#94A3B8" stroke-width="1.6" stroke-linecap="round"/>'
  '<path d="M6 11.2h13" stroke="#C3D0DC" stroke-width="1.4" stroke-linecap="round"/>'
  '<circle cx="25.2" cy="10.6" r="1.5" fill="#22C55E"/>'
  '<path d="M9 21.5c0 2.2-1.6 2.6-1.6 4.6M16 21.5c0 2.2-1.6 2.6-1.6 4.6M23 21.5c0 2.2-1.6 2.6-1.6 4.6" stroke="#38BDF8" stroke-width="1.9" fill="none" stroke-linecap="round"/>',
 "appliance_tv":
  '<rect x="2.8" y="5.5" width="26.4" height="17.5" rx="2.4" fill="#263746"/>'
  '<rect x="5" y="7.7" width="22" height="13.1" rx="1.4" fill="#38BDF8"/>'
  '<circle cx="21.5" cy="11" r="2.2" fill="#FDE68A"/>'
  '<path d="M5 20.8 12 13l4.5 4L20 14l7 6.8z" fill="#0E7490"/>'
  '<path d="M16 23v3.4M10.5 28.6h11" stroke="#475569" stroke-width="2.2" stroke-linecap="round"/>',
 "appliance_oven":
  f'<rect x="5.5" y="3" width="21" height="26" rx="2.6" {_B}/>'
  '<circle cx="10.5" cy="7" r="2" fill="#475569"/><circle cx="16" cy="7" r="2" fill="#475569"/><circle cx="21.5" cy="7" r="2" fill="#475569"/>'
  '<path d="M5.5 11h21" stroke="#C3D0DC" stroke-width="1.3"/>'
  '<rect x="8.5" y="13.5" width="15" height="2" rx="1" fill="#94A3B8"/>'
  '<rect x="8.5" y="17" width="15" height="9" rx="1.6" fill="#7C2D12"/>'
  '<rect x="10" y="18.6" width="12" height="5.8" rx="1.2" fill="#F97316" opacity=".9"/>'
  '<path d="M10 23.2h12" stroke="#FDBA74" stroke-width="1.4"/>',
 "appliance_microwave":
  f'<rect x="2.8" y="7" width="26.4" height="18" rx="2.6" {_B}/>'
  '<rect x="5.5" y="9.8" width="16" height="12.4" rx="1.6" fill="#334155"/>'
  '<rect x="7.2" y="11.5" width="12.6" height="9" rx="1.2" fill="#0F766E"/>'
  '<ellipse cx="13.5" cy="19" rx="4.6" ry="1.5" fill="#99F6E4"/>'
  '<rect x="23.6" y="9.8" width="3.8" height="2.8" rx=".8" fill="#38BDF8"/>'
  '<circle cx="24.6" cy="15.4" r="1" fill="#64748B"/><circle cx="26.8" cy="15.4" r="1" fill="#64748B"/>'
  '<circle cx="24.6" cy="18.6" r="1" fill="#64748B"/><circle cx="26.8" cy="18.6" r="1" fill="#F59E0B"/>'
  '<path d="M7 27.8h3M22 27.8h3" stroke="#64748B" stroke-width="2" stroke-linecap="round"/>',
 "appliance_robot_vacuum":
  '<ellipse cx="16" cy="20.5" rx="12.5" ry="7.6" fill="#475569"/>'
  '<ellipse cx="16" cy="18.6" rx="12.5" ry="7.6" fill="#E8EEF3" stroke="#8FA3B5" stroke-width="1.3"/>'
  '<path d="M4.8 20.5a12.5 7.6 0 0 0 22.4 0" fill="none" stroke="#38BDF8" stroke-width="2"/>'
  '<circle cx="16" cy="15.8" r="3.6" fill="#334155"/><circle cx="16" cy="15.8" r="1.7" fill="#38BDF8"/>'
  '<circle cx="9.5" cy="20.8" r="1.3" fill="#94A3B8"/><circle cx="22.5" cy="20.8" r="1.3" fill="#F59E0B"/>'
  '<path d="M7 8.5a11 11 0 0 1 6-2.4" stroke="#BAE6FD" stroke-width="2" fill="none" stroke-linecap="round"/>',
 "appliance_vacuum":
  '<path d="M13 3.5v13" stroke="#64748B" stroke-width="2.4" stroke-linecap="round"/>'
  '<path d="M13 3.5h4.5" stroke="#64748B" stroke-width="2.4" stroke-linecap="round"/>'
  f'<rect x="8.5" y="14" width="9" height="10.5" rx="3" {_B}/>'
  '<rect x="11" y="17" width="4" height="5" rx="1.4" fill="#38BDF8"/>'
  '<path d="M17.5 17c4.5.8 5.5 4 4.6 8.2" stroke="#94A3B8" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
  '<rect x="4.5" y="25.5" width="19" height="3.6" rx="1.8" fill="#475569"/>'
  '<circle cx="9" cy="27.3" r="1.1" fill="#E2E8F0"/><circle cx="19" cy="27.3" r="1.1" fill="#E2E8F0"/>',
 "appliance_coffee_machine":
  f'<rect x="7" y="3" width="18" height="17" rx="2.6" {_B}/>'
  '<rect x="9.5" y="5.5" width="13" height="3.4" rx="1.2" fill="#475569"/>'
  '<circle cx="21.8" cy="7.2" r="1.1" fill="#22C55E"/>'
  '<path d="M11 12.5h10l-1.6 3.4h-6.8z" fill="#64748B"/>'
  '<path d="M16 15.9v2.4" stroke="#92400E" stroke-width="2" stroke-linecap="round"/>'
  '<path d="M11.5 20.5h9l-1 5.4a2 2 0 0 1-2 1.6h-3a2 2 0 0 1-2-1.6z" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.3"/>'
  '<path d="M20.5 21.6h1.6a2.2 2.2 0 0 1 0 4.4h-2" fill="none" stroke="#94A3B8" stroke-width="1.5"/>'
  '<path d="M12.8 22.4h6.4" stroke="#B45309" stroke-width="1.8" stroke-linecap="round"/>',
 "appliance_purifier":
  f'<rect x="9" y="2.8" width="14" height="26.4" rx="4" {_B}/>'
  '<circle cx="16" cy="13.5" r="5.6" fill="#E0F2FE" stroke="#94A3B8" stroke-width="1.3"/>'
  '<path d="M16 13.5c.4-2.8 2.2-4 4.2-3.8-.3 2.2-1.8 3.6-4.2 3.8zM16 13.5c2.6 1.2 3.2 3.2 2.4 5-2-.9-2.8-2.7-2.4-5zM16 13.5c-2.8.6-4.8-.6-5.4-2.6 2.2-.5 4.2.5 5.4 2.6z" fill="#38BDF8"/>'
  '<circle cx="16" cy="13.5" r="1.5" fill="#0369A1"/>'
  '<path d="M12.5 23.5h7M12.5 26h7" stroke="#C3D0DC" stroke-width="1.6" stroke-linecap="round"/>'
  '<circle cx="16" cy="5.8" r="1.2" fill="#22C55E"/>',
 "appliance_water_purifier":
  f'<rect x="5" y="8" width="22" height="19" rx="2.6" {_B}/>'
  '<path d="M16 8V5.2a2.4 2.4 0 0 1 4.8 0" fill="none" stroke="#64748B" stroke-width="2.2" stroke-linecap="round"/>'
  '<rect x="8" y="12" width="4.4" height="11" rx="2" fill="#7DD3FC"/>'
  '<rect x="13.8" y="12" width="4.4" height="11" rx="2" fill="#38BDF8"/>'
  '<rect x="19.6" y="12" width="4.4" height="11" rx="2" fill="#0EA5E9"/>'
  '<path d="M8 16h16" stroke="#E0F2FE" stroke-width="1.4"/>'
  '<path d="M23.5 24.8c.9 1.2 1.5 2 1.5 2.8a1.6 1.6 0 1 1-3.2 0c0-.8.7-1.6 1.7-2.8z" fill="#0284C7"/>',
 "appliance_water_heater":
  '<path d="M12 5.5V3M20 5.5V3" stroke="#64748B" stroke-width="2.4" stroke-linecap="round"/>'
  f'<rect x="9" y="5.5" width="14" height="23.5" rx="5" {_B}/>'
  '<circle cx="16" cy="12.5" r="3.4" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.3"/>'
  '<path d="M16 12.5 18 10.8" stroke="#DC2626" stroke-width="1.7" stroke-linecap="round"/>'
  '<path d="M16 19.2c1.7 2 2.8 3.4 2.8 4.9a2.9 2.9 0 1 1-5.6 0c0-1.5 1.1-2.9 2.8-4.9z" fill="#F97316"/>'
  '<path d="M16 22.6c.8 1 1.3 1.7 1.3 2.4a1.4 1.4 0 1 1-2.6 0c0-.7.5-1.4 1.3-2.4z" fill="#FBBF24"/>',
 "appliance_dishwasher":
  f'<rect x="6" y="2.8" width="20" height="26.4" rx="3" {_B}/>'
  '<rect x="8.5" y="5" width="7" height="2.6" rx="1" fill="#38BDF8"/>'
  '<circle cx="19.5" cy="6.3" r="1.2" fill="#64748B"/><circle cx="22.8" cy="6.3" r="1.2" fill="#22C55E"/>'
  '<path d="M6 10h20" stroke="#C3D0DC" stroke-width="1.3"/>'
  '<rect x="9.5" y="12.2" width="13" height="2" rx="1" fill="#94A3B8"/>'
  '<circle cx="13" cy="20.5" r="4.4" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.4"/>'
  '<circle cx="13" cy="20.5" r="2.4" fill="#E0F2FE"/>'
  '<path d="M20.5 16.8v7.4M23 16.8v7.4" stroke="#94A3B8" stroke-width="1.6" stroke-linecap="round"/>',
 "appliance_dryer":
  f'<rect x="6" y="2.8" width="20" height="26.4" rx="3" {_B}/>'
  '<path d="M6 9.2h20" stroke="#C3D0DC" stroke-width="1.3"/>'
  '<circle cx="10" cy="6" r="1.7" fill="#64748B"/><rect x="16.5" y="4.8" width="6.5" height="2.6" rx="1" fill="#FB923C"/>'
  '<circle cx="16" cy="19" r="7.4" fill="#475569"/><circle cx="16" cy="19" r="5.9" fill="#FFEDD5"/>'
  '<path d="M12.6 16.2 14.4 15l1.6 1.2 1.6-1.2 1.8 1.2-1.2 1.8v4.2h-4.4V18z" fill="#F97316"/>'
  '<path d="M11 25.8c1.4-1 2.2.8 3.6-.2M17.4 25.8c1.4-1 2.2.8 3.6-.2" stroke="#FB923C" stroke-width="1.5" fill="none" stroke-linecap="round"/>',
 "appliance_range_hood":
  '<rect x="13.5" y="2.8" width="5" height="7" fill="#CBD5E1" stroke="#8FA3B5" stroke-width="1.2"/>'
  '<path d="M13.5 9.8h5l7.5 8.2H6z" fill="#E8EEF3" stroke="#8FA3B5" stroke-width="1.3" stroke-linejoin="round"/>'
  '<rect x="4.5" y="18" width="23" height="3.4" rx="1.4" fill="#475569"/>'
  '<path d="M8 19.7h16" stroke="#94A3B8" stroke-width="1.3"/>'
  '<circle cx="24.5" cy="19.7" r="1" fill="#22C55E"/>'
  '<path d="M11 26.5c0-1.6 1.4-1.8 1.4-3.4M16 26.5c0-1.6 1.4-1.8 1.4-3.4M21 26.5c0-1.6 1.4-1.8 1.4-3.4" stroke="#94A3B8" stroke-width="1.7" fill="none" stroke-linecap="round"/>',
 "appliance_ac_filter":
  f'<rect x="4" y="6" width="24" height="20" rx="2.4" {_B}/>'
  '<path d="M8.5 6v20M12.5 6v20M16.5 6v20M20.5 6v20M24.5 6v20" stroke="#BAE6FD" stroke-width="2.2"/>'
  '<circle cx="16" cy="16" r="5" fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.3"/>'
  '<path d="M16 16c.3-2.4 1.9-3.4 3.6-3.2-.2 1.9-1.5 3-3.6 3.2zM16 16c2.2 1 2.7 2.7 2 4.2-1.7-.7-2.4-2.3-2-4.2zM16 16c-2.4.5-4-.5-4.6-2.2 1.9-.4 3.6.4 4.6 2.2z" fill="#38BDF8"/>'
  '<circle cx="16" cy="16" r="1.3" fill="#0369A1"/>',
}
# icon key -> appliance asset (aliases keep old stored keys working)
APPLIANCE_MAP = {
 "washer": "appliance_washer", "fridge": "appliance_fridge", "ac": "appliance_ac",
 "tv": "appliance_tv", "oven": "appliance_oven", "microwave": "appliance_microwave",
 "robot": "appliance_robot_vacuum", "robot_vacuum": "appliance_robot_vacuum",
 "vacuum": "appliance_vacuum", "coffee": "appliance_coffee_machine",
 "coffee_machine": "appliance_coffee_machine", "purifier": "appliance_purifier",
 "water_purifier": "appliance_water_purifier", "heater": "appliance_water_heater",
 "water_heater": "appliance_water_heater", "dishwasher": "appliance_dishwasher",
 "dryer": "appliance_dryer", "range_hood": "appliance_range_hood",
 "ac_filter": "appliance_ac_filter",
}

def slug(name):
    return re.sub(r"[^a-z0-9-]+", "_", name.lower()).strip("_")

def fetch(name):
    if "/" in name:  # skin-tone asset: use Default variant
        base = name.split("/")[0]
        url = BASE + urllib.parse.quote(name) + "/Flat/" + slug(base) + "_flat_default.svg"
    else:
        url = BASE + urllib.parse.quote(name) + "/Flat/" + slug(name) + "_flat.svg"
    with urllib.request.urlopen(url, timeout=30) as r:
        svg = r.read().decode()
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S)
    svg = re.sub(r">\s+<", "><", svg).strip()
    # keep only inner content; frontend wraps with its own <svg viewBox>
    m = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S)
    assert m, name
    return m.group(1)

def main():
    assets = {}
    html0 = (ROOT / "app/index.html").read_text()
    m0 = re.search(r"const EMOJI_ASSETS=(\{.*?\});\nconst EMOJI_KEY=", html0, re.S)
    if m0:
        assets = json.loads(m0.group(1))  # reuse already-embedded assets
    for name in sorted(set(EMOJI_MAP.values())):
        if slug(name) in assets:
            continue
        assets[slug(name)] = fetch(name)
        print("ok", name, len(assets[slug(name)]))
    key2asset = {k: slug(v) for k, v in EMOJI_MAP.items()}
    key2asset.update(APPLIANCE_MAP)
    assets.update(APPLIANCE_ASSETS)
    # prune assets no key references any more (e.g. old bubbles/ice/snowflake)
    assets = {k: assets[k] for k in sorted(set(key2asset.values()))}
    snippet = ("/*EMOJI-BEGIN*/\n"
        "/* Colour icons: Microsoft Fluent Emoji (Flat), MIT License,\n"
        "   Copyright (c) Microsoft Corporation. https://github.com/microsoft/fluentui-emoji\n"
        "   Home appliances are original self-drawn real-object SVGs (no emoji\n"
        "   approximations). Inlined by scripts/build_emoji_icons.py; zero external requests. */\n"
        "const EMOJI_ASSETS=" + json.dumps(assets, ensure_ascii=False, separators=(",", ":")) + ";\n"
        "const EMOJI_KEY=" + json.dumps(key2asset, separators=(",", ":")) + ";\n"
        "function emojiSvg(key){const a=EMOJI_ASSETS[EMOJI_KEY[key]||EMOJI_KEY.spark];\n"
        "return `<svg viewBox=\"0 0 32 32\" role=\"img\" aria-hidden=\"true\">${a}</svg>`}\n"
        "/*EMOJI-END*/")
    html_path = ROOT / "app/index.html"
    html = html_path.read_text()
    if "/*EMOJI-BEGIN*/" in html:
        html = re.sub(r"/\*EMOJI-BEGIN\*/.*?/\*EMOJI-END\*/", lambda _: snippet, html, flags=re.S)
    else:
        marker = "/* ---- Icon system:"
        assert marker in html
        html = html.replace(marker, snippet + "\n" + marker, 1)
    html_path.write_text(html)
    (ROOT / "assets/emoji-manifest.json").write_text(json.dumps(
        {"source": "Microsoft Fluent Emoji (Flat) + original appliance SVGs",
         "license": "MIT",
         "copyright": "Copyright (c) Microsoft Corporation",
         "url": "https://github.com/microsoft/fluentui-emoji",
         "keys": {**EMOJI_MAP, **APPLIANCE_MAP},
         "appliance_keys": APPLIANCE_MAP,
         "unique_assets": len(assets)},
        ensure_ascii=False, indent=1))
    print(f"embedded {len(key2asset)} keys / {len(assets)} unique assets, "
          f"snippet {len(snippet)//1024}KB, index.html {len(html)//1024}KB")

if __name__ == "__main__":
    main()
