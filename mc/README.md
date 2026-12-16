# 云上生死簿 · 二期 MC 大世界版

把一期自托管的「服务器宠物园 + 账号墓地 + 宠物名片串门」搬进 Minecraft Java 1.21+ 世界：

- `datapacks/yunshang_shengsibo/`：标准 Minecraft 1.21（`pack_format: 48`，兼容 `1.21 ~ 1.21.4`）原生数据包，零编译开箱即用；
- `mc_bridge.py` + `mc_bridge/`：纯 Python 3 标准库同步桥接器，直接只读复用一期 `probe.py` 生成的同一份 `data.json` 和 `config.yaml`；
- `mc_config.example.yaml`：桥接器与园区坐标配置示例；
- [`DEPLOYMENT.md`](DEPLOYMENT.md)：完整部署说明（**内存要求、域名防攻击、进服收集明说**三笔账 + 装法与排错）；
- [`VERIFICATION.md`](VERIFICATION.md)：二期本地逐项验证说明与自动化测试实跑记录。

## 快速开始

```bash
# 1. 复制数据包到 MC 服务端 world/datapacks/ 后在游戏内执行 /reload
cp -r datapacks/yunshang_shengsibo /path/to/mc-server/world/datapacks/

# 2. 本地离线预览映射结果（直接读一期 data.json）
python3 mc_bridge.py --data ../data.json status

# 3. 方式一：通过本机 RCON 实时同步（密码推荐走环境变量）
export YSSB_RCON_PASSWORD="your-strong-rcon-password"
python3 mc_bridge.py --mc-config mc_config.yaml sync --force --build-decor

# 4. 方式二：零 RCON 离线导出 .mcfunction 快照
python3 mc_bridge.py --mc-config mc_config.yaml export

# 5. 添加一期宠物名片链接为访客宠物（严格只保留公开 5 字段）
python3 mc_bridge.py --mc-config mc_config.yaml visit add "https://example.invalid/?card=1&name=示例熊猫&species=熊猫&status=精神抖擞&garden=星河小园&vitality=76"
```

## 园区景观

`--build-decor` 同步时自动铺设完整园区景观（固定坐标、重复同步幂等不叠加）：宠物园每宠半开放窝棚（拼色楼梯顶+地毯）、食盆、角落池塘、树与花丛、石板小径与路灯；墓园入口拱门（悬挂灵魂灯）、每碑长明灯、祭坛蜡烛、枯树与混铺地面；访客驿站橡木拱门与盆栽；宠物园东门与墓园西门之间自动修连接道路（坐标由两园边界推导，两园同高且 z 范围有交集时生成）。建筑避让宠物/墓碑槽位，不影响右键交互。

## 本地验证

无需启动真实 MC 服务端，即可在本机运行完整自动化验证套件（Mock RCON 协议 + 世界状态模拟 + SNBT/JSON 数据包语法校验 + 隐私脱敏审计 + 一期回归）：

```bash
python3 tests/verify_mc_phase2.py
```

详细验证报告见 [`VERIFICATION.md`](VERIFICATION.md)。
