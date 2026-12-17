# 云上生死簿

活着好好养，死了好好埋。

把你的服务器养成电子宠物，把烧完的 AI 账号埋进墓地。一块自托管仪表盘，
左边宠物园、右边账号墓地，数据只存你自己机器上。

![云上生死簿预览](preview.png)

## 这是什么

- **宠物园**：每台服务器是一只宠物。地区决定品种，配置决定体型，
  状态决定表情——负载高了喘气，内存满了脸红，磁盘满了肚子撑，
  流量快完了喊饿，到期临近头顶挂倒计时。
- **账号墓地**：每个 AI 账号一块墓碑。活着显示剩余额度与健康状态，
  额度快烧完墓碑开裂冒烟，死了刻上死因与墓志铭。
- **宠物日记**：每只宠物每天自动写一句话日记，今天被摸了几次、
  吃了多少流量、主人来没来喂食。
- **讣告卡**：账号阵亡自动生成纸质讣告样式卡片，带死因、墓志铭，
  一键复制发群里。
- **临终倒计时与到期提醒**：到期前宠物头顶挂醒目倒计时徽章；探针可选配置
  Telegram 提醒，在服务器或 AI 账号到期前 7 天、3 天、1 天各推送一次提醒，
  同一档位去重不重复刷，未配置自动跳过。
- **导出机器清单**：页面顶部提供「导出清单」按钮，一键下载 CSV，包含服务器和
  账号的名字、地区/品种、配置、到期日、剩余天数与状态，方便停用面板时迁移续费日期；
  导出文件不含 IP、域名、密钥等敏感信息。
- **演示模式**：支持通过 URL 参数（`?demo=1`）、配置项（`garden.demo_mode: true`）
  或页面顶部开关启用，使用内置虚构示例数据渲染宠物园和墓地，顶部醒目标注「演示数据」，
  摸宠、献花、扔鸡蛋、讣告卡均可交互，适合直接挂 GitHub Pages 纯静态演示。
- **宠物名片串门**：每只宠物可生成纯静态分享链接（仅编码宠物名字、品种、状态、
  园子昵称与体力值，零服务器），朋友打开链接即可查看名片页并点喂食/献花
  （纯本地动画反馈，不回传任何数据），绝不含 IP、域名、配置与商家名。
- 点宠物冒爱心，墓碑可献花（或扔鸡蛋），顶部有存活数、今日阵亡、
  最长寿等统计。
- **晨报**：探针每次运行都会在 `history.jsonl` 里留一份 90 天历史快照，页面拿今早和昨夜对比，把变化浓缩成一句话总结，比如「老黄牛多了 3 GB 磁盘，账号甲额度掉了 12 个点」。
- **性格徽章**：按服务器的长期行为数据自动发章 —— 躺平大师、劳模、大胃王、续命钉子户、新生儿、老寿星，一眼看出谁在干活谁在养老谁明天就到期。
- **续命卡 / 死亡证明卡**：到期前生成续命卡、到期后自动换成死亡证明卡，纸质证书质感，支持一键复制文本和下载图片；卡面只呈现昵称与字段，不出现 IP、域名、商家名。
- **全家福**：把院子里所有电子宠物画进同一张 canvas 合影，支持下载保存，当群头像比截图体面。

## 5 分钟跑起来

### 方式 A：还没服务器，先开演示模式看效果

页面内置了一份虚构数据，用 `?demo=1` 直接点亮整站，无需 `config.yaml`、无需 `data.json`、无需 SSH。

```bash
# 1. 克隆仓库
git clone https://github.com/laozishinidie/yun-shang-sheng-si-bo.git
cd yun-shang-sheng-si-bo

# 2. 起任意静态服务器（不需要装依赖）
python3 -m http.server 8000

# 3. 浏览器打开演示模式
#    http://localhost:8000/?demo=1
```

也可以直接访问在线演示站（仓库自带部署时可用）：https://laozishinidie.github.io/yun-shang-sheng-si-bo/?demo=1。

演示模式下的电子宠物、墓地、晨报、证书卡、全家福全部由页面内置的虚构数据驱动，随便点，不会发出任何网络请求。

### 方式 B：有服务器，跑真实数据

最小可用配置只需要 1 台服务器 + 1 个账号。把下面内容存成仓库根目录的 `config.yaml`：

```yaml
# ---- 院子本身 ----
garden:
  nickname: 王家小院          # 页面标题，随便起

# ---- 电子宠物（服务器）----
servers:
  - name: 老黄牛              # 展示用名字
    region: 华东-1            # 归属地标签
    species: 牛             # 物种，决定长相和性格徽章
    cpu_cores: 2
    memory_gb: 4
    disk_gb: 60
    expire_date: 2026-03-01   # 到期日，驱动续命卡 / 死亡证明卡
    auto_renew: true
    ssh:
      host: example.invalid   # ← 占位地址，换成你自己的服务器地址或主机名
      port: 22
      user: root
      key_path: ~/.ssh/id_ed25519   # 私钥路径，建议用免密登录的专用密钥

# ---- AI 账号（进墓地的那个）----
accounts:
  - name: 账号甲              # 展示用名字
    status: alive             # alive / dying / coma / dead
    quota_left: 62.5
    quota_total: 100
    expire_date: 2026-01-15
```

> 示例里的 `host: example.invalid` 是 RFC 2606 保留的占位域名，**换成你自己的主机名即可**；提交到公开仓库前确认配置里没有真实 IP、真实域名和真实账号名。

跑探针，生成 `data.json`：

```bash
# 默认读 ./config.yaml，写 ./data.json
python3 probe.py

# 也可以显式指定路径
python3 probe.py config.yaml data.json
```

探针会通过 SSH 连到每台服务器，采集 CPU / 内存 / 磁盘 / 到期日等信息，顺带补一条当天快照进 `history.jsonl`。

起静态服务，打开页面：

```bash
python3 -m http.server 8000
# http://localhost:8000/          ← 读 data.json
# http://localhost:8000/?demo=1   ← 切回虚构数据
```

### 拉不到 data.json 会怎样

`index.html` 读 `data.json` 失败（文件没生成、路径不对、打开的是 `file://`、跨域被拦），页面会自动回落到**内置虚构数据**，并在顶部给出一条引导提示告诉你缺什么——不会白屏、不会报错卡死。

看到这条提示，按顺序排查下一步：

1. 确认 `data.json` 和 `index.html` 在同一级目录，且文件名就是 `data.json`；
2. 用 `http://` 访问，而不是双击 HTML（`file://` 下 `fetch` 会被浏览器拦掉）；
3. 还没跑探针 → 回到「方式 B」执行 `python3 probe.py`；
4. 有 `data.json` 但内容为空 → 检查 `config.yaml` 里 `servers[].ssh` 的 `host/port/user/key_path`，先 `ssh -i ~/.ssh/id_ed25519 root@<你的主机>` 手动连通一次；
5. `history.jsonl` 为空 → 至少连跑两天探针，晨报才有可比对的基线。

### 别把敏感文件提进仓库

`config.yaml`、`data.json`、`history.jsonl` 都已写进 `.gitignore`，它们包含主机地址、账号状态和逐日快照，**都不进版本库**。新克隆的仓库里只有 `config.example.yaml` 之类的占位模板，自己复制一份改成 `config.yaml` 再填。

```bash
cp config.example.yaml config.yaml   # 若仓库提供了模板
# 编辑 config.yaml 后
git status                           # 确认它没出现在待提交列表里
```

## 快速开始（Docker）

```bash
cp config.example.yaml config.yaml   # 按注释改成你自己的服务器与账号
docker compose up -d
# 打开 http://localhost:8080
```

探针容器按间隔通过 SSH 查每台服务器的 CPU、内存、磁盘、开机时长，
写出 `data.json`；正式页面 `index.html` 已移植完成，运行时 fetch
`data.json` 渲染宠物园、账号墓地、宠物日记与顶部统计，点宠冒爱心、
献花扔鸡蛋、讣告卡复制、探针详情展开、倒计时徽章（按到期日自动算）
等交互齐全。账号额度第一版手动填在配置里（各家余额接口差异大，
探针插件式扩展，欢迎贡献）。

还没配置、或 `data.json` 拉不到/为空时，页面自动回落到内置的虚构
示例数据（示例熊猫、示例柴犬等，页面顶部有标注），不会白屏；
配好 `config.yaml` 跑一遍 `probe.py` 生成 `data.json` 后即显示你
自己的宠物。`data.json` 与 `config.yaml` 都在 `.gitignore` 里，
不会进仓库。

不用 Docker 也能跑：

```bash
python3 probe.py                    # 生成 data.json 并检查到期提醒
python3 probe.py --dry-run          # 仅模拟打印提醒日志，不发外部请求
python3 probe.py --reminders-only   # 仅检查到期提醒，不执行 SSH 探测
python3 -m http.server 8080         # 任意静态服务器托管本目录即可
```

## 功能用法

### 1. 到期提醒（Telegram / 预留邮件接口）

在 `config.yaml` 中配置 `notifications` 段（示例见 `config.example.yaml`），
并为需要提醒的服务器与活跃 AI 账号填写 `expire_date`（格式 `YYYY-MM-DD`）：

```yaml
notifications:
  telegram:
    enabled: true
    bot_token: "YOUR_TELEGRAM_BOT_TOKEN"  # 替换为你的真实 Bot Token，切勿提交仓库
    chat_id: "YOUR_TELEGRAM_CHAT_ID"      # 替换为接收提醒的 Chat ID
  email:
    enabled: false                        # 预留接口位置，暂未实现
```

- 每次探针定时运行时会自动检查每台服务器和每个未阵亡 AI 账号的 `expire_date`。
- 进入剩余 **7 天、3 天、1 天** 档位区间时各推送一条 Telegram 消息（探针某天没跑错过档位，下次运行会补发最紧迫的一档且不重复刷屏），内容包含类型、名字、剩余天数与到期日期。
- 同一条目同一到期日的同一档位只推送一次，去重状态保存在 `reminder_state.json`（Docker 部署保存在 `./probe-state/reminder_state.json`，均已加入 `.gitignore`）。
- 未配置 `notifications`、`enabled: false`、或仍保留示例占位符时自动跳过，不报错。
- 可先运行 `python3 probe.py --dry-run` 在本地终端查看触发日志；没配置 Telegram 时 dry-run 也会打印提醒预览，确认无误后再正式启用。

### 2. 导出机器清单（CSV）

点击页面顶部「📥 导出清单」按钮，即可一键下载 `yun-shang-sheng-si-bo-inventory-YYYY-MM-DD.csv`（带 UTF-8 BOM，Excel / WPS 打开中文不乱码）。

- 导出字段：`类型`、`名字`、`地区/品种`、`配置`、`到期日`、`剩余天数`、`状态`。
- 仅从白名单字段构造，已做 CSV 公式注入防护，**不包含 IP、域名、SSH 主机、密钥或备注信息**。

### 3. 演示模式（纯静态 / GitHub Pages）

三种开启方式（无需探针后端即可运行）：

1. **URL 参数**：访问 `index.html?demo=1`（或 `?demo=true`）；用 `?demo=0` 可显式切回探针数据模式。
2. **配置文件**：在 `config.yaml` 中设置 `garden.demo_mode: true` 后运行探针。
3. **静态页面配置 / 页面开关**：在 `index.html` 中将 `window.YUNSHANG_CONFIG.demoMode` 设为 `true`（或在 `<html>` 上添加 `data-demo-mode="true"`），也可直接点击页面顶部「🎭 演示模式」按钮切换。

开启后页面顶部会醒目标注「演示数据」，直接使用内置虚构示例渲染宠物园与墓地；直接把本仓库挂到 GitHub Pages 时，即使没有 `data.json` 也会自动进入纯静态演示视图，摸宠、献花、扔鸡蛋、讣告卡、名片分享均可交互。

### 4. 宠物名片串门（零服务器）

1. 在宠物园中点击任意宠物卡片的「🪪 宠物名片」按钮，生成专属分享链接并一键复制。
2. 链接参数仅包含 `name`（宠物名字）、`species`（品种）、`status`（状态）、`garden`（园子昵称）以及 `vitality`（体力值），**绝不含 IP、域名、配置细节或商家名**。
3. 朋友打开该链接会直接进入这只宠物的纯静态名片页（不请求后端、不拉取 `data.json`），可点击「🍖 喂食」与「🌸 献花」触发本地动画反馈，所有互动均在本地完成，不回传任何数据。

## 二期：Minecraft 大世界版（先行开发）

在保留一期全部 Web 仪表盘、探针与纯静态演示（视觉与渲染逻辑零改动）的基础上，新增完整可运行的 **Minecraft Java 1.21+ 原版数据包 + 纯 Python 标准库同步桥接器**（位于 [`mc/`](mc/) 目录），支持原版官服、Paper、Purpur、Fabric 1.21+ 零编译开箱即跑：

### 多区域园区（升级中 · 定版口径）

园区正在升级为多区域版。多区域地图与数据包由地图线实装；这里先记录区划、定版参数和园区功能口径，正式真服截图以地图线在真实服务端的截图为准。

七区为：**宠物园、墓园、访客驿站、池塘湿地、花海、小山观景台、林间路**。园区地形有起伏，并以闭合环线道路串联七区；夜间全园最低照度按 **10 级**执行。

| 区域 | 构成与用途 | 定版规模 |
| --- | --- | --- |
| 宠物园 | 宠物窝棚、食盆、树与花丛、石板路与路灯 | 宠物窝间距 **8 格**，每行槽位 **6 个** |
| 墓园 | 墓碑、长明灯、祭坛蜡烛、入口拱门与存活 AI 名录 | 墓碑间距 **6 格**，每行槽位 **6 个** |
| 访客驿站 | 名片访客生物、迎宾拱门、盆栽与迎宾灯 | 访客槽位 **18 个** |
| 池塘湿地 | 下沉池塘、木栈道、芦苇与睡莲 | 景观区域，不设槽位 |
| 花海 | 花带、花径与蜂箱 | 景观区域，不设槽位 |
| 小山观景台 | 阶梯山体、登顶台阶与山顶观景平台 | 景观区域，不设槽位 |
| 林间路 | 林下小径、苔藓土丘与树群 | 景观区域，不设槽位 |

**槽位口径**：宠物窝间距 8 格、墓碑间距 6 格、每行槽位 6 个、访客槽位 18 个。**照明口径**：夜里全园最低照度 10 级，以真实服务端的方块光照度验收为准。

**活园区功能**：

- **宠物溜达回窝**：白天在宠物园溜达，入夜回各自窝位，天亮再放出来；
- **昼夜变化**：随游戏时间昼夜变化切换宠物与照明状态；
- **出生立碑仪式**：新宠物出生时在窝边立出生碑；
- **访客迎宾**：名片访客抵达访客驿站时触发迎宾灯与提示。

![七区园区布局与定版参数示意图（示意图，非真服截图）](docs/images/park-map.png)

*图 1：七区园区布局与定版参数示意图（示意图，非真服截图；布局不按实装坐标比例，地图与数据包由地图线实装）。*

![七区夜间照度示意图（示意图，非真服截图，非实测数据）](docs/images/park-lighting.png)

*图 2：七区夜间照度示意图（示意图，非真服截图，非实测数据；定版口径为夜里全园最低照度 10 级，真实照度以地图线真服实测为准）。*

![MC 园区白天实机截图（裁剪）](docs/images/mc-park-day.png)

*图 3：MC 园区白天实机截图裁剪（官方 1.21.4 客户端真服拍摄，裁掉调试信息区域并适度增强，未伪造画面）。*

![MC 园区黄昏实机截图（裁剪）](docs/images/mc-park-night.png)

*图 4：MC 园区黄昏实机截图裁剪（同上）。*

![MC 墓园实机截图（裁剪）](docs/images/mc-graveyard.png)

*图 5：MC 墓园长明灯实机截图裁剪（同上）。入口广场走动修复、中英双语与昼夜音乐切换的验收记录见 [`docs/mc-acceptance-final.md`](docs/mc-acceptance-final.md)。*

**真服实测方式**：地图线与数据包在真实 Paper/原版 1.21.x 服务端合入后，按下面流程验收：

1. 服务端保持 `online-mode=true`、`white-list=true`，完成地图线与同步桥接的安装并在服内执行 `/reload`；
2. 按地图线提供的传送点逐一进入七区，`/time set night` 后读取步行面方块光照度，确认全园最低达到 10 级；
3. 跨越白天与夜晚观察宠物溜达、回窝与放风；新增宠物检查出生立碑；通过宠物名片添加访客检查迎宾；
4. 真服截图保持原始画面，机器名、IP、域名等真实信息打码，图注写“真服截图”；本文两张图是示意图，图注按示意图标注。

### 核心能力

- **复用一期数据层**：只读读取一期 `probe.py` 生成的同一份 `data.json` 与 `config.yaml`（绝不修改原文件、绝不读取或下发 `ssh` / `notifications` 凭据）。
- **服务器宠物园（真数据联动）**：
  - 地区与品种自动映射 MC 原版生物（覆盖一期全部品种，留空按地区稳定映射，水生生物自动补气防窒息）；
  - **核数映射体型**（1核娇小 → 12核+巨无霸 `minecraft:scale`）、**内存映射胖瘦**（≤1G纤瘦 → 16G+圆滚滚，联动血量厚度、缩放系数与头顶标注）；
  - **负载高喘气变慢**（移动速度降至 `0.13` + 定时喘气白雾粒子与音效）、**流量高喊饿**（附近喊饿，手持食物右键即可喂食回血冒爱心）、**续费倒计时头顶显示**（`text_display` 实时显示倒计时与体力条）、**宕机躺平不动**（`NoAI:1b` 静止锁速 + 狐狸原生蜷睡 + `Zzz` 粒子，恢复在线自动起身）。
- **账号真墓园**：从 `data.json` 中 `dead` / `coma` 账号自动生成墓碑方块与涂蜡双面发光告示牌（正面刻账号名、卒日/昏迷、死因、存活天数，背面刻墓志铭与献花/鸡蛋计数）；玩家右键墓碑手持鲜花或空手献花触发樱花瓣+爱心+绿星粒子与紫水晶风铃音效，并在墓前种花（拉黑账号支持扔鸡蛋彩蛋）。
- **名片串门访客宠物**：用一期宠物名片链接（`?card=1&name=...&species=...&status=...&garden=...&vitality=...`）在访客驿站生成访客宠物，严格仅保留 5 个公开字段并做 IP/域名/配置/商家名/密钥双层脱敏审计，绝不含任何私密信息。
- **明示边界**：遥测默认关闭（`telemetry: false`）、零外联上报、绝不藏后门；**明确不做遗传繁殖**（主动禁用 `InLove`）与**买卖/交易市场**。

### 快速用法

```bash
# 1. 安装数据包：复制 mc/datapacks/yunshang_shengsibo 到 MC 服务端 world/datapacks/，进服/控制台执行 /reload
cp -r mc/datapacks/yunshang_shengsibo /path/to/mc-server/world/datapacks/

# 2. 本地离线预览映射结果（不连 MC 服务端）
python3 mc/mc_bridge.py --data data.json status

# 3. 方式 A：本机 RCON 实时同步（推荐密码走环境变量 YSSB_RCON_PASSWORD，切勿暴露 25575 到公网）
cp mc/mc_config.example.yaml mc/mc_config.yaml
export YSSB_RCON_PASSWORD="your-strong-rcon-password"
python3 mc/mc_bridge.py --mc-config mc/mc_config.yaml sync --force --build-decor
python3 mc/mc_bridge.py --mc-config mc/mc_config.yaml sync --watch --interval 60

# 4. 方式 B：无 RCON 离线模式（彻底关闭 RCON 端口，导出 .mcfunction 后在服内 /function yssb:generated/snapshot）
python3 mc/mc_bridge.py --mc-config mc/mc_config.yaml export

# 5. 添加一期宠物名片链接为访客宠物
python3 mc/mc_bridge.py --mc-config mc/mc_config.yaml visit add "https://example.invalid/?card=1&name=示例熊猫&species=熊猫&status=精神抖擞&garden=星河小园&vitality=76"
```

详细部署说明（含 **MC 服务端内存要求、域名防攻击、进服收集明说** 三笔账、完整安装步骤与配置示例）见 [`mc/DEPLOYMENT.md`](mc/DEPLOYMENT.md)；二期本地逐项验证报告见 [`mc/VERIFICATION.md`](mc/VERIFICATION.md)。

## 配置

见 `config.example.yaml`，字段都有中文注释。要点：

- 服务器：昵称、SSH 连接信息、地区（决定品种）、配置（核数/内存/硬盘）、
  到期日、续费价、月流量。
- 账号：昵称、剩余额度、总额度、重置时间、到期日（可选）、状态；阵亡的填死因与墓志铭。
- 园子：园子昵称（默认随机生成，别用真实域名当昵称）、遥测开关（默认 `false`）、演示模式开关（`demo_mode`）。
- 到期提醒（`notifications`）：可选 Telegram Bot 提醒（示例配置仅放占位符）与预留邮件接口。

## 隐私

- **数据只存本地**：配置、探针结果、提醒去重状态都在你自己机器上，不上传任何地方。
- **遥测可选、默认关闭**：不添加任何隐藏上报、不藏后门；开启后仅上报匿名聚合统计（宠物数、阵亡数、
  地区分布），用于全站排行榜；**不收集 IP 明文**，不收集配置细节，
  不收集凭据。代码全公开，收了什么自己查。
- **清单导出脱敏**：导出的 CSV 仅含名称、地区/品种、硬件规格/额度、到期日、剩余天数与状态，不含 IP、域名、SSH 主机、密钥或备注。
- **宠物名片零泄露**：宠物名片（串门用）只含名字、品种、状态、体力与园子昵称，
  不含服务器 IP、域名、配置细节与商家名；串门喂食/献花仅在本地浏览器展示动画，不发起任何网络请求。

## 路线图

- [x] 宠物园 + 账号墓地、体力条、状态动画
- [x] 宠物日记、讣告卡、临终倒计时
- [x] 到期提醒（7/3/1 天 Telegram 去重推送，预留邮件接口）
- [x] 导出机器清单（CSV 脱敏导出）
- [x] 演示模式（URL 参数 / 配置项 / 页面开关，适配 GitHub Pages 纯静态）
- [x] 宠物串门（名片链接轻档，零服务器公开分享与本地互动）
- [x] 二期 MC 大世界版先行开发（1.21+ 数据包 + 纯标准库 RCON/离线桥接器、宠物状态联动、自动墓园献花、名片访客串门，不含遗传与买卖市场）
- [ ] 账号额度探针插件（一家一个小文件，社区维护）
- [ ] 宠物串门（邮局服务器重档）
- [ ] 全站排行榜（最长寿、今日阵亡、死因榜，靠可选遥测聚合）
- [ ] 额度天气预报（充足晴天、快烧完阴天、限流打雷）
- [ ] 年度生死簿报告
- [ ] 宠物市场（挂牌转让；有人了再做，先涨星 — 二期明确暂不实现遗传与买卖市场）

## 探针插件

账号额度探针做成插件式：一家一个小文件，谁用谁写谁维护，
核心只守宠物与墓地。提交探针请附接口说明与脱敏示例输出。

## 本地验证

- **一期功能本地验证**：到期提醒 / 导出清单 / 演示模式 / 宠物名片可运行 `python3 mc/tests/verify_probe.py` 一键复跑（相对路径，clone 下来即可跑）。
- **二期 MC 大世界版本地验证**：一期数据复用、宠物映射与状态联动、墓园告示牌与献花粒子、名片串门零泄露、Mock RCON 协议端到端同步、数据包完整性与一期回归验证见 [`mc/VERIFICATION.md`](mc/VERIFICATION.md)，可运行 `python3 mc/tests/verify_mc_phase2.py` 一键复跑。

## 许可

MIT，见 `LICENSE`。
