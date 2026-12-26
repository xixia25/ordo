# 家账匣视觉规格（Gemini定死版，2026-12-22）
参考GitHub开源设计：Fernwise（鼠尾草纸面/深林绿/蜂蜜/每屏一深色卡）、save_it Tactical Craft Ledger（暖羊皮纸+深色hero）、Loopo暖色、pastel dashboard（tinted square图标）。执行AI照此做，不许自主发挥，不许规格外色值，禁纯白画布、禁默认蓝。

基调：鼠尾草暖纸面+深林绿+蜂蜜琥珀。每屏仅1张Hero深色卡，其余暖象牙白卡，彩色图标底块。

浅色：--bg-canvas:#F3F4EE;--bg-surface:#FCFBF7;--bg-subtle:#EAECE3;--glass-bg:rgba(243,244,238,.80);Hero渐变135deg #173B32→#0F2922，文字#F8F9F4，muted rgba(248,249,244,.68)，pill rgba(255,255,255,.12);--accent:#1B4D3E;--warm-honey:#D98A1C;--mint:#2D9D78;--text-primary:#1A2420;--text-secondary:#5C6862;--border:#E4E6DC;ok#1F7A4C/warn#B86B00/danger#C83A3A（底#E4F5EC/#FEF2DC/#FCEAEA）
深色：--bg-canvas:#0E1311;--bg-surface:#171F1C;Hero #1E4D40→#14362D;--accent:#52CFA0;--warm-honey:#F2B84B;--text-primary:#EFF3F0;--border:#25302B

图标Tinted Square：36x36圆角10彩色底，SVG18px stroke1.8。数码#E6F0FA/#2B6CB0 家电#E5F5EE/#1F7A5C 家具#FDF2E3/#C07314 订阅#F3ECFA/#6B46C1 证照#FBECE9/#C0493B 系统#EAECE3/#3D4F47
图表5色：#1B4D3E #E09132 #5EA88E #D9735B #6B8EAE，环图160/环宽18/间隙2/round
圆角：Hero20 卡16 按钮Pill999高38 输入12高40底subtle无边框 Sheet顶24
字体系统栈，.num tabular-nums。大标题30px粗体+右侧Pill主按钮。桌面max1040，侧栏224，移动底部毛玻璃Tab56+安全区。

仪表盘：全宽Hero左资产总值36px+在保胶囊，右2半透明微块（本月账单蜂蜜数字/附件数）；3列KPI小卡带Tinted图标；双栏1.5/1左近期关注分组列表右环图图例。
资产：紧凑Hero88px单行统计+半透明搜索；Pill分类筛选选中accent实心；Inset Grouped列表行高64，左Tinted图标中名称/购入日/日均，右价格+保修胶囊+附件数；抽屉预览。
账单：双栏1/1.6左Hero当月总支出+已付进度条+月均，右月历今日accent圆+6px彩点；下分组列表标记已付Pill。
提醒：max720，Hero推送引擎状态+测试按钮蜂蜜色；3分组表单卡。

动效照抄：--ease-ios:cubic-bezier(.22,1,.36,1);--ease-spring:cubic-bezier(.34,1.36,.64,1);pageIn淡入上浮8px240ms;sheet320ms;按压scale.97 120ms;列表前6错开25ms;reduced-motion压0.01ms。禁hover上浮/数字滚动/炫光粒子/整屏滑动。
