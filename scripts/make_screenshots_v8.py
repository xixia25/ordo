#!/usr/bin/env python3
"""PIL mock screenshots v8 (not browser captures) with real Fluent Emoji 3D PNGs.
Emoji: Microsoft Fluent Emoji, MIT License, Copyright (c) Microsoft Corporation.
Web UI itself embeds the Flat SVG subset; 3D PNGs here only rasterise the mock."""
import io, os, re, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
if not os.path.exists(R):
    R = B
def f(sz, bold=False):
    return ImageFont.truetype(B if bold else R, sz, index=2)  # Noto Sans CJK SC (index 0 is JP glyphs)
CANVAS, PAPER, INK, SUB, WARM, HONEY = "#E8EAEC", "#FAFAF8", "#20262D", "#7C858F", "#F2F1EA", "#C87D14"
TILES = {"teal": "#E4F4F6", "blue": "#E6F0FA", "green": "#E5F5EE", "rose": "#FBECE9",
         "amber": "#FDF2E3", "violet": "#EFE9FB", "slate": "#EDEEF0", "orange": "#FDEEE3"}
_cache = {}
def emoji(name, size):
    if name not in _cache:
        slug = re.sub(r"[^a-z0-9-]+", "_", name.lower()).strip("_")
        if "/" in name:
            url = ("https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/"
                   + urllib.parse.quote(name) + "/3D/" + slug.split("_default")[0] + "_3d_default.png")
        else:
            url = ("https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/"
                   + urllib.parse.quote(name) + "/3D/" + slug + "_3d.png")
        with urllib.request.urlopen(url, timeout=30) as r:
            _cache[name] = Image.open(io.BytesIO(r.read())).convert("RGBA")
    return _cache[name].resize((size, size), Image.LANCZOS)

def base(active):
    im = Image.new("RGB", (1280, 720), CANVAS); d = ImageDraw.Draw(im)
    d.rounded_rectangle([212, 12, 1268, 708], 24, fill=PAPER)
    d.text((36, 34), "物序", font=f(26, True), fill=INK)
    d.text((36, 68), "万物有序", font=f(13), fill=SUB)
    for i, name in enumerate(["概览", "器物", "订阅与账单", "日常", "设置"]):
        y = 120 + i * 52
        if name == active:
            d.rounded_rectangle([18, y - 8, 190, y + 34], 21, fill="#F5F6F7")
        d.text((36, y), name, font=f(16, name == active), fill=INK if name == active else SUB)
    return im, d

def tile(im, d, x, y, asset, color, s=40):
    d.rounded_rectangle([x, y, x + s, y + s], 11, fill=TILES[color])
    e = emoji(asset, int(s * 0.82))
    im.paste(e, (x + (s - e.width) // 2, y + (s - e.height) // 2), e)

def row(im, d, x, y, w, asset, color, name, meta, pill, check=False):
    if check:
        d.ellipse([x, y + 9, x + 22, y + 31], outline=SUB, width=2); x += 34; w -= 34
    tile(im, d, x, y, asset, color)
    d.text((x + 54, y + 1), name, font=f(16, True), fill=INK)
    d.text((x + 54, y + 24), meta, font=f(12), fill=SUB)
    tw = d.textlength(pill, font=f(12))
    d.rounded_rectangle([x + w - tw - 24, y + 8, x + w, y + 32], 12, fill=WARM)
    d.text((x + w - tw - 12, y + 20), pill, font=f(12), fill=SUB, anchor="lm")
    d.line([x, y + 54, x + w, y + 54], fill="#E4E6E8")

# 1 overview
im, d = base("概览")
d.text((260, 44), "概览", font=f(30, True), fill=INK)
d.rounded_rectangle([260, 104, 790, 294], 20, fill="#55606B")
d.text((288, 128), "器物总值", font=f(13), fill="#D8DDE2")
d.text((288, 156), "¥14,648", font=f(44, True), fill="#F8F9FA")
d.text((288, 248), "4 件在保 · 日均持有成本 ¥38.20", font=f(14), fill="#D8DDE2")
d.rounded_rectangle([810, 104, 1220, 294], 20, fill=WARM)
d.text((838, 128), "本月订阅与账单", font=f(13), fill=SUB)
d.text((838, 156), "¥328", font=f(36, True), fill=HONEY)
row(im, d, 838, 216, 354, "Antenna bars", "blue", "宽带", "", "¥100")
d.text((260, 330), "未来 30 天", font=f(17, True), fill=INK)
rows = [("Bathtub", "teal", "给宠物洗澡", "日常提醒 · 2026-12-24", "2 天后"),
        ("Antenna bars", "blue", "宽带", "账单到期 · 2026-12-25", "3 天后"),
        ("Potable water", "blue", "换净水器滤芯", "日常提醒 · 2026-12-28", "6 天后"),
        ("Bubbles", "green", "洗衣机", "保修到期 · 2027-01-02", "11 天后"),
        ("Birthday cake", "rose", "妈妈生日", "日常提醒 · 2027-01-05", "14 天后")]
for i, r in enumerate(rows):
    row(im, d, 260, 366 + i * 62, 960, *r)
im.save(ROOT / "assets/ordo-overview-v8.png")

# 2 routines
im, d = base("日常")
d.text((260, 44), "日常", font=f(30, True), fill=INK)
d.rounded_rectangle([1020, 44, 1120, 84], 20, fill=WARM)
d.text((1070, 64), "模板库", font=f(15, True), fill=INK, anchor="mm")
d.ellipse([1144, 42, 1188, 86], fill="#5B6672")
d.text((1166, 64), "+", font=f(24, True), fill="white", anchor="mm")
for i, t in enumerate(["全部", "未分类", "宠物", "健康", "类目管理"]):
    x = 260 + i * 110
    d.text((x, 112), t, font=f(15, i == 0), fill=INK if i == 0 else SUB)
    if i == 0: d.line([x, 140, x + 34, 140], fill="#5B6672", width=3)
y = 168
for title, items in [("逾期与今日", [("Bathtub", "teal", "给宠物洗澡", "完成后顺延 · 每 14 天 · 今天", "今天"),
                                     ("Potted plant", "green", "给绿植浇水", "完成后顺延 · 每 3 天 · 已逾期 1 天", "已逾期 1 天")]),
                     ("未来 7 天", [("Potable water", "blue", "换净水器滤芯", "完成后顺延 · 每 3 个月", "6 天后"),
                                     ("Tooth", "blue", "洗牙", "完成后顺延 · 每 6 个月", "7 天后")]),
                     ("更晚", [("Toolbox", "slate", "车辆保养", "完成后顺延 · 每 6 个月", "42 天后")])]:
    d.text((260, y), title, font=f(16, True), fill=INK); y += 36
    for r in items:
        row(im, d, 260, y, 900, *r, check=True); y += 62
    y += 22
im.save(ROOT / "assets/ordo-routine-v8.png")

# 3 template library
im, d = base("日常")
d.text((260, 44), "日常模板库", font=f(30, True), fill=INK)
d.text((260, 92), "72 个预设 · 10 个领域 · 每个模板专属彩色表情 · 一键预填可改", font=f(14), fill=SUB)
for i, t in enumerate(["全部领域", "宠物", "健康", "车辆", "房屋维护", "证件", "绿植", "人情往来"]):
    x = 260 + i * 112
    d.text((x, 132), t, font=f(15, i == 1), fill=INK if i == 1 else SUB)
tpl = [("Bathtub", "teal", "给宠物洗澡", "每 14 天"), ("Microbe", "green", "宠物体内驱虫", "每 3 个月"),
       ("Syringe", "rose", "宠物疫苗", "每年"), ("Nail polish/Default", "amber", "给宠物剪指甲", "每 3 周"),
       ("Hospital", "rose", "年度体检", "每年"), ("Tooth", "blue", "洗牙", "每 6 个月"),
       ("Toolbox", "slate", "车辆保养", "每 6 个月"), ("Potable water", "blue", "换净水器滤芯", "每 3 个月"),
       ("Snowflake", "teal", "清洗空调", "每 6 个月"), ("Passport control", "blue", "护照到期", "单次 · 提前 180 天"),
       ("Potted plant", "green", "给绿植浇水", "每 3 天"), ("Birthday cake", "rose", "生日提醒", "每年")]
for i, (a, c, name, meta) in enumerate(tpl):
    x, y = 260 + (i % 3) * 322, 186 + (i // 3) * 112
    d.rounded_rectangle([x, y, x + 300, y + 92], 16, fill=WARM)
    tile(im, d, x + 18, y + 26, a, c)
    d.text((x + 72, y + 24), name, font=f(16, True), fill=INK)
    d.text((x + 72, y + 50), meta, font=f(12), fill=SUB)
im.save(ROOT / "assets/ordo-templates-v8.png")
print("saved v8 screenshots (PIL mock with Fluent Emoji 3D, not browser captures)")
