#!/usr/bin/env python3
"""PIL mock screenshots v6 (not browser captures): overview / routines / templates."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
R = "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"
import os
if not os.path.exists(R):
    R = B
def f(sz, bold=False):
    return ImageFont.truetype(B if bold else R, sz)
CANVAS, PAPER, INK, SUB, WARM, HONEY = "#E8EAEC", "#FAFAF8", "#20262D", "#7C858F", "#F2F1EA", "#C87D14"
TILES = {"teal": ("#E4F4F6", "#0E7490"), "blue": ("#E6F0FA", "#2B6CB0"),
         "green": ("#E5F5EE", "#1F7A5C"), "rose": ("#FBECE9", "#C0493B"),
         "amber": ("#FDF2E3", "#B45309"), "violet": ("#EFE9FB", "#6B46C1"),
         "slate": ("#EDEEF0", "#5B6672"), "orange": ("#FDEEE3", "#C25E10")}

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

def tile(d, x, y, glyph, color, s=40):
    bg, fg = TILES[color]
    d.rounded_rectangle([x, y, x + s, y + s], 11, fill=bg)
    d.text((x + s / 2, y + s / 2), glyph, font=f(int(s * .45), True), fill=fg, anchor="mm")

def row(d, x, y, w, glyph, color, name, meta, pill, check=False):
    if check:
        d.ellipse([x, y + 9, x + 22, y + 31], outline=SUB, width=2); x += 34; w -= 34
    tile(d, x, y, glyph, color)
    d.text((x + 54, y + 1), name, font=f(16, True), fill=INK)
    d.text((x + 54, y + 24), meta, font=f(12), fill=SUB)
    tw = d.textlength(pill, font=f(12))
    d.rounded_rectangle([x + w - tw - 24, y + 8, x + w, y + 32], 12, fill=WARM)
    d.text((x + w - tw - 12, y + 20), pill, font=f(12), fill=SUB, anchor="lm")
    d.line([x, y + 54, x + w, y + 54], fill="#E4E6E8")

# 1 overview with routine mixed into feed
im, d = base("概览")
d.text((260, 44), "概览", font=f(30, True), fill=INK)
d.rounded_rectangle([260, 104, 790, 294], 20, fill="#55606B")
d.text((288, 128), "器物总值", font=f(13), fill="#D8DDE2")
d.text((288, 156), "¥14,648", font=f(44, True), fill="#F8F9FA")
d.text((288, 248), "4 件在保 · 日均持有成本 ¥38.20", font=f(14), fill="#D8DDE2")
d.rounded_rectangle([810, 104, 1220, 294], 20, fill=WARM)
d.text((838, 128), "本月订阅与账单", font=f(13), fill=SUB)
d.text((838, 156), "¥328", font=f(36, True), fill=HONEY)
row(d, 838, 216, 354, "宽", "blue", "宽带", "", "¥100")
d.text((260, 330), "未来 30 天", font=f(17, True), fill=INK)
rows = [("宠", "teal", "给宠物洗澡", "日常提醒 · 2026-12-24", "2 天后"),
        ("宽", "blue", "宽带", "账单到期 · 2026-12-25", "3 天后"),
        ("滤", "blue", "换净水器滤芯", "日常提醒 · 2026-12-28", "6 天后"),
        ("洗", "green", "洗衣机", "保修到期 · 2027-01-02", "11 天后"),
        ("生", "rose", "妈妈生日", "日常提醒 · 2027-01-05", "14 天后")]
for i, r in enumerate(rows):
    row(d, 260, 366 + i * 62, 960, *r)
im.save(ROOT / "assets/ordo-overview-v6.png")

# 2 routines grouped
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
for title, items in [("逾期与今日", [("宠", "teal", "给宠物洗澡", "完成后顺延 · 每 14 天 · 今天", "今天"),
                                     ("水", "green", "给绿植浇水", "完成后顺延 · 每 3 天 · 已逾期 1 天", "已逾期 1 天")]),
                     ("未来 7 天", [("滤", "blue", "换净水器滤芯", "完成后顺延 · 每 3 月", "6 天后"),
                                     ("牙", "blue", "洗牙", "完成后顺延 · 每 6 月", "7 天后")]),
                     ("更晚", [("车", "slate", "车辆保养", "完成后顺延 · 每 6 月", "42 天后")])]:
    d.text((260, y), title, font=f(16, True), fill=INK); y += 36
    for r in items:
        row(d, 260, y, 900, *r, check=True); y += 62
    y += 22
im.save(ROOT / "assets/ordo-routine-v6.png")

# 3 template library
im, d = base("日常")
d.text((260, 44), "日常模板库", font=f(30, True), fill=INK)
d.text((260, 92), "72 个预设 · 10 个领域 · 一键预填可改", font=f(14), fill=SUB)
for i, t in enumerate(["全部领域", "宠物", "健康", "车辆", "房屋维护", "证件", "绿植", "人情往来"]):
    x = 260 + i * 112
    d.text((x, 132), t, font=f(15, i == 1), fill=INK if i == 1 else SUB)
tpl = [("宠", "teal", "给宠物洗澡", "每 14 天"), ("虫", "green", "宠物体内驱虫", "每 3 月"),
       ("苗", "rose", "宠物疫苗", "每年"), ("甲", "amber", "给宠物剪指甲", "每 3 周"),
       ("检", "rose", "年度体检", "每年"), ("牙", "blue", "洗牙", "每 6 月"),
       ("车", "slate", "车辆保养", "每 6 月"), ("滤", "blue", "换净水器滤芯", "每 3 月"),
       ("空", "teal", "清洗空调", "每 6 月"), ("照", "blue", "护照到期", "单次 · 提前 180 天"),
       ("植", "green", "给绿植浇水", "每 3 天"), ("生", "rose", "生日提醒", "每年")]
for i, (g, c, name, meta) in enumerate(tpl):
    x, y = 260 + (i % 3) * 322, 186 + (i // 3) * 112
    d.rounded_rectangle([x, y, x + 300, y + 92], 16, fill=WARM)
    tile(d, x + 18, y + 26, g, c)
    d.text((x + 72, y + 24), name, font=f(16, True), fill=INK)
    d.text((x + 72, y + 50), meta, font=f(12), fill=SUB)
im.save(ROOT / "assets/ordo-templates-v6.png")
print("saved v6 screenshots (PIL mock, not browser captures)")
