# 云上生死簿 · 二期 MC 大世界版部署说明

> 注意：`generated/snapshot.mcfunction` 与 `sync_bindings.mcfunction` 同步后会写入真实宠物名与到期日，仓库里只是空占位；同步过的目录不要整包提交推送，以免真实数据进仓。
> 活着好好养，死了好好埋。把你的服务器牵进方块世界溜达，把烧完的 AI 账号埋进真墓园。
> **纯原版 MC 1.21+ 数据包 + 纯 Python 标准库同步桥接器**，无需编译 Java、无需装第三方构建工具，同时兼容 **Vanilla 官服 / Paper / Purpur / Fabric 1.21.x**。

---

## 一、先把三笔账算清楚

在把 MC 服开到公网或朋友圈之前，先把**内存、安全、收集**这三笔明账算清楚。

### 第一笔账：MC 服务端内存要求

MC Java 版是吃内存大户，本数据包本身极轻（每只宠物仅 1 只生物 + 1 个 `text_display` + 1 个 `interaction`），真正吃内存的是 JVM 区块缓存和视距：

| 规模场景 | 建议人数 | 推荐 JVM 内存 | 推荐视距配置 | 说明 |
| --- | --- | --- | --- | --- |
| 自己/亲友小服（5~20 台服务器、10~30 座墓碑） | 1 ~ 5 人 | **2 GB ~ 3 GB**（`-Xms2G -Xmx3G`） | `view-distance=6`, `simulation-distance=4` | 仅常驻 3 个核心园区区块，2G 能跑、3G 流畅 |
| 小圈子联机服（20~50 台服务器、50 座墓碑） | 5 ~ 15 人 | **4 GB ~ 6 GB**（`-Xms4G -Xmx6G`） | `view-distance=8`, `simulation-distance=5` | 推荐 Paper / Purpur 服务端以降低区块开销 |
| 公开展示服（对外开放参观） | 15 ~ 30 人 | **6 GB ~ 8 GB** | `view-distance=8`, `simulation-distance=4` | 需配合反压测与白名单/限流（见第二笔账） |

- **Python 同步桥接器 `mc_bridge.py` 开销**：纯标准库，实测常驻内存 **15 ~ 25 MB**，CPU 几乎为 0，可直接与一期 `probe.py`、`index.html` 同机运行。
- **省内存三件套**：
  1. 只对宠物园 / 墓园 / 访客区这 **3 个核心区块**做 `forceload`（桥接器已按最小范围自动下发），绝不全区块常驻；
  2. `server.properties` 把 `view-distance` 压到 `6`、`simulation-distance` 压到 `4`（内存直接省 40%+）；
  3. 使用 **Java 21 + Paper 1.21.4**，比原版官服内存与 Tick 表现更稳。
- **推荐启动参数（4 GB 示例）**：

```bash
java -Xms2G -Xmx4G -XX:+UseG1GC -XX:+ParallelRefProcEnabled \
  -XX:MaxGCPauseMillis=200 -XX:+AlwaysPreTouch \
  -jar paper-1.21.4.jar --nogui
```

### 第二笔账：域名与服务器防攻击

开公网 MC 服最常见的坑不是「数据包被黑」，而是**端口扫描、离线冒充 OP、RCON 暴露公网、以及把真实服务器信息带进游戏里**：

1. **MC 游戏端口（默认 `25565`）防护**：
   - **优先白名单制**：个人或亲友服强烈建议 `white-list=true` + `enforce-whitelist=true`，陌生人连端口都进不来，从根源挡住扫服机器人和恶意炸服；
   - **绝不关正版验证**：必须 `online-mode=true`！离线服（`false`）任何人改个 ID 就能冒充管理员；
   - **域名解析建议**：
     - 亲友服：买便宜域名配 SRV 记录（`_minecraft._tcp.mc.你的域名` → 目标端口），或者干脆不挂公网域名，直接换端口 + 白名单；
     - 公开展示服：套一层带抗 DDoS 的 TCP 转发（如 Cloudflare Spectrum 或专业高防 MC 节点），源站防火墙（UFW / 安全组）只放行转发节点 IP 访问 `25565`；
   - **禁用无用协议**：`enable-query=false`（防 UDP 放大与信息探测）。
2. **RCON 端口（`25575`）绝不上公网**：
   - `mc_bridge.py` 默认拒绝连接非本机地址（`127.0.0.1`），且密码推荐通过环境变量 `YSSB_RCON_PASSWORD` 注入；
   - 若追求**极限最小攻击面**：在 `server.properties` 中直接设 **`enable-rcon=false`**（彻底不开 RCON 端口！），改用本项目的**无 RCON 离线函数模式**（`python3 mc_bridge.py export` 定时刷新 `snapshot.mcfunction`，由服内定时或控制台执行 `/function yssb:generated/snapshot`）。
3. **一期数据与隐私防泄露**：
   - 一期 `config.yaml` 与 `data.json` 仅在本机以只读方式供 `mc_bridge.py` 读取，不复制到 MC 服务端目录、不通过公网传输；
   - 桥接器**绝不读取或下发** `ssh`（IP/端口/用户名/私钥路径）、`notifications`（Telegram Token/Chat ID）、`renew_price`（续费价）；
   - 串门名片链接仅含 5 个白名单公开字段，发到群里或生成访客宠物均无法反查你的真实 IP、域名、硬件配置或云厂商。

### 第三笔账：进服收集明说（透明合规清单）

| 维度 | 本项目做法 |
| --- | --- |
| **遥测（Telemetry）** | **默认关闭（`telemetry: false`）**。代码全公开、零外联 HTTP 上报、无第三方统计 SDK、无任何隐藏后门。 |
| **玩家进服产生哪些记录？** | 仅记录在**你自己的 MC 服务端存档**内：Minecraft 原版玩家存档（UUID/位置/背包），以及本数据包记分板（`yssb_feed` 喂食、`yssb_pat` 摸头、`yssb_flower` 献花、`yssb_egg` 扔鸡蛋与墓碑累计献花数）。这些数据只存你机器本地 `world/`，**绝不外传**。 |
| **串门访客会记录什么？** | 只读取并本地保存一期名片公开 5 字段（`name`、`species`、`status`、`garden`、`vitality`）与入访/过期时间；非白名单参数立即丢弃，疑似 IP/域名/密钥/配置/商家名自动正则脱敏。玩家给访客喂食/献花仅在本地播放粒子与提示，**不回传给名片主人**。 |
| **明确不做的功能** | **不做遗传繁殖**（数据包内 `anti_inlove_lock.mcfunction` 主动将所有园区宠物 `InLove` 清零防止生崽）；**不做买卖/交易市场**（无经济、无商店、无挂牌交易逻辑）。 |

---

## 二、安装步骤（插件 / 数据包装法）

### 方式 A：标准数据包 + 本机 RCON 实时同步（推荐）

适用于 **Vanilla 1.21.x / Paper 1.21.x / Purpur 1.21.x / Fabric 1.21.x**。

#### 1. 安装数据包
把本仓库中的整个数据包目录复制到 MC 服务端的世界数据包目录：

```bash
cp -r mc/datapacks/yunshang_shengsibo /你的MC服务端/world/datapacks/yunshang_shengsibo
```

在 MC 服务端控制台或游戏内 OP 执行：

```mcfunction
/reload
```

看到 `[云上生死簿] 二期 MC 大世界引擎已加载` 即表示数据包装好。

#### 2. 配置 MC 服务端（`server.properties`）

打开 `server.properties`，确认或修改以下项：

```properties
# 正版与白名单（防攻击最关键）
online-mode=true
white-list=true
enforce-whitelist=true

# 省内存视距
view-distance=6
simulation-distance=4

# 关闭无关查询协议
enable-query=false

# 本机 RCON（只给同机 mc_bridge.py 用，务必配强随机密码并确保防火墙封堵 25575）
enable-rcon=true
rcon.port=25575
rcon.password=请替换为16位以上强随机密码
broadcast-rcon-to-ops=false
```

> **安全提示**：务必在系统防火墙（UFW / iptables / 云服务器安全组）**拒绝外网访问 25575 端口**，不要把 `rcon.password` 提交到 Git 仓库。

#### 3. 准备桥接器配置并与一期联动

```bash
cd mc
cp mc_config.example.yaml mc_config.yaml
# 按需修改 mc_config.yaml 中的园区坐标（origin）和 data.json 路径
```

先离线预览映射结果（不连 MC 服务端，先确认数据与脱敏效果）：

```bash
python3 mc_bridge.py --mc-config mc_config.yaml status
```

首次同步（带 `--build-decor` 自动铺设宠物园草地、墓园石砖小径与灵魂灯笼）：

```bash
export YSSB_RCON_PASSWORD="你在server.properties里设的强密码"
python3 mc_bridge.py --mc-config mc_config.yaml sync --force --build-decor
```

后续日常运行（每 60 秒自动检查一期 `data.json` 变化并增量同步，数据未变时零命令开销）：

```bash
python3 mc_bridge.py --mc-config mc_config.yaml sync --watch --interval 60
```

进服后传送参观（默认坐标，可在 `mc_config.yaml` 自定义）：
- 服务器宠物园：`/tp @s 0 65 0`
- 账号真墓园：`/tp @s 32 65 0`
- 串门访客驿站：`/tp @s -28 65 0`

---

### 方式 B：零 RCON 离线函数模式（不开放任何管理端口）

如果你完全不想在 MC 服务端开启 RCON：

1. 在 `server.properties` 中保持 `enable-rcon=false`，并完成上面的「步骤 1 安装数据包」；
2. 每次一期 `probe.py` 更新 `data.json` 后运行：

```bash
python3 mc/mc_bridge.py --mc-config mc/mc_config.yaml export
```

3. 该命令会直接更新 `world/datapacks/yunshang_shengsibo/data/yssb/function/generated/snapshot.mcfunction` 与 `sync_bindings.mcfunction`；
4. 在 MC 服务端执行：

```mcfunction
/reload
/function yssb:generated/snapshot
```

即可完成全量同步（适合极简、最小攻击面部署）。

---

### 方式 C：与一期 Docker Compose 同机联动（Linux 示例）

在 `docker-compose.yml` 同级宿主机，直接把一期 `data.json` 与 `config.yaml` 只读喂给 `mc_bridge.py`（用 cron 或 systemd 托管）：

```bash
# /etc/cron.d/yssb-mc-sync（示例：每 5 分钟同步一次，密码放 root 私有环境文件）
*/5 * * * * root . /etc/yssb-mc.env && cd /opt/yun-shang-sheng-si-bo/mc && python3 mc_bridge.py --mc-config mc_config.yaml sync >> /var/log/yssb-mc.log 2>&1
```

`/etc/yssb-mc.env`（权限 `600`，绝不进仓库）：

```bash
YSSB_RCON_HOST=127.0.0.1
YSSB_RCON_PORT=25575
YSSB_RCON_PASSWORD=请替换为强随机密码
```

---

## 三、配置示例与日常用法

完整带中文注释配置见 [`mc_config.example.yaml`](mc_config.example.yaml)。如希望单文件管理，也可以在一期 `config.yaml` 末尾直接追加 `mc:` 配置段（结构与 `mc_config.example.yaml` 一致），桥接器会自动读取。

### 1. 宠物状态与真数据联动对照

| 一期 `data.json` 字段 | MC 世界的真实表现 |
| --- | --- |
| `species` / `region` | 自动映射 MC 生物种类（熊猫→`panda`、柴犬→`wolf`、鹰→`parrot`、猫头鹰→`allay`、狐狸→`fox`、龙→`sniffer`、鲸鱼→`dolphin` 等，留空则按地区稳定映射） |
| `cpu_cores` | 映射体型档位（1核娇小 `0.72` → 2核偏小 `0.92` → 4核中大 `1.12` → 8核大只 `1.32` → 12核+巨无霸 `1.55`） |
| `memory_gb` | 映射胖瘦档位（≤1G 纤瘦 → 2G 匀称 → 4G 微胖 → 8G 胖嘟嘟 → 16G+ 圆滚滚），联动血量厚度、体型修饰与头顶标注 |
| 负载高（`load1/cores >= 0.7` 或 `memory_used_pct >= 85%`） | 生物移动速度降至 `0.13`（喘气变慢），每 3 秒喷白雾粒子 + 喘气音效 |
| 流量高（`traffic_used_pct >= 80%` 或一期低流量配额吃紧） | 生物每 10 秒附近喊饿求投喂；玩家手持苹果/胡萝卜/牛排/面包等食物右键即可喂食（冒爱心 + 回血 + 计分） |
| `expire_date` / `auto_renew` | 头顶浮空 `text_display` 实时显示续费倒计时（不续 ≤7 天红字「寿终倒计时 X 天」，≤30 天金字「距喂食还有 X 天」） |
| `online: false` | 宕机躺平不动（`NoAI:1b` + 零速度锁定 + 狐狸原生蜷睡 + 灰色卧垫 + 每 2 秒飘 Zzz 粒子），恢复在线后自动起身继续溜达 |

### 2. 账号墓园（自动生成墓碑 + 告示牌 + 右键献花）

- `data.json` 中 `accounts` 下 `status: "dead"` / `"coma"` 的账号会自动在墓园生成：
  - 墓基 + 墓碑方块（正常深板岩、昏迷苔石砖、拉黑黑石）；
  - 自动涂蜡（`is_waxed: 1b`）的发光双面告示牌：正面刻 **账号名 / 卒日或昏迷 / 死因 / 存活天数**，背面刻 **墓志铭与献花计数**；
  - 右键交互命中框（覆盖墓碑与告示牌）：
    - **手持鲜花右键**：消耗 1 朵花，爆出樱花瓣 + 爱心 + 绿星粒子 + 紫水晶风铃音效，并在墓前自动种下一朵虞美人；
    - **空手右键**：鞠躬祈福粒子 + 讣告悼念提示 + 累计献花；
    - **拉黑墓碑手持鸡蛋右键**：触发扔鸡蛋彩蛋（烟雾粒子 + 彩蛋播报）。

### 3. 宠物名片串门（零隐私泄露）

1. 在一期 Web 页面点击任意宠物的「🪪 宠物名片」复制链接（或用 CLI 导出 `python3 mc_bridge.py card 示例熊猫`）；
2. 登记访客并同步进 MC 访客驿站：

```bash
python3 mc_bridge.py --mc-config mc_config.yaml visit add "https://你的页面/?card=1&name=示例熊猫&species=熊猫&status=精神抖擞&garden=星河小园&vitality=76"
python3 mc_bridge.py --mc-config mc_config.yaml sync
```

3. 管理访客：

```bash
python3 mc_bridge.py --mc-config mc_config.yaml visit list
python3 mc_bridge.py --mc-config mc_config.yaml visit remove 示例熊猫
python3 mc_bridge.py --mc-config mc_config.yaml visit clear
```

---

## 四、常见问题排错

- **执行 `/reload` 提示版本警告**：本数据包 `pack_format: 48`（兼容 `48..61`，即 MC `1.21` ~ `1.21.4`）；若你使用 **1.21.5+**，请在 `mc_config.yaml` 中将 `world.sign_format` 改为 `"snbt"` 并重新 `sync` 或 `export`。
- **1.21.1 服务端宠物体型没变化**：请在 `mc_config.yaml` 中把 `world.mc_version` 设为 `"1.21.1"`（桥接器会自动切为 `minecraft:generic.scale` 与 `minecraft:generic.movement_speed`）。
- **右键宠物/墓碑没反应**：检查是否把整个 `yunshang_shengsibo` 目录放进 `world/datapacks/`，以及是否执行了 `/reload`；同时确认玩家没有处于旁观模式。
- **玩家误拆墓园/伤害宠物**：所有宠物均已附加 `Invulnerable:1b` 免伤；墓园地块建议配合 WorldGuard 或原版冒险模式保护区保护。
