# 二期 MC 大世界版 · 本地验证说明

> 验证日期：2026-12-14（基础版）· 最终追加验证：2026-12-16（段 1~6 全部完成后） · 验证环境：Windows 10 x64 · Python 3.12.16（纯标准库）· 本地 TCP Socket Mock RCON · 未经真实 MC 服务端（本地无可用 Java/MC 服务端）
> 所有验证均在本地完成，**未连接任何外部服务、未向 GitHub 或任何远端提交/推送**。RCON 验证使用本机回环地址上的真实 TCP Socket 协议模拟服务端收包断言，未外发任何真实请求。
>
> **阅读提示**：本文第 1~7 节记录的是二期基础版（当初 7 组套件）的验证过程，文中命令数、文件数、JSON 数等均为当时基线；段 1~6 追加后全量套件已扩为 **13 组**，最终结果、后续功能段和最终生成的函数列表见文末「最终版追加验证」；各段独立改动与差分见工作区 `MC_PARK_STAGE1_REPORT.md` ~ `MC_PARK_STAGE6_REPORT.md`。

## 验证结论总览

一条命令复跑全部验证：

```bash
cd mc
python3 tests/verify_mc_phase2.py
# 末行输出：ALL 13 PHASE-2 MC VERIFICATION SUITES PASSED!
# 另跑夜间照度审计：
python3 tests/audit_night_light.py
```

| # | 验证域 | 结论 | 关键证据 |
|---|--------|------|----------|
| 1 | 复用一期数据层（同一份 `config.yaml` + `data.json`） | ✅ 通过 | 复跑一期 `probe.py` 生成 data.json；`mc_bridge.py status` 前后 SHA-256 字节级不变（只读零篡改） |
| 2 | 宠物映射（品种/地区/核数体型/内存胖瘦/状态联动） | ✅ 通过 | 一期全部 22+ 品种均有实体映射；体型/胖瘦系数严格单调；高负载减速 0.13、流量 430/500G 触发喊饿、宕机 `NoAI:1b` 躺平、恢复在线自动清除蜷睡 NBT |
| 3 | 账号墓园（自动立碑/4 行告示牌/存活天数/献花粒子） | ✅ 通过 | dead/coma 过滤正确；告示牌刻账号名/卒日/死因/存活天数（显式/起止日推算/昏迷 3 路来源）；拉黑墓黑石+鸡蛋计数；`is_waxed:1b` 涂蜡防篡改 |
| 4 | 宠物名片串门零泄露（绝不含 IP/域名/配置/商家名） | ✅ 通过 | 恶意附加 8 个敏感查询参数全部丢弃；公开字段值内嵌 IP/SSH/密钥/配置/商家名全部正则脱敏；`visitors.json`、访客 MC 命令流、反向生成名片 11 个敏感词零命中 |
| 5 | Mock RCON 端到端同步 + 无 RCON 离线导出 | ✅ 通过 | 真实 TCP 二进制协议：错误密码拒认证、远程地址安全拦截、179 条命令逐一收发、哈希缓存跳过、下线宠物/墓碑增量清理（kill + fill air）、离线 snapshot 导出 170 条命令 |
| 6 | 数据包结构/JSON/SNBT/隐私红线审计 | ✅ 通过 | 8 个 JSON 全部可解析；27 个 `.mcfunction` 语法/引用/SNBT 括号配平全过；MC 1.21 单数目录规范；无外联 URL、无 HTTP 客户端导入；主动禁用 `InLove`（无遗传）、无买卖/市场关键词 |
| 7 | 一期回归 | ✅ 通过 | 一期 5 个核心文件（`index.html`/`probe.py`/`config.example.yaml`/`Dockerfile`/`docker-compose.yml`）SHA-256 字节级未改动；一期 `verification/scripts/verify_probe.py` 全部断言复跑通过 |

---

## 验证 1：复用一期数据层

- 复跑 `python3 probe.py config.example.yaml <tmp>/data.json`：正常生成 2 只宠物 + 1 座墓碑（一期功能未受二期影响）。
- `mc_bridge.py --data <同一份 data.json> status` 运行前后对 `data.json` 与 `config.example.yaml` 计算哈希：**前后完全一致**，桥接器只读、绝不改写一期文件。
- `load_mc_config()` 正确解析 `mc_config.example.yaml`（嵌套 origin 坐标、布尔值、数字），并强制 `privacy.telemetry=False`、`rcon.allow_remote_rcon=False` 安全默认。

## 验证 2：宠物映射与状态联动

用 `mc/tests/sample_data.json`（含 6 只虚构宠物、5 个虚构账号）逐项断言：

| 输入字段 | 映射结果 | 断言 |
|---|---|---|
| 22 个一期品种（熊猫/柴犬/鹰/牛/猫头鹰/狐狸/鲸鱼/龙…） | 全部映射到安全原版实体（`panda/wolf/parrot/cow/allay/fox/dolphin/sniffer`…） | `ent.startswith("minecraft:")` |
| 地区留空（species=""，region="日本东京"） | 自动定品种狐狸 `minecraft:fox`；新加坡→熊猫、洛杉矶→鹰、法兰克福→牛；未知地区哈希稳定映射 | 地区规则命中 |
| `cpu_cores` 1/2/4/8/16 | 体型：娇小 0.72 → 偏小 0.92 → 中大 1.12 → 大只 1.32 → 巨无霸 1.55（严格递增） | 8 核 1G「大只+纤瘦」vs 1 核 8G「娇小+胖嘟嘟」 |
| `memory_gb` 1/2/4/8/16 | 胖瘦：纤瘦 → 匀称 → 微胖 → 胖嘟嘟 → 圆滚滚；血量 16→24→34→46→60 严格递增 | `m1[1] < m2[1] < …` |
| 负载高（load1=1.85/2核=0.925 ≥ 0.7） | `yssb_high_load` 标签 + 移动速度 0.13（喘气变慢）+ 每 3 秒白雾喘气粒子/音效 | speed==0.13 |
| 流量高（traffic_used_gb=430/500G = 86% ≥ 80%） | `yssb_hungry` 标签 + 每 10 秒喊饿播报 + 右键喂食；显式已用流量字段优先，兼容一期低配额推断 | 喊饿原因 "流量已用 430/500G" |
| `auto_renew:false` + 3 天到期 | `yssb_dying` + 头顶红字「⏳ 寿终倒计时 3 天 · 不续」 | 倒计时文案 |
| 磁盘 92% | `yssb_full_disk` + 头顶「🫃肚子撑」标记 | 标签命中 |
| `online:false` | `yssb_offline` + `NoAI:1b` + 零速度 + 灰色卧垫 + 狐狸原生蜷睡（SleepingX/Y/Z）+ 每 2 秒 Zzz 粒子 | 躺平 NBT |
| 宕机恢复 `online:true` | `NoAI:0b` + `data remove entity … SleepingX/Y/Z` 自动起身继续溜达 | 恢复命令生成 |
| MC 1.21.1 服务端 | 属性自动加前缀：`minecraft:generic.scale` / `minecraft:generic.movement_speed` | 跨版本兼容 |
| MC 1.21.5+（sign_format=snbt） | 全部命令 SNBT 严格配平校验通过 | validate_snbt |
| 水生（鲸鱼→dolphin） | `yssb_aquatic` 标签 + 每 2 秒强制补气 `Air:300s` 防陆地窒息 | 标签命中 |

## 验证 3：账号墓园

- `status: dead / coma` 过滤精确：5 个账号 → 4 座墓碑（排除 alive）；`alive` 账号进墓园入口「存活AI名录」告示牌（余额 620/1000）。
- **存活天数 3 路来源**：显式 `alive_days:186` → 186 天；`created_at 2026-01-01 → died_at 2026-04-11` 推算 → 100 天；昏迷号无来源 → 「存活 未登记」。
- 告示牌正面 4 行：`【R.I.P.】账号名 / 卒 2026-11-20 / 因:额度烧完 / 存活 186 天`；昏迷用桦木牌【抢救中】、拉黑用绯木牌+黑石碑。
- 双面 `is_waxed:1b` 涂蜡（玩家无法改字）+ `has_glowing_text:1b` 发光；背面刻墓志铭与献花/鸡蛋计数（拉黑号 `鸡蛋:233`）。
- 数据包右键函数 `tomb/offer_flower.mcfunction`：樱花瓣 + 爱心 + 绿星三段粒子 + 紫水晶风铃音效 + 墓前空地自动种虞美人。

## 验证 4：宠物名片串门零泄露

1. **恶意参数丢弃**：在一期名片链接后附加 `ip=198.51.100.42&domain=…&vendor=秘密云&cpu=4核8G&ssh_key=…&renew_price=¥38&token=sk-live-…` 共 8 个非白名单参数 → 全部进入 `discarded_keys`，`visitors.json` 仅存公开 5 字段 + 时间戳。
2. **极端字段污染**：把敏感串直接塞进公开字段值（`name=秘密云198.51.100.42节点`、`species=4核8G柴犬`、`status=ssh://root@203.0.113.77`、`garden=sk-live-secret999.tokyo-secret.internal.invalid`）→ 全部触发正则脱敏（≥5 处命中），落盘值为「已脱敏」占位。
3. **零泄露审计**：对 `visitors.json` 原文与全部访客 MC 命令流扫描 11 个敏感词（两个 IP、两个域名、`秘密云`、`4核8G`、SSH URI、`root@`、密钥、`renew_price`）→ **零命中**。
4. **反向名片（`mc_bridge.py card`）**：从含 `ip/domain/renew_price/秘密云/¥38` 字段的 data.json 生成名片链接 → 参数仅 `card/name/species/status/garden/vitality`，敏感词零带出。
5. 过程中修复的两处脱敏引擎缺陷（均已回写并回归）：
   - `\b` 词边界在 Unicode 下把汉字视作 `\w`，导致 `4核8G柴犬`、`域名+汉字` 漏检 → 改为显式 ASCII 断言；
   - ISO 时间戳 `T10:41:22` 被误判为 IPv6 → 收紧为 3 段以上十六进制。

## 验证 5：Mock RCON 端到端同步（真实 TCP Socket）

`MockRconServer` 在 `127.0.0.1` 随机端口实现 Valve Source RCON 二进制协议（含 MC 特有的「空包 + AUTH_RESPONSE」握手）：

- **远程拦截**：默认对非回环地址（198.51.100.99）抛「安全拦截」异常，杜绝凭据误发公网。
- **认证**：错误密码收到 `rid=-1` → 拒绝；正确密码走完整握手 → 通过。
- **首轮全量同步**（`--build-decor`）：发送 **179 条命令**并逐条收到响应，包含 `forceload add`（仅 3 个园区区块）、`summon minecraft:fox/panda/parrot/cow/dolphin/wolf`、`text_display` 头顶浮空牌、`interaction` 右键命中框、墓碑 `setblock + data merge block`。
- **哈希缓存**：data.json 与 visitors.json 无变化时再次同步 → 0 条命令、`skipped:true`（不重复刷实体）。
- **增量变更**：移除 1 只宠物 + 1 座墓碑 + 宕机狐狸恢复上线 → 重新同步仅下发变更（移除 6 条清理命令：3 kill 宠物 + 2 kill 墓碑 + 1 fill air 清地块；狐狸 `data remove SleepingX/Y/Z` 起身）。
- **无 RCON 离线导出**：`export` 子命令生成 `snapshot.mcfunction`（170 条命令）+ `sync_bindings.mcfunction` + `apply_high_load_speed.mcfunction`，适配 `enable-rcon=false` 的最小攻击面部署。

## 验证 6：数据包完整性与隐私红线

- `pack.mcmeta`：`pack_format: 48`，`supported_formats: 48..61`（覆盖 MC 1.21 ~ 1.21.4）。
- **MC 1.21 单数目录规范**：全树无 `functions/`、`advancements/`、`predicates/`、`loot_tables/` 旧版复数目录。
- 8 个 JSON（pack.mcmeta、3 个交互进度 advancement、3 个 item tag、2 个 function tag）全部可解析；3 个 advancement `rewards.function` 引用的 `.mcfunction` 全部存在。
- 27 个 `.mcfunction`：无前导斜杠、内部 `function yssb:…` 调用目标全部存在、所有 SNBT 片段括号/引号严格配平。
- **隐私红线**：数据包全文无 `http://` / `https://` 外联；桥接器 Python 代码无 `urllib.request` / `http.client` / `requests` 导入（零上报后门）。
- **边界红线**：主动禁用求爱状态（`InLove:0`，明确不做遗传）；全文无 breed/offspring/auction/shop/market/trade 等遗传与买卖市场关键词。

## 验证 7：一期回归

- 一期 5 个核心文件 SHA-256 与二期开工前基线完全一致（`index.html` 视觉与渲染逻辑一字未动）。
- 复跑一期 `verification/scripts/verify_probe.py`：到期提醒 Mock 推送、7/3/1 天档位、去重、续费重置、脱敏全部断言通过（`ALL FEATURE 1 TESTS PASSED!`）。
- 验证后清理全部 `__pycache__` 与临时目录，交付包内无字节码缓存。

## CLI 冒烟实测（`mc_bridge.py`）

```
$ python3 mc_bridge.py --data tests/sample_data.json status
遥测状态：关闭（默认 telemetry=false，零外部上报、零后门）。
数据源：…/sample_data.json（园子：星河小园）
宠物数量：6 | 墓碑数量：4 | 当前访客：0
  - 东京高负载狐: 实体=minecraft:fox | 体型=偏小(2核) | 胖瘦=匀称(2G) | scale=0.92 | 速度=0.13 | 状态=高负载喘气 | 喘气变慢 | 喊饿:流量已用 430/500G
  - 新加坡胖墩熊猫: 实体=minecraft:panda | 体型=娇小(1核) | 胖瘦=胖嘟嘟(8G) | scale=0.88 | 速度=0.22 | 状态=精神抖擞
  - 美西瘦高大鹰: 实体=minecraft:parrot | 体型=大只(8核) | 胖瘦=纤瘦(1G) | scale=1.21 | 速度=0.29 | 状态=精神抖擞
  - 临终三日老牛: 实体=minecraft:cow | 体型=中大(4核) | 胖瘦=微胖(4G) | scale=1.25 | 速度=0.24 | 状态=临终关怀中
  - 宕机躺平柴犬: 实体=minecraft:fox | … | 速度=0.0 | 状态=离线躺平
  - 冰岛鲸鱼节点: 实体=minecraft:dolphin | 体型=巨无霸(12核) | 胖瘦=圆滚滚(16G) | scale=1.85 | 速度=0.2 | 状态=精神抖擞
  - [墓碑] 显式天数阵亡号 (dead) | 告示牌正面：【R.I.P.】显式天数阵亡号 / 卒 2026-11-20 / 因:额度烧完 / 存活 186 天
  …

$ python3 mc_bridge.py --data tests/sample_data.json card 东京高负载狐
https://card.example.invalid/?card=1&name=%E4%B8%9C%E4%BA%AC%E9%AB%98%E8%B4%9F%E8%BD%BD%E7%8B%90&species=%E7%8B%90%E7%8B%B8&status=%E9%AB%98%E8%B4%9F%E8%BD%BD%E5%96%98%E6%B0%94&garden=%E6%98%9F%E6%B2%B3%E5%B0%8F%E5%9B%AD&vitality=58

$ python3 mc_bridge.py --data tests/sample_data.json export --out <tmp>/snapshot.mcfunction
[OK] 离线同步函数已写入：<tmp>/snapshot.mcfunction（共 170 条命令：宠物 6、墓碑 4、访客 0）
```

## 已知边界（如实说明）

- 本机未安装 Java / Minecraft，无法启动真实 MC 服务端做画面级实测；已用「真实 TCP Socket 二进制协议 Mock + 全量命令 SNBT/JSON 静态校验 + MC 1.21 规范审计」三层替代验证。命令模板均按 1.21~1.21.4 官方 Wiki 语法编写（告示牌 `front_text/back_text/is_waxed`、`text_display` 单组件多行文本、`interaction` 命中框、`player_interacted_with_entity` 进度触发、单数目录、属性 ID 前缀分版本处理）。
- 1.21.5+ 的 SNBT 文本组件格式已预留 `world.sign_format: "snbt"` 开关并通过 SNBT 配平校验，但未在真实 1.21.5 服务端实测。

---

## 最终版追加验证（2026-12-16，段 1~6）

### 套件与结果

- `mc/tests/verify_mc_phase2.py`：**`ALL 13 PHASE-2 MC VERIFICATION SUITES PASSED!`**
  - 段 1：夜晚照度（新增 `audit_night_light.py`）。
  - 段 2：访客账号绑定 + 找宠物（第 9 组）。
  - 段 3：喂食/摸头/献花/点灯/留言（第 10 组）。
  - 段 4：串门名片 + 合影（第 11 组）。
  - 段 5：萤火虫 + 晨报牌（第 12 组）。
  - 段 6：找宠物寻宝小游戏（第 13 组）。
- `mc/tests/audit_night_light.py`：**通过**。访客 0/18 人均为最低 **10 级**，低于 10 级 **0 个**；仅 15 级高亮源单独照明最低仍为 10 级；当前道路/地面目标 **12,106** 个。
- 每段交付包都已重新解压后复跑上述验证；最终整包另行复跑（见最终交付记录）。

### 第 13 组：找宠物寻宝小游戏验证明细

- 入口「寻宝台」交互进度 `yssb:interact/hunt`、奖励函数 `yssb:hunt/start`、tick 兜底全部存在；0 访客/0 宠物时也有兜底文案。
- 6 只服务器宠物 + 2 位访客 = 8 个目标：`hunt_roll` 随机范围 `1..8`、8 条线索、8 个命中分支、8 个目标失踪分支；命中半径 3 格。
- 目标仅公布园区、品种、状态、名字字数，不直接公布名字；成功揭晓函数才公布目标名字与园区。
- 命中后 `yssb_hunt_wins` 个人累计 +1、发放绿宝石 ×1、粒子与音效、全员广播；目标在同步后离开园区会自动结束本轮。
- 寻宝台标签独立（不挂 `yssb_desk`），不与绑定台/寻宠台/名片台/合影点/晨报牌串触发。
- 离线导出真实写入 `generated/hunt_roll.mcfunction`、`generated/hunt_check.mcfunction`、`generated/hunt_reveal.mcfunction`；无敏感信息泄漏。

### 全量数据包最终规模

- 当前全量套件第 6 组审计：14 个 JSON、67 个 `.mcfunction`、8 个交互进度，全部引用目标存在、SNBT 配平、无外联/无遗传/无买卖市场关键词。
- 生成函数包括：`sync_bindings`、`apply_high_load_speed`、`home_anchors`、`park_ambience`、`bind_capture_pet`、`bind_capture_visitor`、`find_bound`、`tomb_light_dispatch`、`visitor_cards`、`photo_pose`、`morning_report`、`hunt_roll`、`hunt_check`、`hunt_reveal`、`snapshot`。

### 仍未完成的真实服实测

- 本机没有安装 Minecraft 1.21+ 服务端与客户端（只找到 JDK 17 与 Android Studio 自带 Java 25），网络下载通道也不可用，**真服画面级实测截图未能在此环境完成**。
- 已完成的替代验证是：真实 TCP Socket Mock RCON 二进制协议端到端 + 世界方块回放/照度审计 + 数据包 JSON/SNBT/函数引用静态审计 + 8 目标生成函数与离线导出断言。真实服务端验收时请重点检查：寻宝台右键是否出新线索、靠近目标 3 格是否命中并发绿宝石、0 访客时是否提示、晨报牌/萤火虫是否仍在。
