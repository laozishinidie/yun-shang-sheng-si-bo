# 云上生死簿 · 正式部署方案

> 面向一台 Linux 主机，同时部署 Web 仪表盘、探针、Minecraft Java 1.21+ 服务端与同步桥接器。
> 示例域名为 `example.com`（RFC 2606 保留域名），示例 IPv4 为 `203.0.113.10`（RFC 5737 文档地址），**全部要替换成真实值**。
> 文中尖括号 `<...>` 是占位符，复制命令时连尖括号一起替换，不要原样执行。
> 本文只提供步骤、配置和验收方法，**不代为注册域名、不代为实名、不代为付款、不代推 GitHub**。凡标有【需店主本人操作】的事项，必须由店主本人在对应服务商处完成。

## 目录

- [1. 部署架构与边界](#1-部署架构与边界)
- [2. 需店主本人操作的事项](#2-需店主本人操作的事项)
- [3. 域名选择与解析](#3-域名选择与解析)
- [4. 主机准备与基线加固](#4-主机准备与基线加固)
- [5. 正式 Web 站部署](#5-正式-web-站部署)
- [6. MC 服务器部署](#6-mc-服务器部署)
- [7. 防攻击：限流、封禁、白名单](#7-防攻击限流封禁白名单)
- [8. 收集口径与可选遥测（默认关）](#8-收集口径与可选遥测默认关)
- [9. 数据备份与回滚](#9-数据备份与回滚)
- [10. 演示站与正式站的区别](#10-演示站与正式站的区别)
- [11. 一页式部署步骤](#11-一页式部署步骤)
- [12. 验收清单](#12-验收清单)
- [13. 日常运维与升级](#13-日常运维与升级)
- [14. 常见故障](#14-常见故障)

---

## 1. 部署架构与边界

```text
公网
 ├─ panel.example.com (HTTPS + Basic Auth / IP 白名单)
 │     └─ Nginx 静态站：只允许 /、/index.html、/data.json
 │           └─ 探针 systemd timer 每 5 分钟用 SSH 采集 → 原子替换 data.json
 ├─ mc.example.com (SRV → 25565，online-mode=true，白名单)
 │     └─ Paper/Vanilla 1.21.4（systemd）
 │           ├─ RCON 25575 仅本机 → mc_bridge.py sync
 │           └─ world/datapacks/yunshang_shengsibo（数据包与生成函数）
 └─ 演示站（GitHub Pages）只放 index.html，用 ?demo=1 的内置虚构数据
```

三条硬边界：

1. **正式 `data.json` 只从受保护的 Web 站提供**，演示站、公开名片站点不读取真实数据。
2. **RCON 25575 不暴露公网**；MC 保持 `online-mode=true` 和 `white-list=true`。
3. **遥测默认关闭**；当前版本没有任何外发遥测端点。配置开关只作为显式声明位。

---

## 2. 需店主本人操作的事项

以下事项涉及账户、实名、付款或平台合同，**需店主本人操作**；本方案不代办：

| 事项 | 归属 | 说明 |
| --- | --- | --- |
| 购买/续费域名、选择注册商、接收注册局验证邮件 | 【需店主本人操作】 | 包括 ICANN 验证、转移锁、注册商账号与支付方式 |
| 域名实名认证 | 【需店主本人操作】 | 按注册商要求提交主体资料；本文档不提供代实名 |
| 境内主机的 ICP 备案 / 公安备案 | 【需店主本人操作】 | 若服务器或 CDN 在中国大陆，需按属地要求完成；未备案前不要解析到境内主机 |
| VPS/云主机购买、续费、实名 | 【需店主本人操作】 | 云厂商控制台、支付方式、企业/个人认证 |
| DNS 托管账号、API Token、DNSSEC、Cloudflare 等账号 | 【需店主本人操作】 | 文档中的 DNS 记录由店主在控制台录入或授权后的 API 写入 |
| Let's Encrypt / 证书邮箱 | 【需店主本人操作】 | 证书本身免费自动签发；邮箱和域名控制权由店主掌握 |
| 可选：Telegram Bot Token、异地备份存储、DDoS/TCP 防护、高防 IP | 【需店主本人操作】 | 可能产生费用；凭据由店主保存，不写进仓库 |
| GitHub 仓库推送、GitHub Pages 开关、自定义域名 | 【需店主本人操作】 | 本文档不执行推送 |

> 不要把真实密码、私钥、Bot Token、RCON 密码、`config.yaml`、`data.json`、`history.jsonl` 发给任何人或提交到 GitHub。

---

## 3. 域名选择与解析

### 3.1 域名与子域规划

建议只买一个正式域名，再分子域：

| 用途 | 示例 | 说明 |
| --- | --- | --- |
| 正式 Web 面板 | `panel.example.com` | 真实 `data.json`，必须 HTTPS + 访问控制 |
| MC 服务器 | `mc.example.com` | 配合 `_minecraft._tcp` SRV 记录，默认 25565；DNS Only（不要套普通 HTTP CDN） |
| 公开演示站 | `demo.example.com`（可选） | CNAME 到 GitHub Pages；没有该子域也可直接用 `https://laozishinidie.github.io/yun-shang-sheng-si-bo/?demo=1` |
| 公开宠物名片（可选，推荐） | `card.example.com` | 只放 `index.html`，不放 `data.json`，供朋友免登录看名片 |

选域名时建议：

- 选支持 DNSSEC、可导出记录、支持 API 的注册商/权威 DNS；别用来历不明的免费域名或公共测试域名；
- `.com` / `.net` / `.cn` 均可，正式对外优先可记忆、可续费的域名；不要用真实机器名、个人电话或身份证号当域名；
- 初次上线把 TTL 设为 `300` 秒方便调整，稳定后可改 `3600`；
- 只在正式站点使用根域的子域，**不要让 `panel` 和 `demo` 指向同一份真实数据目录**；
- 服务器有 IPv6 才添加 AAAA，否则不要留错误的 AAAA（否则部分玩家/浏览器会优先连失败）。

### 3.2 记录示例

| 主机记录 | 类型 | 值 | 备注 |
| --- | --- | --- | --- |
| `panel` | A | `203.0.113.10` | 正式 Web；如套 CDN，必须配置 real_ip，否则限流会误伤 |
| `panel` | AAAA | `2001:db8::10` | 有 IPv6 才加，并在防火墙放行 443 |
| `mc` | A | `203.0.113.10` | MC；Cloudflare 普通橙云不代理 TCP 25565，先设为 DNS Only |
| `_minecraft._tcp.mc` | SRV | `0 5 25565 mc.example.com.` | 玩家输入 `mc.example.com`；若端口就是 25565，SRV 可选，但建议保留 |
| `demo` | CNAME | `laozishinidie.github.io` | 可选；`demo` 指向 GitHub Pages，不是正式站 |
| `card` | A 或 CNAME | 只提供 `index.html` 的静态主机 | 可选，供名片免登录分享 |

SRV 的目标必须是主机名而不是裸 IP；目标主机自己的 A 记录必须存在。若使用非标准端口，把 SRV 的端口改成实际端口，并让 MC 客户端通过 SRV 解析；不要同时把端口写给玩家和 SRV，避免双重端口误解。

### 3.3 解析与连通性验证

```bash
# 本机先安装 dig（已安装可跳过）
sudo apt-get update && sudo apt-get install -y dnsutils

dig +short panel.example.com A
dig +short panel.example.com AAAA
dig +short mc.example.com A
dig +short _minecraft._tcp.mc.example.com SRV
# 期望看到：0 5 25565 mc.example.com.

# DNS 生效、端口放行后
curl -I http://panel.example.com
nc -vz 203.0.113.10 25565
nc -vz 203.0.113.10 25575
# 25565 应能连通（或按白名单策略暂时断开）；25575 必须超时/拒绝
```

若使用云厂商安全组，除了系统防火墙还要在控制台放行 22/80/443/25565，并拒绝 25575。`25575` 在任何情况下都不要加到公网放行规则里。

---

## 4. 主机准备与基线加固

以下以 Ubuntu 24.04 LTS、root + `sudo` 为例。若使用其他发行版，替换包管理器命令和路径。

### 4.1 基础包与时间

```bash
sudo timedatectl set-timezone Asia/Shanghai
sudo apt-get update
sudo apt-get -y upgrade
sudo apt-get install -y nginx certbot python3 python3-venv git ufw fail2ban \
  apache2-utils openssh-client dnsutils curl openssl unattended-upgrades
```

### 4.2 SSH 基线

在确认自己能免密登录后，再修改 `/etc/ssh/sshd_config.d/99-ysshb-hardening.conf`：

```conf
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
```

```bash
sudo sshd -t && sudo systemctl reload ssh
```

如果会把自己锁在外面，就先保留当前会话、另开窗口验证能登录再退出。

### 4.3 用户与目录

```bash
sudo useradd --system --create-home --home-dir /opt/ysshb --shell /usr/sbin/nologin ysshb

sudo git clone https://github.com/laozishinidie/yun-shang-sheng-si-bo.git /opt/ysshb/app
sudo chown -R root:root /opt/ysshb/app
sudo chmod -R go-w /opt/ysshb/app

sudo install -d -m 0750 -o ysshb -g ysshb /opt/ysshb/config /opt/ysshb/state /opt/ysshb/mc
sudo install -d -m 0750 -o ysshb -g www-data /var/www/ysshb
sudo usermod -aG www-data ysshb
```

> 应用目录归 root 只读，探针只写 `state/`、`.ssh/known_hosts` 和 `site-data.json` 的原子替换临时文件；这样即使探针被利用，也不能改代码。

### 4.4 防火墙（UFW）

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp        # 如管理 IP 固定，改成只允许该 IP
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 25565/tcp
sudo ufw deny 25575/tcp      # 明确拒绝 RCON
sudo ufw --force enable
sudo ufw status verbose
```

SSH 管理 IP 固定时，建议把 22 的规则替换为 `sudo ufw allow from <管理IP> to any port 22 proto tcp`。云厂商安全组也要做同样收口。

---

## 5. 正式 Web 站部署

### 5.1 Web 站只放两个文件

正式环境不直接让 Nginx 指向仓库根目录，也不运行 `python3 -m http.server` 对外。只安装 `index.html` 与 `data.json`：

```bash
sudo install -m 0644 -o root -g www-data /opt/ysshb/app/index.html /var/www/ysshb/index.html
```

`data.json` 会在探针首次运行后安装，见 5.3。这样 `config.yaml`、`probe.py`、`.git` 都不在 Web root 中。

仓库自带的 `docker compose` 适合本地/演示快速启动，正式面公网时不要原样使用：它的 `web` 服务默认把 `8080:8080` 绑到所有网卡，而且会托管整个 `/app`。若坚持容器化，至少把端口改成 `127.0.0.1:8080:8080`，前面仍用本文的 Nginx 与认证，并只挂载 `data.json`；探针的 SSH 私钥不要打进镜像。本方案采用宿主 `systemd timer + Nginx 静态 root`，攻击面更小、备份路径也更清晰。

### 5.2 一期配置与 SSH 密钥

```bash
sudo install -m 0640 -o root -g ysshb \
  /opt/ysshb/app/config.example.yaml /opt/ysshb/config/config.yaml
sudoedit /opt/ysshb/config/config.yaml
```

在 `config.yaml` 中至少改这些字段：

```yaml
garden:
  nickname: "我的小院"       # 不要用真实域名/IP
  telemetry: false           # 保持关闭
  demo_mode: false           # 正式站绝不开演示模式
servers:
  - name: "示例熊猫"
    ssh:
      host: "<被监控主机的真实地址>"
      port: 22
      user: "<监控账号>"
      key_path: "/opt/ysshb/.ssh/id_ysshb"
notifications:
  telegram:
    enabled: false           # 可选；开启前确认自己接受对应第三方消息通道
```

探针的 SSH 密钥对用专用账号生成，公钥只授权到被监控主机：

```bash
sudo -u ysshb mkdir -p /opt/ysshb/.ssh
sudo -u ysshb chmod 700 /opt/ysshb/.ssh
sudo -u ysshb ssh-keygen -t ed25519 -f /opt/ysshb/.ssh/id_ysshb -N "" -C "ysshb-probe"
sudo -u ysshb touch /opt/ysshb/.ssh/known_hosts
sudo chmod 600 /opt/ysshb/.ssh/known_hosts
sudo cat /opt/ysshb/.ssh/id_ysshb.pub
```

把公钥加入被监控主机的 `~/.ssh/authorized_keys`，建议在那边也限制该账号只能做探针需要的只读采集。至少先手动验证：

```bash
sudo -u ysshb ssh -i /opt/ysshb/.ssh/id_ysshb -o BatchMode=yes <监控账号>@<被监控主机> true
```

### 5.3 首次探针运行与 data.json

```bash
sudo -u ysshb /usr/bin/python3 /opt/ysshb/app/probe.py \
  /opt/ysshb/config/config.yaml /opt/ysshb/state/data.json \
  --state-file /opt/ysshb/state/reminder_state.json \
  --history-file /opt/ysshb/state/history.jsonl

sudo install -m 0640 -o ysshb -g www-data \
  /opt/ysshb/state/data.json /var/www/ysshb/data.json
sudo install -m 0644 -o root -g www-data \
  /opt/ysshb/app/index.html /var/www/ysshb/index.html

sudo -u ysshb /usr/bin/python3 -m json.tool /var/www/ysshb/data.json >/dev/null
```

如果 SSH 全部失败，`data.json` 仍会生成（宠物在页面上显示离线）；但正式验收要求至少有一台被监控主机成功采集。

### 5.4 探针 systemd 服务与定时器

`/etc/systemd/system/ysshb-probe.service`：

```ini
[Unit]
Description=Yun Shang Sheng Si Bo probe
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=ysshb
Group=ysshb
SupplementaryGroups=www-data
WorkingDirectory=/opt/ysshb/app
Environment=PYTHONUNBUFFERED=1
ExecStart=/bin/sh -c 'set -eu; out=/opt/ysshb/state/data.json.new; /usr/bin/python3 probe.py /opt/ysshb/config/config.yaml "$out" --state-file /opt/ysshb/state/reminder_state.json --history-file /opt/ysshb/state/history.jsonl; /usr/bin/install -m 0640 -g www-data "$out" /var/www/ysshb/data.json.new; /bin/mv -f /var/www/ysshb/data.json.new /var/www/ysshb/data.json; /bin/rm -f "$out"'
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/opt/ysshb/state /opt/ysshb/.ssh /var/www/ysshb
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
```

`/etc/systemd/system/ysshb-probe.timer`：

```ini
[Unit]
Description=Run Yun Shang Sheng Si Bo probe every 5 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ysshb-probe.timer
sudo systemctl start ysshb-probe.service
sudo systemctl status ysshb-probe.service --no-pager
sudo journalctl -u ysshb-probe.service -n 50 --no-pager
```

`data.json` 由临时文件 `mv` 原子替换，Nginx 不会读到写了一半的 JSON。

### 5.5 Nginx、TLS、登录保护与限流

#### 5.5.1 先拿证书

先写一个最小 HTTP 站点，只用于 ACME 与后续跳转：

```bash
sudo tee /etc/nginx/sites-available/ysshb >/dev/null <<'EOF'
server {
    listen 80;
    listen [::]:80;
    server_name panel.example.com;

    root /var/www/html;
    location ^~ /.well-known/acme-challenge/ {
        try_files $uri =404;
    }
    location / {
        return 404;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/ysshb /etc/nginx/sites-enabled/ysshb
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

确认 DNS 的 A/AAAA 已生效后签发证书：

```bash
sudo certbot certonly --webroot -w /var/www/html \
  -d panel.example.com \
  --agree-tos -m <ADMIN_EMAIL> --no-eff-email \
  --deploy-hook "systemctl reload nginx"
```

`<ADMIN_EMAIL>` 换成店主的证书通知邮箱。若输出证书路径为 `/etc/letsencrypt/live/panel.example.com/`，继续下一步；若没有该目录，先用 `sudo certbot certificates` 查看实际名称。

#### 5.5.2 完整站点配置

把 `/etc/nginx/sites-available/ysshb` 替换为：

```nginx
limit_req_zone $binary_remote_addr zone=ysshb_req:10m rate=2r/s;
limit_conn_zone $binary_remote_addr zone=ysshb_conn:10m;

server {
    listen 80;
    listen [::]:80;
    server_name panel.example.com;

    location ^~ /.well-known/acme-challenge/ {
        root /var/www/html;
    }
    location / {
        return 301 https://$host$request_uri;
    }
}

server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name panel.example.com;

    ssl_certificate     /etc/letsencrypt/live/panel.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/panel.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers off;
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:10m;
    ssl_session_tickets off;

    root /var/www/ysshb;
    index index.html;
    server_tokens off;

    access_log /var/log/nginx/ysshb.access.log;
    error_log  /var/log/nginx/ysshb.error.log;

    auth_basic "YunShangShengSiBo";
    auth_basic_user_file /etc/nginx/.htpasswd-ysshb;

    # 如只允许固定出口 IP，可开启下面两行；与 basic auth 同时生效。
    # allow <OWNER_IP>/32;
    # deny all;

    limit_req zone=ysshb_req burst=20 nodelay;
    limit_conn ysshb_conn 10;
    limit_req_status 429;
    limit_conn_status 429;

    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Referrer-Policy "no-referrer" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header Content-Security-Policy "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'; connect-src 'self'" always;

    location = / {
        try_files /index.html =404;
    }
    location = /index.html {
        try_files /index.html =404;
    }
    location = /data.json {
        try_files /data.json =404;
    }
    location / {
        return 404;
    }
}
```

创建登录用户（**密码只在终端输入，不写进仓库**）：

```bash
sudo htpasswd -c /etc/nginx/.htpasswd-ysshb <ADMIN_USER>
sudo chown root:www-data /etc/nginx/.htpasswd-ysshb
sudo chmod 0640 /etc/nginx/.htpasswd-ysshb
sudo nginx -t && sudo systemctl reload nginx
```

注意：

- 该站点只允许访问 `/`、`/index.html`、`/data.json`，仓库其他文件（包括 `config.yaml`、`probe.py`、`.git`）不会暴露；不要改成 `root /opt/ysshb/app`。
- 如果希望把「宠物名片」公开分享，**不要关闭 `data.json` 的认证**。推荐另起一个只放 `index.html` 的 `card.example.com`（或直接使用 GitHub Pages 演示站），名片参数只在 URL 与浏览器本地渲染，不需要 `data.json`；生成分享链接时用 `mc_bridge.py card <宠物名> --base-url https://card.example.com/`，避免把正式面板地址发进群里。
- 如果使用 CDN/反向代理，必须配置真实客户端 IP（例如 Cloudflare 的 `set_real_ip_from` + `real_ip_header CF-Connecting-IP`），否则 `limit_req` 和 fail2ban 会把所有人误判为同一个 IP；没把握时先直连本机。
- CSP 默认允许 Google Fonts，页面在 `index.html` 头部加载它；要彻底不请求第三方，把 `style-src`/`font-src` 中的 Google 域名删掉并自托管字体（页面会回退到系统字体，不会白屏）。
- `/etc/letsencrypt/renewal-hooks/deploy/` 下的 reload hook 已由 `--deploy-hook` 保存；至少跑一次 `sudo certbot renew --dry-run`。

### 5.6 公开站点、静态资产与日志

```bash
sudo curl -u <ADMIN_USER> -I https://panel.example.com/
sudo curl -I https://panel.example.com/
# 未认证应为 401；认证后应为 200
sudo curl -u <ADMIN_USER> https://panel.example.com/data.json | \
  sudo -u ysshb /usr/bin/python3 -m json.tool >/dev/null
```

访问日志会被 fail2ban 和备份引用，保留策略建议 14 天并压缩：

```bash
sudo tee /etc/logrotate.d/ysshb-nginx >/dev/null <<'EOF'
/var/log/nginx/ysshb.*.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    sharedscripts
    postrotate
        [ -f /run/nginx.pid ] && kill -USR1 $(cat /run/nginx.pid)
    endscript
}
EOF
```

---

## 6. MC 服务器部署

### 6.1 安装 Java、建 mc 用户与 Paper/Vanilla

```bash
sudo apt-get install -y openjdk-21-jre-headless
sudo useradd --system --create-home --home-dir /opt/mc --shell /usr/sbin/nologin mc
sudo install -d -m 0755 -o mc -g mc /opt/mc
```

从 PaperMC 官方或 Mojang 官方下载 1.21.4 服务端 jar，保存为 `/opt/mc/paper.jar`（【需店主本人操作】选择来源、版本、下载；不要从不明网盘拿服务端）。先人工启动一次，生成 `server.properties`、`world/`，接受 EULA：

```bash
sudo -u mc sh -c 'cd /opt/mc && echo "eula=true" > eula.txt && \
  /usr/bin/java -Xms1G -Xmx2G -jar paper.jar --nogui'
# 看到 Done 后 Ctrl+C 停掉；eula.txt 代表店主本人已阅读并同意 Mojang EULA
```

编辑 `/opt/mc/server.properties`（至少确认以下项）：

```properties
online-mode=true
white-list=true
enforce-whitelist=true
enable-query=false
enable-rcon=true
rcon.port=25575
rcon.password=<此处填强随机密码>
broadcast-rcon-to-ops=false
view-distance=6
simulation-distance=4
max-players=10
prevent-proxy-connections=true
```

生成一个强随机 RCON 密码，写进 `server.properties`（不要提交、不要发群）：

```bash
openssl rand -hex 24
```

> `online-mode=true` 是正版验证，不能为了省事改成 false。`prevent-proxy-connections=true` 适用于直连；如果店主确实使用 Velocity/Bungee 并采用官方 forwarding，再按代理文档调整，绝不在公网裸开一个 offline-mode 源站。

给 `server.properties` 收紧权限：

```bash
sudo chown mc:mc /opt/mc/server.properties
sudo chmod 0600 /opt/mc/server.properties
```

`/etc/systemd/system/ysshb-mc.service`：

```ini
[Unit]
Description=Yun Shang Sheng Si Bo Minecraft server
After=network-online.target
Wants=network-online.target

[Service]
User=mc
Group=mc
WorkingDirectory=/opt/mc
ExecStart=/usr/bin/java -Xms2G -Xmx4G -XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+AlwaysPreTouch -jar /opt/mc/paper.jar --nogui
Restart=on-failure
RestartSec=10
LimitNOFILE=65536
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ysshb-mc
sudo systemctl status ysshb-mc --no-pager
```

### 6.2 数据包、权限与同步路径

先等服务器生成 `world/`，再安装数据包：

```bash
sudo cp -a /opt/ysshb/app/mc/datapacks/yunshang_shengsibo \
  /opt/mc/world/datapacks/yunshang_shengsibo
sudo chown -R ysshb:mc /opt/mc/world/datapacks/yunshang_shengsibo
sudo chmod -R u+rwX,go+rX /opt/mc/world/datapacks/yunshang_shengsibo
```

`datapack_dir` 必须指向这个服务端真实数据包目录，否则 `generated/sync_bindings` 等生成文件写到了别处，服务器读不到。首次同步、或宠物/访客数量增减后，在服务器控制台执行：

```mcfunction
/reload
```

### 6.3 RCON 本机文件与 Bridge 配置

创建仅本机可读的 RCON 环境文件（与 `server.properties` 的 `rcon.password` 相同）：

```bash
sudo tee /opt/ysshb/config/rcon.env >/dev/null <<'EOF'
YSSB_RCON_PASSWORD=REPLACE_ME
EOF
sudo chown root:ysshb /opt/ysshb/config/rcon.env
sudo chmod 0640 /opt/ysshb/config/rcon.env
```

```bash
sudo install -m 0640 -o root -g ysshb \
  /opt/ysshb/app/mc/mc_config.example.yaml /opt/ysshb/config/mc_config.yaml
sudoedit /opt/ysshb/config/mc_config.yaml
```

关键字段改成绝对路径、RCON 只用本机、不要写入密码：

```yaml
paths:
  data_json: "/var/www/ysshb/data.json"
  phase1_config: "/opt/ysshb/config/config.yaml"
  visitors_json: "/opt/ysshb/mc/visitors.json"
  sync_state_json: "/opt/ysshb/mc/mc_sync_state.json"
  datapack_dir: "/opt/mc/world/datapacks/yunshang_shengsibo"

rcon:
  enabled: true
  host: "127.0.0.1"
  port: 25575
  password: ""
  allow_remote_rcon: false
  timeout: 5.0

garden_zone:
  spacing: 8                 # 宠物窝间距 8 格（定版口径）
  columns: 6                 # 每行槽位 6 个

graveyard_zone:
  spacing: 6                 # 墓碑间距 6 格（定版口径）
  columns: 6                 # 每行槽位 6 个

visitor_zone:
  max_visitors: 18            # 访客槽位 18 个（定版口径）
  ttl_hours: 24

privacy:
  telemetry: false
```

首次同步前先离线预览，再执行一次强制同步：

```bash
sudo -u ysshb sh -c '
  set -eu
  . /opt/ysshb/config/rcon.env
  export YSSB_RCON_PASSWORD
  cd /opt/ysshb/app/mc
  /usr/bin/python3 mc_bridge.py --mc-config /opt/ysshb/config/mc_config.yaml status
  /usr/bin/python3 mc_bridge.py --mc-config /opt/ysshb/config/mc_config.yaml sync --force --build-decor
'
```

到服务器控制台执行 `/reload`，然后看日志确认：

```bash
sudo journalctl -u ysshb-mc -n 80 --no-pager | grep -E "云上生死簿|Reloading|Done|error|Error"
```

持续同步用 systemd timer（每 10 分钟跑一次；data.json 变化存在 `generated_at`，探针每次更新都会触发一次同步，可按需调大间隔）：

`/etc/systemd/system/ysshb-mc-sync.service`：

```ini
[Unit]
Description=Sync Yun Shang data into Minecraft
After=network-online.target ysshb-mc.service
Wants=network-online.target

[Service]
Type=oneshot
User=ysshb
Group=ysshb
WorkingDirectory=/opt/ysshb/app/mc
EnvironmentFile=/opt/ysshb/config/rcon.env
ExecStart=/usr/bin/python3 /opt/ysshb/app/mc/mc_bridge.py --mc-config /opt/ysshb/config/mc_config.yaml sync
NoNewPrivileges=yes
PrivateTmp=yes
```

`/etc/systemd/system/ysshb-mc-sync.timer`：

```ini
[Unit]
Description=Run Minecraft bridge sync every 10 minutes

[Timer]
OnBootSec=3min
OnUnitActiveSec=10min

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ysshb-mc-sync.timer
sudo systemctl list-timers --all | grep ysshb
```

> 定时同步只负责发 RCON 命令；宠物/访客增减会改写 `generated/` 函数。看到宠物数量或访客数量变化后，记得在控制台 `/reload` 一次。只刷新现有宠物属性（在线/负载/到期日）不需要 reload。

### 6.4 MC 白名单与正版验证

`server.properties` 必须是：

```properties
online-mode=true
white-list=true
enforce-whitelist=true
```

在游戏内以 OP 身份、或通过控制台/RCON 执行：

```mcfunction
/whitelist on
/whitelist add <玩家名>
/whitelist list
```

最佳顺序：**先白名单、后开服**。首次开服前把 `white-list=true` 写入配置，或启动后立即在控制台 `whitelist on` 并加人，再对外开放端口。把 OP 名单单独维护，`ops.json` 只留必要管理员；不要让普通玩家拿到 OP 权限。

初始管理员如需 OP，可在服务器控制台/RCON 执行 `op <玩家名>` 后在游戏内继续管理；OP 越多攻击面越大，只给必要管理员，且管理员账号同样要开正版验证。

验收正版验证与白名单，至少做两次登录测试：

```text
1. 非白名单的正版账号加入 → 被拒绝（You are not white-listed...）。
2. 白名单内的正版账号加入 → 成功；日志能看到该玩家的 UUID。
3. 离线客户端（或伪造用户名）加入 → online-mode 校验失败，不得进入。
```

如果使用 TCP 代理或转发，收口方式应为：源站只接受代理 IP，代理做完正版/白名单校验；不要让公网直接连后端的 offline-mode 端口。具体转发参数按代理软件官方文档。

---

## 7. 防攻击：限流、封禁、白名单

### 7.1 Web：限流

完整 Nginx 配置已在 5.5 中给出：

- `limit_req_zone ... rate=2r/s` + `burst=20 nodelay`：单 IP 突发 20 次后按 2 次/秒放行；超限返回 `429`；
- `limit_conn_zone ...` + `limit_conn ysshb_conn 10`：单 IP 并发连接上限 10；
- 静态站只有三处 location，其他路径全部 `404`，减少扫描面；
- 访问日志通过 fail2ban 对 401/429 自动封禁。

CDN/反代场景必须配置真实 IP，否则上面两条会把所有访客当作同一个 IP；没有配置 real_ip 前，建议 `panel` 保持 DNS Only 直连。

### 7.2 Web：封禁

安装 fail2ban（已在第 4 步安装），加一个站点级 filter：

```bash
sudo tee /etc/fail2ban/filter.d/ysshb-auth.conf >/dev/null <<'EOF'
[Definition]
failregex = ^<HOST> .* "(GET|HEAD) /[^"]* HTTP/[0-9.]+" (401|429)
ignoreregex =
EOF

sudo tee /etc/fail2ban/jail.d/ysshb-auth.local >/dev/null <<'EOF'
[ysshb-auth]
enabled = true
filter = ysshb-auth
logpath = /var/log/nginx/ysshb.access.log
maxretry = 5
findtime = 10m
bantime = 1h
EOF

sudo fail2ban-client reload
sudo fail2ban-client status ysshb-auth
```

查看/解封：

```bash
sudo fail2ban-client status ysshb-auth
sudo fail2ban-client set ysshb-auth unbanip 203.0.113.77
```

SSH 的默认 jail 也保持启用；确认 `sudo fail2ban-client status sshd` 有输出。

### 7.3 Web：白名单

两种白名单方式二选一或叠加：

1. **Basic Auth**（5.5 已配置）：未登录无法取 `index.html`/`data.json`。适合管理成员固定、可发凭据给团队的情况。
2. **IP 白名单**：在 Nginx 的 443 server 内取消 `allow <OWNER_IP>/32; deny all;` 注释。适合固定办公室/家庭出口 IP。

动态 IP 的店主不要为了开白名单把 `deny all` 当成唯一手段：可以只保留 Basic Auth，或使用 WireGuard/Tailscale 等私有网络访问管理端。不要把 `data.json` 设成无认证公开。

### 7.4 MC：限流与连接保护

白名单是第一道门，限流是第二道门。个人/亲友服做到“正版 + 白名单”即可；对公众开放时再考虑专业 TCP 高防节点。

在 iptables 层做每 IP 新建连接限速（只做示例，先确认本机现有规则）：

```bash
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y iptables-persistent
sudo iptables -I INPUT -p tcp --dport 25565 \
  -m conntrack --ctstate NEW \
  -m hashlimit --hashlimit-above 20/sec --hashlimit-burst 40 \
  --hashlimit-mode srcip --hashlimit-name yssb_mc -j DROP
sudo netfilter-persistent save
```

如果云厂商已有安全组或 DDoS 清洗，优先在云边缘做；本机 hashlimit 只缓解连接洪泛，不能替代高防。**不要把 25575（RCON）做成 `-A INPUT -p tcp --dport 25575 -j ACCEPT`**。

可选：`max-players` 限制人数；`enable-status=false` 可隐藏服务器列表信息，但也会影响某些监控面板，按需使用。

### 7.5 MC：封禁

在游戏内 OP 或控制台/RCON 执行：

```mcfunction
/ban <玩家名>
/ban-ip <IP>
/pardon <玩家名>
/pardon-ip <IP>
```

封禁记录在 `world/../banned-players.json` 与 `banned-ips.json`（实际路径为服务器工作目录下，以 Paper/原版为准），应纳入备份和审计。不要把封禁当唯一防护：白名单 + 正版验证才是主防线。

### 7.6 服务器自身

- SSH 只开公钥、禁 root、禁密码（4.2）；如管理 IP 固定，用 UFW 只放行该 IP。
- RCON 只监听/只允许本机；`rcon.password` 用 `openssl rand -hex 24` 生成，文件权限 0640/0600；
- `enable-query=false`；
- 不在 README、截图、游戏昵称、MOTD、名片中放真实 IP、域名、商家名、SSH 入口；
- 定期更新系统、Paper、Java 与仓库版本，但**每次只推一次、先备份、先跑验证**（第 9、13 节）。

---

## 8. 收集口径与可选遥测（默认关）

当前代码的收集口径（明示）：

| 组件 | 收集什么 | 存在哪里 | 是否外发 |
| --- | --- | --- | --- |
| `probe.py` | 配置里的服务器/账号展示字段、SSH 采集到的负载/内存/磁盘/开机时间、到期日、可选 Telegram 提醒 | 本机 `data.json`、`history.jsonl`、`reminder_state.json` | 默认不外发；只有显式配置 Telegram 才向 Telegram 发提醒，属于店主主动选择 |
| `index.html` | 无遥测代码；只读取同源 `data.json` | 浏览器 | 不发业务上报；默认从 Google Fonts 加载字体，可用 CSP/自托管去除 |
| `mc_bridge.py` | 只读 `data.json`/`config.yaml`；访客白名单 5 字段；同步哈希 | 本机 `visitors.json`、`mc_sync_state.json`、数据包 `generated/` | 无 HTTP 上报；只通过本机 RCON 或导出文件 |
| MC 数据包 | 原版玩家存档、记分板（摸宠/喂食/献花/鸡蛋）与实体；全部在存档 | 服务端 `world/` | 不联网 |

开关与默认值：

```yaml
# 一期 config.yaml
garden:
  telemetry: false       # 默认关

# 二期 mc_config.yaml
privacy:
  telemetry: false       # 默认关
```

**当前仓库没有实现任何遥测上报端点**。把开关写成 `true` 也不会向外发送数据；以后若接排行榜，必须先更新 README/部署文档并保持显式 opt-in。`grep` 快速自查：

```bash
grep -RIn "telemetry" /opt/ysshb/app/config.example.yaml /opt/ysshb/app/mc/mc_config.example.yaml
grep -RInE "urllib\.request|http\.client|requests" /opt/ysshb/app/mc/mc_bridge /opt/ysshb/app/mc/mc_bridge.py || true
```

如果开启了 Telegram 到期提醒，消息内容会包含服务器/账号名字、剩余天数和日期，并经由 Telegram 发送给店主配置的 Chat；这是显式选择，不是隐藏遥测。不想用时保持 `notifications.telegram.enabled: false`。

---

## 9. 数据备份与回滚

### 9.1 备份清单

| 路径 | 内容 | 重要性 |
| --- | --- | --- |
| `/opt/ysshb/config/config.yaml` | 一期配置（含 SSH 主机和可选通知凭据） | 必须 + 加密 |
| `/opt/ysshb/config/mc_config.yaml` | MC 桥接配置（不含密码；密码在 `rcon.env`） | 必须 |
| `/opt/ysshb/config/rcon.env`、`/opt/ysshb/.ssh/` | RCON 密码、探针私钥 | 必须 + 严格加密 |
| `/opt/ysshb/state/` | `history.jsonl`、`reminder_state.json` | 必须（否则晨报/去重基线丢失） |
| `/var/www/ysshb/` | `index.html`、`data.json` | 必须 |
| `/opt/ysshb/mc/` | `visitors.json`、`mc_sync_state.json` | 必须 |
| `/opt/mc/server.properties`、`/opt/mc/world/` | MC 配置、玩家、宠物、墓园、数据包与生成函数 | 必须 |
| `/etc/nginx/sites-available/ysshb`、`.htpasswd-ysshb`、`/etc/letsencrypt/` | Web 配置、登录口令哈希、TLS 证书 | 必须 |
| `/etc/systemd/system/ysshb-*.service`、`*.timer` | 服务定义 | 建议 |

### 9.2 定时备份（本机 + 异地方案）

先做一次 MC 一致性停写再备份：

```text
在服务器控制台/RCON 依次执行：
/save-off
/save-all flush
（等日志出现 Saved the game）
```

然后（示例，`/var/backups/ysshb` 只给 root）：

```bash
sudo install -d -m 0700 /var/backups/ysshb
TS="$(date +%F-%H%M)"
sudo tar --ignore-failed-read -C / -czf "/var/backups/ysshb/ysshb-${TS}.tar.gz" \
  opt/ysshb/app opt/ysshb/config opt/ysshb/state opt/ysshb/mc opt/ysshb/.ssh \
  var/www/ysshb \
  opt/mc/server.properties opt/mc/world opt/mc/ops.json opt/mc/whitelist.json \
  opt/mc/banned-players.json opt/mc/banned-ips.json \
  etc/nginx/sites-available/ysshb etc/nginx/.htpasswd-ysshb etc/letsencrypt \
  etc/systemd/system/ysshb-mc.service \
  etc/systemd/system/ysshb-probe.service \
  etc/systemd/system/ysshb-probe.timer \
  etc/systemd/system/ysshb-mc.service \
  etc/systemd/system/ysshb-mc-sync.service \
  etc/systemd/system/ysshb-mc-sync.timer
sudo tar -tzf "/var/backups/ysshb/ysshb-${TS}.tar.gz" | \
  grep -E 'opt/mc/world/level.dat|opt/ysshb/config/config.yaml|var/www/ysshb/data.json'
```

完成后在服务器控制台执行：

```mcfunction
/save-on
```

> 直接 tar 运行中的 world 只能保证“按 save-off 后的文件快照”尽量一致；对存档一致性要求高时改为 `systemctl stop ysshb-mc`，备份后再启动（会短暂停服）。不要把未加密的备份上传到网盘或公共对象存储；`config.yaml` 和私钥在其中。

保留策略示例（本机 14 天，周备份单独留 4 份）：由店主按磁盘容量调整：

```bash
sudo find /var/backups/ysshb -maxdepth 1 -name 'ysshb-*.tar.gz' -mtime +14 -delete
```

异地备份用店主自己的加密存储（restic/Borg/带服务端加密的对象存储）。示例（价格、桶、密钥均需【需店主本人操作】）：

```bash
# 先由店主创建仓库、开通账号、保存密码/密钥；下面命令只示意
sudo apt-get install -y restic
sudo restic -r <加密仓库地址> backup /var/backups/ysshb
sudo restic -r <加密仓库地址> snapshots
sudo restic -r <加密仓库地址> check
```

每季度至少做一次“从异地快照恢复到临时目录”的演练：

```bash
sudo restic -r <加密仓库地址> restore latest --target /var/restore-test
sudo tar -tzf /var/backups/ysshb/ysshb-YYYY-MM-DD-HHMM.tar.gz >/dev/null
```

### 9.3 回滚步骤

#### 9.3.1 Web 数据 / 探针状态回滚

```bash
sudo systemctl stop ysshb-probe.timer
sudo tar -C / -xzf /var/backups/ysshb/ysshb-YYYY-MM-DD-HHMM.tar.gz \
  opt/ysshb/state var/www/ysshb
sudo -u ysshb /usr/bin/python3 -m json.tool /var/www/ysshb/data.json >/dev/null
sudo systemctl start ysshb-probe.timer
sudo systemctl start ysshb-probe.service
```

页面若拉取失败会自动回落到演示数据——**这是降级保护，不代表回滚成功**。验收必须确认顶部没有「演示数据」，并且 `/data.json` 为真实数据（先用 Basic Auth 认证）：

```bash
sudo curl -u <ADMIN_USER> https://panel.example.com/data.json | \
  sudo -u ysshb /usr/bin/python3 -m json.tool >/dev/null && echo real-data-ok
```

#### 9.3.2 MC 存档 / 数据包回滚

```bash
sudo systemctl stop ysshb-mc
sudo tar -C / -xzf /var/backups/ysshb/ysshb-YYYY-MM-DD-HHMM.tar.gz \
  opt/mc/world opt/mc/server.properties
sudo chown -R mc:mc /opt/mc/world /opt/mc/server.properties
sudo systemctl start ysshb-mc
```

如果回滚只涉及生成的绑定函数，不涉及存档：在控制台执行 `/reload`，或重新 `mc_bridge.py sync --force --build-decor` 后再 `/reload`。保留 `generated/` 的旧版本需要从备份恢复，之后再按当前 `data.json` 重新生成。

#### 9.3.3 代码 / Nginx 回滚

```bash
# 代码只回退到上一个已验证 tag/commit（不覆盖本地未提交改动前先备份）
sudo git -C /opt/ysshb/app fetch --tags
sudo git -C /opt/ysshb/app switch --detach <上一个已验证的 tag 或 commit>
sudo install -m 0644 -o root -g www-data \
  /opt/ysshb/app/index.html /var/www/ysshb/index.html

# Nginx 配置回滚
sudo cp /etc/nginx/sites-available/ysshb /etc/nginx/sites-available/ysshb.bad
sudo tar -C / -xzf /var/backups/ysshb/ysshb-YYYY-MM-DD-HHMM.tar.gz etc/nginx/sites-available/ysshb
sudo nginx -t && sudo systemctl reload nginx
```

回滚后立刻重跑：

```bash
sudo -u ysshb sh -c 'cd /opt/ysshb/app/mc && /usr/bin/python3 tests/verify_mc_phase2.py'
sudo certbot renew --dry-run
```

（测试依赖 Python，本机是 Ubuntu 的 `/usr/bin/python3`；`verify_mc_phase2.py` 里含一期 SHA 回归，必须在仓库自身目录运行。）

---

## 10. 演示站与正式站的区别

| 维度 | 演示站 | 正式站 |
| --- | --- | --- |
| 地址示例 | `https://laozishinidie.github.io/yun-shang-sheng-si-bo/?demo=1` | `https://panel.example.com/` |
| 数据来源 | 页面内置虚构数据；`?demo=1` 不请求 `data.json` | `probe.py` 生成的真实 `data.json` |
| 是否放真实配置 | 否 | 是，但只在 `/opt/ysshb/config/`，不挂在 Web root |
| 访问控制 | 公开（GitHub Pages 自带 HTTPS） | HTTPS + Basic Auth；可选 IP 白名单/私有网络 |
| Telegram 提醒 | 不涉及 | 可选，显式配置后才启用 |
| MC 服务器 | 不要求 | 独立 MC 白名单 + 正版验证；RCON 仅本机 |
| 备份 | 无需备份真实数据 | Web/探针/MC 世界/证书/配置全部纳入备份与回滚 |
| 风险 | 只有演示数据，适合公开传播 | 含机器/账号隐私，绝不可无认证公开暴露 |

**不要把正式 `config.yaml`/`data.json` 推到 GitHub Pages**。GitHub Pages 直接读取仓库默认分支根目录；即使 `.gitignore` 挡住了 `config.yaml`，也要在每次提交前检查：

```bash
git status --short
git check-ignore -v config.yaml data.json history.jsonl reminder_state.json mc/mc_config.yaml mc/visitors.json
```

上方 `git check-ignore` 应给出匹配规则；如果某个文件没有被忽略，先停手修 `.gitignore`，不要提交。

公开宠物名片推荐：

- 名片页只依赖 `index.html` 的客户端逻辑，不请求 `data.json`；把 `index.html` 放到 `card.example.com` 或 GitHub Pages 即可公开传播；
- 用 CLI 生成公开链接，避免把正式面板域放进 URL：

```bash
cd /opt/ysshb/app/mc
python3 mc_bridge.py --mc-config /opt/ysshb/config/mc_config.yaml \
  card 示例熊猫 --base-url https://card.example.com/
```

名片参数只含名字、品种、状态、园子昵称、体力；不要手工加 IP/域名/配置。正式面板域名仍需收口。

---

## 11. 一页式部署步骤

按顺序执行即可；标【店主】的步骤不可跳过代做/代付：

1. **【店主】** 购买域名、实名、在注册商完成验证；【店主】购买 VPS；若境内主机，【店主】完成 ICP/公安备案。
2. **【店主】** 在 DNS 控制台添加 3.2 的 A/SRV/CNAME 记录；等 `dig` 验证通过。
3. 按第 4 节建用户、装备份、装 Nginx/Certbot/失败封禁、设 UFW。
4. 按 5.1–5.4 部署 `/opt/ysshb/app`、`config.yaml`、探针 timer，生成真实 `data.json` 到 `/var/www/ysshb`。
5. 按 5.5 配 Nginx + Basic Auth + TLS + 限流 + CSP，执行 `nginx -t`。
6. 按 7.2 配 fail2ban，检查 401/429 封禁。
7. 按 6.1 装 Java/Paper、写 `server.properties`、设 systemd、开白名单与正版验证。
8. 按 6.2–6.3 装数据包、设置数据包目录权限、配置 RCON、首次 `sync --force --build-decor`，控制台 `/reload`。
9. 按 6.4 加白名单玩家，分别用白名单/非白名单/离线客户端验证。
10. 按第 8 节确认 `telemetry: false`，排除敏感信息，确认演示站不放真实数据。
11. 按 9.2 做一次本地备份 + 异地加密备份，并按 9.3 做一次恢复到临时目录。
12. 按第 12 节逐项验收；全部通过再对外公布域名。

---

## 12. 验收清单

### 12.1 Web / 域名 / 证书

- [ ] `dig +short panel.example.com A` 返回正确 IP；AAAA 要么正确要么不存在。
- [ ] `curl -I http://panel.example.com` 跳转到 HTTPS 或返回预期。
- [ ] `curl -I https://panel.example.com/` 未认证返回 `401` 和 `WWW-Authenticate`。
- [ ] `curl -u <ADMIN_USER> -I https://panel.example.com/` 返回 `200`，页面顶部没有「演示数据」。
- [ ] `sudo certbot renew --dry-run` 成功；Let's Encrypt 自动续期 timer 在运行。
- [ ] `sudo nginx -t` 通过，`/var/log/nginx/ysshb.error.log` 没有持续错误。
- [ ] 连续快速请求 `data.json`（或错误密码）超过阈值后返回 `429`/被 fail2ban 暂封；解封命令可用。
- [ ] `/var/www/ysshb/` 下只有允许的静态文件；`/config.yaml`、`/config.example.yaml`、`/probe.py` 返回 `404`。
- [ ] 页面通过认证后加载真实 `data.json`；`data.json` 内没有 `ssh`/`notifications`/`bot_token`/`chat_id` 字段。

### 12.2 探针 / 备份

- [ ] `systemctl status ysshb-probe.timer` 为 active；`journalctl` 最近一轮无异常。
- [ ] `sudo -u ysshb /usr/bin/python3 -m json.tool /var/www/ysshb/data.json >/dev/null` 通过。
- [ ] 至少一台被监控主机成功返回真实负载/内存/磁盘，而不是全部 `online:false`。
- [ ] 至少连续跑两天探针，`history.jsonl` 有 ≥2 天快照，晨报有可比对基线。
- [ ] `/var/backups/ysshb/` 有当日加密/受限备份；异地仓库有新快照；`restic check` 或 `tar -tzf` 通过。
- [ ] 已在临时目录恢复过一次，`config.yaml`、`data.json`、`history.jsonl`、MC `world/` 都在且可读。

### 12.3 MC / 白名单 / 正版验证

- [ ] `server.properties` 中 `online-mode=true`、`white-list=true`、`enforce-whitelist=true`、`enable-query=false`。
- [ ] 从外部 `nc -vz <IP> 25575` 失败；`ss -lntup | grep 25575` 只允许本机访问/防火墙拒绝。
- [ ] 非白名单正版账号登录被拒绝；白名单正版账号登录成功；离线/伪造客户端登录失败。
- [ ] `whitelist list` 只包含预期玩家；`ops.json` 只保留必要管理员。
- [ ] `/forceload query` 能看到地图线要求的核心园区区块；`/reload` 日志显示数据包正常加载。
- [ ] 按地图线提供的传送点检查七区地图与地形；夜间全园最低方块光照度达到定版 10 级（以真服实测记录为准）。
- [ ] 宠物溜达/回窝、昼夜变化、出生立碑与访客迎宾按地图线合入版本的口径验收。
- [ ] 宠物/墓碑/访客右键交互命中正常；墓碑告示牌文字正确、涂蜡。
- [ ] 出生点安全：新玩家落到入口安全点（默认 `-70 64 0`），`spawnRadius 0`；全区可走通，前后左右上下（飞行/旁观）移动正常，近距离右键交互不卡；入口「回入口台」或 `/trigger yssb_escape set 1` 兜底回入口。
- [ ] 中英双语：入口「语言台」或 `/trigger yssb_lang_cmd set 1` 切换中/英文；切换后全部可见提示（绑定/寻宠/名片/晨报/寻宝/宠物/访客/墓碑/仪式等）按玩家语言显示，切换记忆到该玩家分数（`yssb_lang`），两种语言各截同界面图。
- [ ] 昼夜背景音乐：白天/夜里自动切换不同唱片，入口「音乐台」或 `/trigger yssb_music_cmd set 1` 可静音/恢复；仅用原版唱片/环境音。
- [ ] 萤火虫夜里肉眼可见（湿地/花海/林间四片发光粒子群，`force` 保证客户端低粒子档也显示），白天不出现。
- [ ] 动物按品种各异：外观（毛色/变体按品种:名字散列）、叫声（原生 ambient/pat/eat）、动作（飞行/跳/摇摆三档）；靠近才叫、频率克制；摸头/喂食有开心反馈。
- [ ] 执行 `/save-all flush` 后备份 world，连续两次备份之间可正常恢复。

### 12.4 隐私 / 演示站

- [ ] `garden.telemetry: false`、`privacy.telemetry: false`；代码中无隐藏外联端点。
- [ ] `config.yaml`、`data.json`、`history.jsonl`、`mc_config.yaml`、`visitors.json`、私钥、Token 均未进 Git。
- [ ] 演示站访问不请求真实 `data.json`，页面显示「演示数据」；公开名片站点没有真实 `data.json`。
- [ ] README / 截图 / 名片中没有真实 IP、域名、设备名、商家名（需要展示时已打码）。
- [ ] 如使用 Google Fonts，已在隐私说明里披露；若要求零第三方请求，CSP 已移除 Google 域名并改用本地字体。

---

## 13. 日常运维与升级

### 13.1 日常检查

```bash
systemctl status ysshb-probe.timer ysshb-probe.service --no-pager
systemctl status ysshb-mc --no-pager
systemctl status ysshb-mc-sync.timer --no-pager
sudo ufw status verbose
sudo journalctl -u ysshb-probe.service --since "1 hour ago" --no-pager
sudo journalctl -u ysshb-mc --since "1 hour ago" --no-pager | tail -80
```

建议监控：

- 面板 HTTPS 200/401 状态与证书到期；
- `data.json` 最近更新时间（`generated_at`）是否停滞；
- MC 25565 端口、磁盘空间、`world/` 备份是否成功；
- `history.jsonl` 增长与保留 90 天逻辑；
- RCON 只本机、`server.properties` 权限没被改回宽松。

### 13.2 升级流程（不直接推 GitHub）

1. 在本地/审核环境收齐改动，跑 `python3 mc/tests/verify_mc_phase2.py` 与一期 `verify_probe.py`；
2. 店主复核 diff 后**一次性**推仓（本仓库约定不发起多次提交、不代推）；
3. 生产机备份后拉取新版本：`git -C /opt/ysshb/app fetch --tags`，切到已验收 tag；
4. 更新 `/var/www/ysshb/index.html`（`data.json` 与 `config.yaml` 不动）；
5. 需要时重新 `sync --force --build-decor` 并 `/reload`；用第 12 节重跑验收；
6. 失败时按 9.3 回滚，不要用“继续改到好”代替回滚。

### 13.3 密码与密钥轮换

- RCON 密码：改 `server.properties`、重启 MC，同时更新 `/opt/ysshb/config/rcon.env`；下一次定时触发会自动读取新环境文件，可 `systemctl start ysshb-mc-sync.service` 立即验证；
- 探针 SSH 密钥：重新生成、替换被监控机 `authorized_keys`，更新 `config.yaml` 的 `key_path`；
- Basic Auth：`htpasswd` 更新后 `nginx -s reload`；离职/换人立即改；
- Telegram Bot Token：在 BotFather 侧撤销再配置新 token，不写入仓库。

---

## 14. 常见故障

| 现象 | 排查顺序 |
| --- | --- |
| 页面显示「演示数据」而不是真实数据 | 先确认 URL 没有 `?demo=1`；再看 `data.json` 是否 200、是否登录、JSON 是否有效；查探针日志 |
| `curl` 返回 401 | 正常未认证；用 `-u` 或浏览器登录。若连已登录也 401，查 `.htpasswd` 权限和用户名 |
| 429 频繁出现 | 被限流；确认自己的 IP、是否套 CDN 但没有配置 real_ip、是否多标签页/自动刷新循环 |
| fail2ban 封了自己 | `sudo fail2ban-client status ysshb-auth` 找到 IP，`sudo fail2ban-client set ysshb-auth unbanip <IP>` |
| MC 连不上 | DNS/SRV 解析 → 25565 防火墙 → 服务状态 → 白名单/正版报错；先看 `journalctl -u ysshb-mc` |
| 所有玩家被踢/无法进入 | 检查 `online-mode` 是否被误改、白名单是否被清空、系统时间是否正确 |
| 宠物/访客头顶牌不跟随 | 确认 `mc_config.yaml` 的 `datapack_dir` 指向服务端真实数据包；执行 `/reload` |
| 宠物夜里不回窝 | 先确认服内时间与地图线合入版本的回窝规则；确认数据包已按地图线说明 `/reload`，再按地图线的验收步骤排查 |
| 夜里某段路黑 | 用 `/tp` 到该处 F3 看方块光；对照定版口径“全园最低 10 级”和地图线提供的照度实测记录排查 |
| 同步报“RCON 密码不正确” | 核对 `server.properties` 与 `rcon.env`；确认服务已重启；不要在日志里打印密码 |
| 同步报“无法连接” | 确认 RCON 只监听本机、25575 没被防火墙拦本机、`mc_config.yaml` 没有写错端口 |
| 备份回滚后页面仍空白 | 检查 `data.json` 的 owner/group 为 `ysshb:www-data`、权限 0640；确认恢复的是 `/var/www/ysshb/data.json` 而不是只有 state |
| 证书续期失败 | `certbot renew --dry-run` 看挑战路径；确认 80 端口的 ACME location 没被删除、DNS 没变、Nginx 能读 `/var/www/html` |

---

### 附：本文档与仓库其他说明的关系

- 二期 MC 安装/内存/三笔账：[`../mc/DEPLOYMENT.md`](../mc/DEPLOYMENT.md)
- 二期逐项验证记录：[`../mc/VERIFICATION.md`](../mc/VERIFICATION.md)
- 多区域园区说明、定版参数与示意图：[`../README.md`](../README.md)
- 配置模板：[`../config.example.yaml`](../config.example.yaml)、[`../mc/mc_config.example.yaml`](../mc/mc_config.example.yaml)
