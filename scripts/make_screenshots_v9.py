#!/usr/bin/env python3
"""PIL mock screenshots v9 (not browser captures), Simplified-Chinese glyphs.

Appliances are drawn as real objects (washer/fridge/AC/...) mirroring the
self-drawn colour SVG appliance icons in app/index.html; other icons use
Microsoft Fluent Emoji 3D PNGs (MIT, Copyright (c) Microsoft Corporation).
Web UI itself embeds Flat SVG + appliance SVG subset, zero external."""
import io, os, re, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
if not os.path.exists(R):
    R = B
def f(sz, bold=False):
    return ImageFont.truetype(B if bold else R, sz, index=2)  # Noto Sans CJK SC
CANVAS, PAPER, INK, SUB, WARM, HONEY = "#E8EAEC", "#FAFAF8", "#20262D", "#7C858F", "#F2F1EA", "#C87D14"
TILES = {"teal": "#E4F4F6", "blue": "#E6F0FA", "green": "#E5F5EE", "rose": "#FBECE9",
         "amber": "#FDF2E3", "violet": "#EFE9FB", "slate": "#EDEEF0", "orange": "#FDEEE3"}
_cache = {}
def emoji(name, size):
    if name not in _cache:
        slug = re.sub(r"[^a-z0-9-]+", "_", name.lower()).strip("_")
        url = ("https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/"
               + urllib.parse.quote(name) + "/3D/" + slug + "_3d.png")
        with urllib.request.urlopen(url, timeout=30) as r:
            _cache[name] = Image.open(io.BytesIO(r.read())).convert("RGBA")
    return _cache[name].resize((size, size), Image.LANCZOS)

# --- real-object appliance drawing (32-unit grid, scaled) ---
def appliance(d, kind, x, y, s):
    u = s / 32.0
    def X(v): return x + v * u
    def Y(v): return y + v * u
    def rr(box, rad, **kw):
        rad = min(rad * u, ((box[2] - box[0]) * u - 2) / 2, ((box[3] - box[1]) * u - 2) / 2)
        d.rounded_rectangle([X(box[0]), Y(box[1]), X(box[2]), Y(box[3])], max(0, rad), **kw)
    def el(box, **kw): d.ellipse([X(box[0]), Y(box[1]), X(box[2]), Y(box[3])], **kw)
    def ln(pts, fill, w=1.6): d.line([(X(a), Y(b)) for a, b in pts], fill=fill, width=max(1, int(w * u)))
    BODY, OUT, DARK, BLUE, SKY = "#EDF2F7", "#8FA3B5", "#475569", "#38BDF8", "#7DD3FC"
    if kind in ("washer", "dryer", "dishwasher"):
        rr([6, 2.8, 26, 29.2], 3, fill=BODY, outline=OUT, width=max(1, int(u)))
        ln([(6, 9.2), (26, 9.2)], "#C3D0DC", 1.3)
        el([8.3, 4.3, 11.7, 7.7], fill="#64748B")
        rr([16.5, 4.8, 23, 7.4], 1, fill=BLUE if kind != "dryer" else "#FB923C")
        if kind == "dishwasher":
            rr([9.5, 12.2, 22.5, 14.2], 1, fill="#94A3B8")
            el([8.6, 16.1, 17.4, 24.9], fill="#FFFFFF", outline="#94A3B8", width=max(1, int(u)))
            el([10.6, 18.1, 15.4, 22.9], fill="#E0F2FE")
            ln([(20.5, 16.8), (20.5, 24.2)], "#94A3B8"); ln([(23, 16.8), (23, 24.2)], "#94A3B8")
        else:
            el([8.6, 11.6, 23.4, 26.4], fill=DARK)
            el([10.1, 13.1, 21.9, 24.9], fill=SKY if kind == "washer" else "#FFEDD5")
            if kind == "washer":
                d.polygon([(X(11.5), Y(21.5)), (X(14), Y(19.8)), (X(16.5), Y(21.2)),
                           (X(19), Y(19.8)), (X(21), Y(21)), (X(19.5), Y(23.8)), (X(13), Y(23.8))], fill="#2563EB")
            else:
                d.polygon([(X(12.6), Y(16.2)), (X(14.4), Y(15)), (X(16), Y(16.2)), (X(17.6), Y(15)),
                           (X(19.4), Y(16.2)), (X(18.2), Y(18)), (X(18.2), Y(22.2)), (X(13.8), Y(22.2)),
                           (X(13.8), Y(18))], fill="#F97316")
    elif kind == "fridge":
        rr([9, 2.5, 23, 29.5], 2.6, fill=BODY, outline=OUT, width=max(1, int(u)))
        ln([(9, 11.5), (23, 11.5)], "#C3D0DC", 1.3)
        rr([11, 5.5, 13, 9.5], 1, fill="#64748B"); rr([11, 13.5, 13, 19.5], 1, fill="#64748B")
        rr([16.8, 5.2, 20.8, 9.8], 1, fill=DARK); rr([17.8, 6.2, 19.8, 7.8], .6, fill=BLUE)
        for cx, cy, c in [(19.5, 16, "#F59E0B"), (17, 20.5, "#34D399"), (20, 24, "#F472B6")]:
            el([cx - 1.5, cy - 1.5, cx + 1.5, cy + 1.5], fill=c)
    elif kind == "ac":
        rr([2.8, 6.5, 29.2, 18], 3.2, fill=BODY, outline=OUT, width=max(1, int(u)))
        ln([(5.5, 14.8), (26.5, 14.8)], "#94A3B8", 1.6); ln([(6, 11.2), (19, 11.2)], "#C3D0DC", 1.4)
        el([23.7, 9.1, 26.7, 12.1], fill="#22C55E")
        for cx in (9, 16, 23):
            d.arc([X(cx - 2.2), Y(20), X(cx + 1), Y(27)], 300, 140, fill=BLUE, width=max(1, int(1.9 * u)))
    elif kind == "tv":
        rr([2.8, 5.5, 29.2, 23], 2.4, fill="#263746")
        rr([5, 7.7, 27, 20.8], 1.4, fill=BLUE)
        el([19.3, 8.8, 23.7, 13.2], fill="#FDE68A")
        d.polygon([(X(5), Y(20.8)), (X(12), Y(13)), (X(16.5), Y(17)), (X(20), Y(14)), (X(27), Y(20.8))], fill="#0E7490")
        ln([(16, 23), (16, 26.4)], DARK, 2.2); ln([(10.5, 28.6), (21.5, 28.6)], DARK, 2.2)
    elif kind == "oven":
        rr([5.5, 3, 26.5, 29], 2.6, fill=BODY, outline=OUT, width=max(1, int(u)))
        for cx in (10.5, 16, 21.5): el([cx - 2, 5, cx + 2, 9], fill=DARK)
        ln([(5.5, 11), (26.5, 11)], "#C3D0DC", 1.3)
        rr([8.5, 13.5, 23.5, 15.5], 1, fill="#94A3B8")
        rr([8.5, 17, 23.5, 26], 1.6, fill="#7C2D12"); rr([10, 18.6, 22, 24.4], 1.2, fill="#F97316")
    elif kind == "microwave":
        rr([2.8, 7, 29.2, 25], 2.6, fill=BODY, outline=OUT, width=max(1, int(u)))
        rr([5.5, 9.8, 21.5, 22.2], 1.6, fill="#334155"); rr([7.2, 11.5, 19.8, 20.5], 1.2, fill="#0F766E")
        el([8.9, 17.5, 18.1, 20.5], fill="#99F6E4")
        rr([23.6, 9.8, 27.4, 12.6], .8, fill=BLUE)
        for cx, cy, c in [(24.6, 15.4, "#64748B"), (26.8, 15.4, "#64748B"),
                          (24.6, 18.6, "#64748B"), (26.8, 18.6, "#F59E0B")]:
            el([cx - 1, cy - 1, cx + 1, cy + 1], fill=c)
    elif kind == "robot":
        el([3.5, 12.9, 28.5, 28.1], fill=DARK)
        el([3.5, 11, 28.5, 26.2], fill="#E8EEF3", outline=OUT, width=max(1, int(u)))
        d.arc([X(3.5), Y(11), X(28.5), Y(26.2)], 20, 160, fill=BLUE, width=max(1, int(2 * u)))
        el([12.4, 12.2, 19.6, 19.4], fill="#334155"); el([14.3, 14.1, 17.7, 17.5], fill=BLUE)
        el([8.2, 19.5, 10.8, 22.1], fill="#94A3B8"); el([21.2, 19.5, 23.8, 22.1], fill="#F59E0B")
    elif kind == "vacuum":
        ln([(13, 3.5), (13, 16)], "#64748B", 2.4); ln([(13, 3.5), (17.5, 3.5)], "#64748B", 2.4)
        rr([8.5, 14, 17.5, 24.5], 3, fill=BODY, outline=OUT, width=max(1, int(u)))
        rr([11, 17, 15, 22], 1.4, fill=BLUE)
        d.arc([X(16), Y(15.5), X(24.5), Y(27)], 300, 90, fill="#94A3B8", width=max(1, int(2.2 * u)))
        rr([4.5, 25.5, 23.5, 29.1], 1.8, fill=DARK)
    elif kind == "coffee_machine":
        rr([7, 3, 25, 20], 2.6, fill=BODY, outline=OUT, width=max(1, int(u)))
        rr([9.5, 5.5, 22.5, 8.9], 1.2, fill=DARK); el([20.7, 6.1, 22.9, 8.3], fill="#22C55E")
        d.polygon([(X(11), Y(12.5)), (X(21), Y(12.5)), (X(19.4), Y(15.9)), (X(12.6), Y(15.9))], fill="#64748B")
        ln([(16, 15.9), (16, 18.3)], "#92400E", 2)
        d.polygon([(X(11.5), Y(20.5)), (X(20.5), Y(20.5)), (X(19.5), Y(26.4)), (X(12.5), Y(26.4))],
                  fill="#FFFFFF", outline="#94A3B8")
        ln([(12.8, 22.4), (19.2, 22.4)], "#B45309", 1.8)
    elif kind == "purifier":
        rr([9, 2.8, 23, 29.2], 4, fill=BODY, outline=OUT, width=max(1, int(u)))
        el([10.4, 7.9, 21.6, 19.1], fill="#E0F2FE", outline="#94A3B8", width=max(1, int(u)))
        for a0 in (0, 120, 240):
            d.pieslice([X(11.6), Y(9.1), X(20.4), Y(17.9)], a0, a0 + 70, fill=BLUE)
        el([14.5, 12, 17.5, 15], fill="#0369A1")
        ln([(12.5, 23.5), (19.5, 23.5)], "#C3D0DC", 1.6); ln([(12.5, 26), (19.5, 26)], "#C3D0DC", 1.6)
        el([14.8, 4.6, 17.2, 7], fill="#22C55E")
    elif kind == "water_purifier":
        rr([5, 8, 27, 27], 2.6, fill=BODY, outline=OUT, width=max(1, int(u)))
        d.arc([X(14), Y(2.8), X(20.8), Y(9.6)], 180, 360, fill="#64748B", width=max(1, int(2.2 * u)))
        for i, c in enumerate(["#7DD3FC", "#38BDF8", "#0EA5E9"]):
            rr([8 + i * 5.8, 12, 12.4 + i * 5.8, 23], 2, fill=c)
        ln([(8, 16), (24, 16)], "#E0F2FE", 1.4)
    elif kind == "water_heater":
        ln([(12, 5.5), (12, 3)], "#64748B", 2.4); ln([(20, 5.5), (20, 3)], "#64748B", 2.4)
        rr([9, 5.5, 23, 29], 5, fill=BODY, outline=OUT, width=max(1, int(u)))
        el([12.6, 9.1, 19.4, 15.9], fill="#FFFFFF", outline="#94A3B8", width=max(1, int(u)))
        ln([(16, 12.5), (18, 10.8)], "#DC2626", 1.7)
        d.polygon([(X(16), Y(18.6)), (X(19), Y(22.6)), (X(18), Y(26.4)), (X(14), Y(26.4)), (X(13), Y(22.6))], fill="#F97316")
        d.polygon([(X(16), Y(22.2)), (X(17.5), Y(24.4)), (X(16.8), Y(26.2)), (X(15.2), Y(26.2)), (X(14.5), Y(24.4))], fill="#FBBF24")
    elif kind == "range_hood":
        rr([13.5, 2.8, 18.5, 9.8], .5, fill="#CBD5E1", outline=OUT, width=max(1, int(u)))
        d.polygon([(X(13.5), Y(9.8)), (X(18.5), Y(9.8)), (X(26), Y(18)), (X(6), Y(18))],
                  fill="#E8EEF3", outline=OUT)
        rr([4.5, 18, 27.5, 21.4], 1.4, fill=DARK); ln([(8, 19.7), (24, 19.7)], "#94A3B8", 1.3)
        el([23.5, 18.7, 25.5, 20.7], fill="#22C55E")
        for cx in (11, 16, 21):
            d.arc([X(cx - 1.6), Y(22), X(cx + 1.2), Y(27.5)], 300, 140, fill="#94A3B8", width=max(1, int(1.7 * u)))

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
    if asset.startswith("app:"):
        appliance(d, asset[4:], x + s * 0.07, y + s * 0.07, s * 0.86)
    else:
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

# 1 overview: appliances as real objects in the 30-day stream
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
        ("app:washer", "blue", "洗衣机", "保修到期 · 2027-01-02", "11 天后"),
        ("app:fridge", "teal", "冰箱", "保修到期 · 2027-01-06", "15 天后"),
        ("app:ac", "blue", "清洗空调", "日常提醒 · 2027-01-08", "17 天后"),
        ("Birthday cake", "rose", "妈妈生日", "日常提醒 · 2027-01-05", "14 天后")]
for i, r in enumerate(rows):
    row(im, d, 260, 366 + i * 62, 960, *r)
im.save(ROOT / "assets/ordo-overview-v9.png")

# 2 items: appliance grid, every appliance drawn as itself
im, d = base("器物")
d.text((260, 44), "器物", font=f(30, True), fill=INK)
d.text((260, 92), "家用电器 · 实物小标签图标，一眼认出是什么", font=f(14), fill=SUB)
apps = [("washer", "洗衣机", "blue"), ("dryer", "烘干机", "orange"), ("dishwasher", "洗碗机", "teal"),
        ("fridge", "冰箱", "teal"), ("ac", "空调", "blue"), ("tv", "电视", "violet"),
        ("oven", "烤箱", "orange"), ("microwave", "微波炉", "green"), ("range_hood", "油烟机", "slate"),
        ("robot", "扫地机", "slate"), ("vacuum", "吸尘器", "violet"), ("coffee_machine", "咖啡机", "amber"),
        ("purifier", "空气净化器", "blue"), ("water_purifier", "净水器", "teal"), ("water_heater", "热水器", "rose")]
for i, (kind, name, c) in enumerate(apps):
    x, y = 260 + (i % 3) * 322, 140 + (i // 3) * 104
    d.rounded_rectangle([x, y, x + 300, y + 88], 16, fill=WARM)
    tile(im, d, x + 18, y + 16, "app:" + kind, c, s=56)
    d.text((x + 92, y + 24), name, font=f(17, True), fill=INK)
    d.text((x + 92, y + 52), "在保 · 剩 161 天", font=f(12), fill=SUB)
im.save(ROOT / "assets/ordo-items-v9.png")

# 3 template library: appliance templates use real-object icons
im, d = base("日常")
d.text((260, 44), "日常模板库", font=f(30, True), fill=INK)
d.text((260, 92), "72 个预设 · 10 个领域 · 电器模板用实物图标 · 一键预填可改", font=f(14), fill=SUB)
for i, t in enumerate(["全部领域", "宠物", "健康", "车辆", "房屋维护", "证件", "绿植", "人情往来"]):
    x = 260 + i * 112
    d.text((x, 132), t, font=f(15, i == 4), fill=INK if i == 4 else SUB)
tpl = [("app:washer", "blue", "洗衣机筒自洁", "每 2 个月"), ("app:fridge", "teal", "冰箱除霜/清理", "每 6 个月"),
       ("app:ac", "blue", "清洗空调", "每 6 个月"), ("app:range_hood", "orange", "清洗油烟机", "每 3 个月"),
       ("app:robot", "slate", "扫地机清尘盒", "每 7 天"), ("app:purifier", "blue", "空气净化器滤芯", "每 6 个月"),
       ("app:water_purifier", "teal", "换净水器滤芯", "每 3 个月"), ("Bathtub", "teal", "给宠物洗澡", "每 14 天"),
       ("Syringe", "rose", "宠物疫苗", "每年"), ("Tooth", "blue", "洗牙", "每 6 个月"),
       ("Toolbox", "slate", "车辆保养", "每 6 个月"), ("Birthday cake", "rose", "生日提醒", "每年")]
for i, (a, c, name, meta) in enumerate(tpl):
    x, y = 260 + (i % 3) * 322, 186 + (i // 3) * 112
    d.rounded_rectangle([x, y, x + 300, y + 92], 16, fill=WARM)
    tile(im, d, x + 18, y + 26, a, c)
    d.text((x + 72, y + 24), name, font=f(16, True), fill=INK)
    d.text((x + 72, y + 50), meta, font=f(12), fill=SUB)
im.save(ROOT / "assets/ordo-templates-v9.png")

# sync the canonical screenshot-1/2/3
import shutil
shutil.copy(ROOT / "assets/ordo-overview-v9.png", ROOT / "assets/screenshot-1.png")
shutil.copy(ROOT / "assets/ordo-items-v9.png", ROOT / "assets/screenshot-2.png")
shutil.copy(ROOT / "assets/ordo-templates-v9.png", ROOT / "assets/screenshot-3.png")
print("saved v9 screenshots (PIL mock, appliance real-object icons, SC glyphs)")
