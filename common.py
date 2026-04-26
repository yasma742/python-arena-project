"""
common.py — shared JSON socket helpers for Pink Python Arena
"""
import json
import socket


def send_json(conn: socket.socket, data: dict) -> None:
    """Send a JSON-encoded message with a 4-byte length prefix."""
    payload = json.dumps(data).encode("utf-8")
    length  = len(payload).to_bytes(4, "big")
    conn.sendall(length + payload)


def recv_json(conn: socket.socket) -> dict:
    """Receive a length-prefixed JSON message."""
    raw_len = _recv_exactly(conn, 4)
    length  = int.from_bytes(raw_len, "big")
    payload = _recv_exactly(conn, length)
    return json.loads(payload.decode("utf-8"))


def _recv_exactly(conn: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("Socket closed")
        buf += chunk
    return buf
