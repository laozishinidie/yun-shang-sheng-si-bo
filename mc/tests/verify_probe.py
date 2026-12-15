from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

PROJ = str(Path(__file__).resolve().parents[2])
TMP = tempfile.mkdtemp(prefix="yssb_verify_")
os.makedirs(TMP, exist_ok=True)
sys.path.insert(0, PROJ)
import probe  # noqa: E402

today = date.today()
def iso_plus(delta):
    return (today + timedelta(days=delta)).isoformat()

print("=== 1. 验证示例配置（占位符/未配置 TG）自动跳过且不报错 ===")
cfg_example = probe.parse_config(os.path.join(PROJ, "config.example.yaml"))
assert cfg_example["garden"]["telemetry"] is False
assert cfg_example["garden"]["demo_mode"] is False
assert cfg_example["notifications"]["telegram"]["enabled"] is False
assert cfg_example["notifications"]["telegram"]["bot_token"] == "YOUR_TELEGRAM_BOT_TOKEN"
assert cfg_example["notifications"]["telegram"]["chat_id"] == "YOUR_TELEGRAM_CHAT_ID"
res_example = probe.check_expiry_reminders(cfg_example, state_path=os.path.join(TMP, "ex_state.json"))
assert res_example["notifiers_skipped"] is True
assert res_example["triggered"] == []
print("PASS: 示例配置自动跳过 Telegram，不报错")

print("\n=== 2. 验证无 notifications 段的配置也自动跳过不报错 ===")
no_notif_yaml = os.path.join(TMP, "no_notif.yaml")
with open(no_notif_yaml, "w", encoding="utf-8") as f:
    f.write(f"""garden:
  nickname: "无提醒测试园"
  telemetry: false
servers:
  - name: "临期七日熊猫"
    region: "示例地区A"
    species: "熊猫"
    expire_date: "{iso_plus(7)}"
    ssh:
      host: "example.invalid"
accounts:
  - name: "临期一日账号"
    status: "alive"
    quota_left: 120
    quota_total: 1000
    expire_date: "{iso_plus(1)}"
""")
p_skip = subprocess.run(
    [sys.executable, os.path.join(PROJ, "probe.py"), "--reminders-only", no_notif_yaml],
    capture_output=True, text=True, check=True
)
print(p_skip.stdout.strip())
assert "跳过本次提醒" in p_skip.stdout
print("PASS: 无 notifications 配置自动跳过且不报错")

print("\n=== 3. 验证 --dry-run 命令行输出触发日志（使用测试配置） ===")
test_yaml_path = os.path.join(TMP, "test_reminder.yaml")
with open(test_yaml_path, "w", encoding="utf-8") as f:
    f.write(f"""garden:
  nickname: "验证园子"
  telemetry: false
  demo_mode: false

notifications:
  telegram:
    enabled: true
    bot_token: "LOCAL_DRYRUN_TEST_TOKEN"
    chat_id: "123456789"

servers:
  - name: "临期七日熊猫"
    region: "示例地区A"
    species: "熊猫"
    cpu_cores: 2
    memory_gb: 2
    disk_gb: 40
    expire_date: "{iso_plus(7)}"
    auto_renew: false
    ssh:
      host: "10.0.0.99"
      port: 22
      user: "root"
      key_path: "~/.ssh/id_secret_test"

  - name: "临期三日柴犬"
    region: "示例地区B"
    species: "柴犬"
    cpu_cores: 4
    memory_gb: 4
    disk_gb: 80
    expire_date: "{iso_plus(3)}"
    auto_renew: true
    ssh:
      host: "secret-server.example.com"

  - name: "远期十日老牛"
    region: "示例地区D"
    species: "牛"
    expire_date: "{iso_plus(10)}"
    ssh:
      host: "example.invalid"

accounts:
  - name: "临期一日账号"
    status: "alive"
    quota_left: 120
    quota_total: 1000
    expire_date: "{iso_plus(1)}"
    note: "内部备注含商家名秘密云"

  - name: "已阵亡账号"
    status: "dead"
    died_at: "{iso_plus(-5)}"
    expire_date: "{iso_plus(1)}"
    cause: "额度烧完"
""")

dry_state = os.path.join(TMP, "dry_state.json")
if os.path.exists(dry_state):
    os.remove(dry_state)
p_dry = subprocess.run(
    [sys.executable, os.path.join(PROJ, "probe.py"), "--reminders-only", "--dry-run", test_yaml_path, os.path.join(TMP, "unused.json"), "--state-file", dry_state],
    capture_output=True, text=True, check=True
)
print(p_dry.stdout.strip())
assert not os.path.exists(dry_state), "dry-run should not mutate state file"
assert "临期七日熊猫" in p_dry.stdout and "剩余天数：7 天" in p_dry.stdout
assert "临期三日柴犬" in p_dry.stdout and "剩余天数：3 天" in p_dry.stdout
assert "临期一日账号" in p_dry.stdout and "剩余天数：1 天" in p_dry.stdout
assert "远期十日老牛" not in p_dry.stdout
assert "已阵亡账号" not in p_dry.stdout
print("PASS: --dry-run 准确命中 7/3/1 天服务器与活跃账号，跳过非档位与已阵亡账号，未写状态文件")

print("\n=== 4. 验证示例配置完整运行 probe.py，data.json 不含敏感配置 ===")
out_example = os.path.join(TMP, "data_example.json")
state_example = os.path.join(TMP, "state_example.json")
p_ex = subprocess.run(
    [sys.executable, os.path.join(PROJ, "probe.py"), os.path.join(PROJ, "config.example.yaml"), out_example, "--state-file", state_example],
    capture_output=True, text=True, check=True
)
print(p_ex.stdout.strip())
with open(out_example, encoding="utf-8") as f:
    raw_data = f.read()
for forbidden in ["bot_token", "chat_id", "YOUR_TELEGRAM", "ssh", "key_path", "example.invalid", "notifications"]:
    assert forbidden not in raw_data, f"data.json leaked {forbidden}!"
parsed_out = json.loads(raw_data)
assert parsed_out["accounts"][0]["days_to_expire"] is not None
print("PASS: data.json 不含 notifications/ssh/token/chat_id 等敏感字段，且账号含 days_to_expire")

print("\n=== 5. 验证本地 Mock Telegram API 真实 HTTP POST + 7/3/1 去重 + 续费重置 + Email 预留接口 ===")
received = []

class MockTGHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        received.append({"path": self.path, "body": body})
        resp = json.dumps({"ok": True, "result": {"message_id": len(received)}}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format, *args):
        pass

server = HTTPServer(("127.0.0.1", 0), MockTGHandler)
port = server.server_address[1]
t = threading.Thread(target=server.serve_forever, daemon=True)
t.start()

test_cfg = {
    "garden": {"nickname": "测试园子", "telemetry": False},
    "notifications": {
        "telegram": {
            "enabled": True,
            "bot_token": "TEST_LOCAL_MOCK_TOKEN",
            "chat_id": "10086_TEST_CHAT",
            "api_base": f"http://127.0.0.1:{port}",
        },
        "email": {
            "enabled": True,
            "smtp_host": "smtp.example.invalid",
            "to": "user@example.invalid",
        },
    },
    "servers": [
        {"name": "测试七日猫", "expire_date": "2026-12-21"},
        {"name": "测试三日柴犬", "expire_date": "2026-12-17"},
        {"name": "测试十日鹰", "expire_date": "2026-12-24"},
    ],
    "accounts": [
        {"name": "测试一日账号", "status": "alive", "expire_date": "2026-12-15"},
        {"name": "测试三日账号", "status": "dying", "expire_date": "2026-12-17"},
        {"name": "已阵亡账号", "status": "dead", "expire_date": "2026-12-15"},
    ],
}
state_file = os.path.join(TMP, "test_reminder_state.json")
if os.path.exists(state_file):
    os.remove(state_file)

r1 = probe.check_expiry_reminders(test_cfg, state_path=state_file, today=date(2026, 12, 14))
assert len(r1["triggered"]) == 4 and len(received) == 4, (r1, received)
for req in received:
    assert req["path"] == "/botTEST_LOCAL_MOCK_TOKEN/sendMessage"
    assert str(req["body"]["chat_id"]) == "10086_TEST_CHAT"
    txt = req["body"]["text"]
    assert "名字：" in txt and "剩余天数：" in txt and "到期日期：" in txt

# 同日第二次检查（验证去重）
r2 = probe.check_expiry_reminders(test_cfg, state_path=state_file, today=date(2026, 12, 14))
assert len(r2["triggered"]) == 0 and len(r2["skipped_dedup"]) == 4 and len(received) == 4

# 4 天后（2026-12-18）：七日猫进入 3 天档；十日鹰剩 6 天首次进入 7 天区间，按补发语义一并发送
# 已过期目标（三日柴犬/一日账号/三日账号）直接跳过，不进 skipped_dedup
r3 = probe.check_expiry_reminders(test_cfg, state_path=state_file, today=date(2026, 12, 18))
assert {item["key"] for item in r3["triggered"]} == {
    "server:测试七日猫:2026-12-21:3",
    "server:测试十日鹰:2026-12-24:7",
}
assert len(r3["skipped_dedup"]) == 0 and len(received) == 6

# 6 天后（2026-12-20）：七日猫进入 1 天档；十日鹰 7 天档已发，进 skipped_dedup
r4 = probe.check_expiry_reminders(test_cfg, state_path=state_file, today=date(2026, 12, 20))
assert {item["key"] for item in r4["triggered"]} == {"server:测试七日猫:2026-12-21:1"}
assert set(r4["skipped_dedup"]) == {"server:测试十日鹰:2026-12-24"} and len(received) == 7

# 同日重复运行 -> 0 新增，七日猫与十日鹰各记一条去重
r5 = probe.check_expiry_reminders(test_cfg, state_path=state_file, today=date(2026, 12, 20))
assert len(r5["triggered"]) == 0
assert set(r5["skipped_dedup"]) == {"server:测试七日猫:2026-12-21", "server:测试十日鹰:2026-12-24"}
assert len(received) == 7

# 续费后更换到期日 -> 新日期 7 天档位正常触发，十日鹰仍去重
test_cfg["servers"][0]["expire_date"] = "2026-12-27"
r6 = probe.check_expiry_reminders(test_cfg, state_path=state_file, today=date(2026, 12, 20))
assert {item["key"] for item in r6["triggered"]} == {"server:测试七日猫:2026-12-27:7"}
assert set(r6["skipped_dedup"]) == {"server:测试十日鹰:2026-12-24"} and len(received) == 8

# 验证 EmailNotifier 接口占位抛出 NotImplementedError
email_n = probe.EmailNotifier(test_cfg["notifications"]["email"])
assert email_n.is_configured() is False
try:
    email_n.send("t", "m")
    raise AssertionError("EmailNotifier.send should raise NotImplementedError")
except NotImplementedError as e:
    print("PASS: EmailNotifier 接口占位行为正确 ->", e)

with open(state_file, encoding="utf-8") as f:
    st_raw = f.read()
assert "TEST_LOCAL_MOCK_TOKEN" not in st_raw and "10086_TEST_CHAT" not in st_raw

server.shutdown()

print("\n--- 本地 Mock Telegram API 收到的完整消息（共 7 条，同档位零重复） ---")
for i, req in enumerate(received, 1):
    print(f"[{i}] POST {req['path']} chat_id={req['body']['chat_id']}")
    for line in req["body"]["text"].splitlines():
        print("    " + line)
print("\nALL FEATURE 1 TESTS PASSED!")
