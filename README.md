# 物序 Ordo

家庭资产、保修卡与周期账单管家，专为 NAS 本地运行设计。保修与周期账单合一，中英文双语（国内「物序」/国际「Ordo」），到期提醒支持企业微信/钉钉/飞书/Bark + Telegram/Discord/Slack/ntfy/Gotify/Pushover + SMTP。

## 功能
- 资产保修台账：名称、分类、购买日、价格、保修期、序列号；自动算过保倒计时与日均成本
- 本地附件归档：发票/保修卡/说明书上传预览下载（pdf/png/jpg/webp/gif/txt，单文件≤20MB，路径穿越校验）
- 周期账单：周/月/年周期、续费日历、月均/年均统计、一键已续费推进
- 日常自定义提醒：无限自定义类目（65 个彩色表情图标可选 × 8 色），72 个模板（宠物/健康/车辆/房屋维护/证件/绿植/人情/工作/消耗品/杂项）一键预填；完成后顺延/固定周期/单次三种重复，一键打卡（备注+花费历史）、延后（明天/3天/下周/选日期）、暂停，逾期降频提醒，首页动态流混排
- 到期提醒：7天内到期汇总，国内企业微信/钉钉/飞书/Bark + 国际 Telegram/Discord/Slack/ntfy（推荐）/Gotify/Pushover + SMTP，每渠道可发送测试
- JSON/CSV 导入导出；中英文切换、深浅色
- 首次设置管理员密码（PBKDF2 哈希），零遥测，数据只存 `/app/data`

## 差异化
与 Homebox（家庭库存/保修）、Wallos（订阅追踪）等同类项目相比，本应用原创实现，定位为「保修+周期账单合一 + 国内外提醒渠道」。未复制其代码或界面。

## 运行
```bash
docker compose up -d   # http://localhost:8787
# 或无 Docker: HOME_VAULT_DATA=./data python3 app/app.py
```
技术说明：环境无 Go/Docker，采用 Python 3 标准库 + SQLite 零依赖实现，单容器、双架构友好（amd64/arm64 同一镜像构建）。

## 双架构构建
```bash
IMAGE=yourname/ordo:1.0.0 ./scripts/build-multiarch.sh
```

---
# Ordo (English)
Household assets, warranty cards and recurring bills in one place, built for NAS local hosting.
Warranty countdown, daily cost, receipt attachments, renewal calendar, WeCom/DingTalk/Feishu/Bark + Telegram/Discord/Slack/ntfy/Gotify/Pushover + SMTP reminders, JSON/CSV import-export, bilingual UI, dark mode, zero telemetry.
Run: `docker compose up -d`, open http://localhost:8787, set admin password on first use.

## 图标
类目、物品与日常模板均显示彩色小标签图标：微软 Fluent Emoji（Flat 风格，MIT 许可证，Copyright (c) Microsoft Corporation，https://github.com/microsoft/fluentui-emoji）子集内嵌（166 个图标键 / 150 个彩色图标，零外链，构建脚本 `scripts/build_emoji_icons.py`，清单 `assets/emoji-manifest.json`）；家电（洗衣机/冰箱/空调/电视/烤箱/微波炉/扫地机/吸尘器/咖啡机/空气净化器/净水器/热水器/洗碗机/烘干机/油烟机等）使用自绘彩色填充实物图标，一眼可辨，不用泡泡/冰块/雪花等近似表情代替；72 个日常模板各有专属图标（如宠物洗澡=浴缸、驱虫=虫、疫苗=注射器、清洗空调=空调实物、洗衣机筒自洁=洗衣机实物），13 类目与常见物品按名称自动匹配，宠物狗/猫等物种也有专属表情。品牌物品优先显示品牌图标（Simple Icons 16.41.0 子集，CC0，内嵌零外链）；详情页可上传自定义图标覆盖。品牌商标归各自权利人所有，仅作指示性识别用户自己的物品/服务，不代表背书。OpenAI/Microsoft 等已从 Simple Icons 移除的品牌使用通用表情图标，不仿冒其标志。
