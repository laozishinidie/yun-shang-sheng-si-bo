"""纯 Python 标准库 Valve Source RCON 客户端（兼容 Vanilla / Paper / Purpur / Fabric 1.21+）。"""
from __future__ import annotations

import ipaddress
import socket
import struct
from typing import List, Tuple


SERVERDATA_AUTH = 3
SERVERDATA_AUTH_RESPONSE = 2
SERVERDATA_EXECCOMMAND = 2
SERVERDATA_RESPONSE_VALUE = 0


class RconError(RuntimeError):
    """RCON 连接、认证或命令执行错误（绝不包含明文密码）。"""


def is_loopback_host(host: str) -> bool:
    h = (host or "").strip().lower()
    if h in ("localhost", "127.0.0.1", "::1"):
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def encode_packet(request_id: int, packet_type: int, payload: str) -> bytes:
    body = struct.pack("<ii", request_id, packet_type) + payload.encode("utf-8") + b"\x00\x00"
    return struct.pack("<i", len(body)) + body


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise RconError("RCON 连接被远端关闭")
        buf.extend(chunk)
    return bytes(buf)


def decode_packet_from_socket(sock: socket.socket) -> Tuple[int, int, str]:
    raw_len = _recv_exact(sock, 4)
    (length,) = struct.unpack("<i", raw_len)
    if length < 10 or length > 1024 * 1024:
        raise RconError(f"RCON 返回非法帧长度：{length}")
    body = _recv_exact(sock, length)
    req_id, pkt_type = struct.unpack("<ii", body[:8])
    payload = body[8:-2].decode("utf-8", errors="replace")
    return req_id, pkt_type, payload


class RconClient:
    """轻量标准库 RCON 客户端，默认仅允许连接本机 loopback 地址以防凭据外泄。"""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 25575,
        password: str = "",
        timeout: float = 5.0,
        allow_remote: bool = False,
    ) -> None:
        if not allow_remote and not is_loopback_host(host):
            raise RconError(
                f"安全拦截：RCON 地址 {host!r} 非本机地址！如确需远程连接，请先使用加密隧道或显式配置 allow_remote_rcon: true。"
            )
        if not password:
            raise RconError("RCON 密码为空：请设置环境变量 YSSB_RCON_PASSWORD 或在 mc_config.yaml 中配置 rcon.password。")
        self.host = host
        self.port = int(port)
        self._password = password
        self.timeout = float(timeout)
        self._sock: socket.socket | None = None
        self._req_id = 100

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def connect(self) -> None:
        self.close()
        sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        sock.settimeout(self.timeout)
        self._sock = sock

        auth_id = self._next_id()
        sock.sendall(encode_packet(auth_id, SERVERDATA_AUTH, self._password))

        # Minecraft RCON 认证响应：部分服务端先回一个空 RESPONSE_VALUE 再回 AUTH_RESPONSE
        authed = False
        for _ in range(3):
            rid, ptype, _ = decode_packet_from_socket(sock)
            if rid == -1:
                self.close()
                raise RconError("RCON 认证失败：密码不正确（请核对 server.properties 中的 rcon.password）")
            if ptype == SERVERDATA_AUTH_RESPONSE and rid == auth_id:
                authed = True
                break
        if not authed:
            self.close()
            raise RconError("RCON 认证超时或响应异常")

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def __enter__(self) -> "RconClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def command(self, cmd: str) -> str:
        if self._sock is None:
            raise RconError("RCON 尚未连接")
        req_id = self._next_id()
        self._sock.sendall(encode_packet(req_id, SERVERDATA_EXECCOMMAND, cmd))
        rid, ptype, payload = decode_packet_from_socket(self._sock)
        if rid != req_id:
            raise RconError(f"RCON 响应序号不匹配（期望 {req_id}，实际 {rid}，类型 {ptype}）")
        return payload

    def command_batch(self, commands: List[str]) -> List[Tuple[str, str]]:
        results: List[Tuple[str, str]] = []
        for cmd in commands:
            resp = self.command(cmd)
            results.append((cmd, resp))
        return results
