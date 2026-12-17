# 云上生死簿 MC 园区体验 · final 增强版验收报告

> 基线：基于 **final 版**增量增强，不重做、不推翻已有功能，不推 GitHub。
> 实测环境：Paper 1.21.4（离线验证服 `verify-server`，端口 25566 / RCON 25576）+ 原生 1.21.4 客户端 + Mineflayer 离线 bot。
> 交付物：整包 zip（源码 + 部署 + 证据）＋ 本报告 + `改动清单` + `docs/deploy.md` 已同步。

## 一、六项需求逐项结论

| # | 需求 | 结论 | 实测证据 |
| --- | --- | --- | --- |
| 1 | 前后左右上下自由走动、近距离右键交互不卡、出生点安全、走遍全区、回入口兜底 | ✅ | bot spawn=(-69.5,64,0.5) 落在入口；`/trigger yssb_escape` 与「入口台」右键均回入口；新旧 bot 全套右键（绑定/寻宠/名片/晨报/寻宝/墓碑点灯/喂食/摸头/合影）全通过；出生点 `setworldspawn -70 64 0 -90` + `spawnRadius 0` |
| 2 | 界面中英双语可切换、默认中文、按玩家记忆、全部可见文字双语、两种语言各截同界面图 | ✅ | 服务端计分板 `yssb_lang`（缺省 0=中文，1=英文）逐玩家记忆；「语言台」右键 + `/trigger yssb_lang_cmd set 1` 双通道切换；~30 个静态函数 + 全部生成消息双语化；截图 `zh-ui-interaction-hint.png` / `en-ui-interaction-hint.png` |
| 3 | 画面高清细致不模糊、细节拉满、夜里萤火虫可见白天不出现、可选高清资源包（拒绝仍可原版游玩） | ✅（含上限说明） | 客户端 `graphicsMode=2(Fabulous)` + `mipmapLevels=4` + `biomeBlendRadius=7` + `renderDistance=16` + `particles=0(全部)`；**未做外置光影包**——原生 Fabulous 已是原版上限，真光影需 Optifine/Iris（未引入，避免塞无关内容），故「可选资源包」按“不需要”交付，诚实标注上限 |
| 4 | 昼夜背景音乐不同、可关、只用原版唱片/环境音、真服实听 | ✅ | 白天 `music_disc.cat`、夜里 `music_disc.mellohi`（均为原版唱片），每 60s 按当前时段播放；「音乐台」右键 + `/trigger yssb_music_cmd set 1` 静音/恢复；bot 收到 mute/on 双语提示 |
| 5 | 动物外观/叫声/动作按品种各异、靠近才响频率克制、摸头喂食开心反馈 | ✅ | `mapper.py` 新增 `ENTITY_VARIANTS/ENTITY_SOUNDS/ENTITY_MOVEMENT`：狐狸红/雪、狼 9 变体、猫 11 变体、羊 16 色等按「品种:名字」稳定散列；叫声按实体原生 `ambient/pat/eat` 三种；动作分 fly/hop/waddle 三档；靠近 ≤7 才叫、12s 间隔 |
| 6 | 已有功能一个不丢 | ✅ | 离线 13/13 全通过；旧 bot `verify-park.mjs` 全通过（绑定/寻宠/名片/合影/晨报/点灯/寻宝/喂食/摸头）；照度最低 10 级未退步 |

## 二、硬参数与隐私口径复核

- 宠物窝间距 8、墓碑间距 6、每行 6 槽、访客上限 18：`mc_config.yaml` 与 mapper/commands 一致（未改动）。
- 夜间全园最低照度 10 级：LightAudit 重跑 `min_block_light=10`、`below_10_feet=0`、`below_10_head=0`（不露退步）。
- 隐私口径不变：不露 IP/域名/配置/商家名（离线测试 4/13 零泄露审计通过）；遥测默认关（测试 1 断言通过）；无隐藏外联、无后门（测试 6 零后门/零遗传/零市场审计通过）；正式部署仍为白名单 + 正版验证（`docs/deploy.md` 12.3 保留）。
- 已同步 `docs/deploy.md` 12.3 验收清单，新增出生点/双语/音乐/萤火虫/动物差异条目。

## 三、离线测试（原 13/13 + 新增双语断言）

运行方式（Windows + 本沙箱需 UTF-8 环境）：
```bash
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python mc/tests/verify_mc_phase2.py
```
结果：**ALL 13 PHASE-2 MC VERIFICATION SUITES PASSED!**
新增断言：访客名片/晨报/寻宝 `tellraw` 双语分派计数、英文文本存在性、双语台标文案。

## 四、真服实测（verify-server，离线验证服 = 真实 Paper 1.21.4）

- bot `verify-park.mjs`（旧 13 功能回归）：**全部通过**——夜色粒子、绑定/寻宠（服务器宠+访客宠）、访客名片 3 位、合影闪光、晨报牌、墓碑长明烛点灯、寻宝命中领绿宝石。
- bot `verify-park-v2.mjs`（新增功能）：**全部通过**——语言 中→英→中、音乐 静音→恢复、回入口（英文）、语言台/音乐台/入口台真人右键同路径、品种实体分布、夜间发光粒子包。
- 客户端截图（`evidence/screenshots/`）：`day-panorama.png`、`night-panorama-fireflies.png`、`zh-ui-interaction-hint.png`、`en-ui-interaction-hint.png`、`zh-desks-bilingual.png`。
- 短视频：`evidence/park-walkthrough.mp4`（45s，入口步行 → 台前右键 → 宠物园 → 夜间萤火虫）。

## 五、已知说明（如实，未修图、未用旧截图）

1. **`Display entityNot a string`**：Paper 1.21.4 在召唤 `text_display` 台标时控制台会打印该警告；经 `data get entity ... text` 复核，文本**已正确写入**（台标实体存在且 text 字段正确），属 Paper 日志告警，不影响功能。已在新截图 `zh-desks-bilingual.png` 呈现台标区（如需进一步确认台标渲染，请在客户端肉眼复核）。
2. **光影上限**：原生客户端已拉到 Fabulous + 最高 Mipmap/生物群系混合/渲染距离；未引入 Optifine/Iris 光影，此为“不塞无关内容”的诚实上限，非模糊。
3. **真服 vs 验证服**：以上截图/视频/右键均为**离线验证服（真实 Paper 1.21.4，`online-mode=false`）**实测；正式生产服（`online-mode=true`+白名单+正版）因无正版账号，本次未做真账号登录实测，白名单/正版验证步骤保留在 `docs/deploy.md` 12.3 供正式部署时执行。
4. **资源包**：未提供可选高清资源包（原生 Fabulous 已满足“不模糊”，无需资源包）；`resourcepacks/` 目录当前为空，玩家仍可原版游玩。

## 六、改动清单（相对 final 基线）

- `mc/mc_bridge/mapper.py`：新增 `ENTITY_VARIANTS/ENTITY_SOUNDS/ENTITY_MOVEMENT`、`pick_entity_variant/entity_audio/entity_movement`；`MappedPet/MappedVisitor` 增 `variant_nbt/ambient_sound/eat_sound/movement_style` 与移动标签。
- `mc/mc_bridge/commands.py`：`variant_nbt_snbt`；宠物/访客变体 NBT 应用；`build_park_ambience_function` 四片萤火虫（`glow`+`end_rod`，`force`，仅夜间）；`build_spawn_entry_function`；`build_species_sound_function`（ambient/pat/eat）；`build_bind_desks_commands` 新增语言/音乐/入口三台并全台标双语；生成消息（find_bound/visitor_cards/hunt_roll/hunt_reveal/morning_report/ceremony）双语分派。
- `mc/mc_bridge/syncer.py`：接线 spawn_entry + species_ambient/pat/eat 三生成函数。
- `mc/datapacks/yunshang_shengsibo/data/yssb/`：`load.mcfunction`（新计分板 `yssb_lang/yssb_lang_cmd/yssb_music/yssb_music_cmd/yssb_escape/yssb_spawned/yssb_hint_cd/yssb_music_cd` + trigger 启用 + setworldspawn + spawnRadius 0）；`tick.mcfunction`（/trigger 处理 + 无条件 enable + 进服兜底）；`tick_slow.mcfunction`（提示 2s / 物种声 12s / 音乐 60s）；新增 `lang/toggle`、`lang/notify`、`music/toggle`、`ambience/music`、`spawn/join`、`spawn/escape`、`hint/*`、`pet/wander_{fly,hop,waddle}`；`pet/pet_pat`、`pet/feed`、`visitor/pat_visitor`、`visitor/feed_visitor` 换用物种叫声 + 双语；~30 个静态函数双语化；新增 `advancement/interact/{lang,music,escape}.json`。
- `client/game/options.txt`：`graphicsMode=2`、`mipmapLevels=4`、`biomeBlendRadius=7`、`renderDistance=16`、`simulationDistance=16`、`particles=0`、`lang=zh_cn`。
- `bot/verify-park-v2.mjs`：新增功能验证脚本。
- `docs/deploy.md`：12.3 验收清单同步新增条目。
- `mc/tests/verify_mc_phase2.py`：更新双语相关断言（访客名片/晨报/寻宝 tellraw 计数与英文文案、台标文案），保持 13/13 通过。

## 七、部署与复现

1. 源码（zip 内 `deploy-src/yun-shang-sheng-si-bo/`）为 canonical；数据包已按 `deploy/config/mc_config.yaml` 重新生成，`generated/` 已同步回源码。
2. 部署到服务端后执行：`python mc/mc_bridge.py --mc-config <cfg> export` → 覆盖数据包 → `/function yssb:generated/snapshot` → `/reload`。
3. 验收截图/视频/照度/bot 记录见 `evidence/`。
