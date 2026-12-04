"""JSON/TCP transport. Server is a separate process; Blender uses poll only."""
import argparse
import hmac
import ipaddress
import json
from pathlib import Path
import select
import socket
import socketserver
import threading
import time
import uuid

try:
    from .core import Room
except ImportError:  # launched directly with Blender's bundled Python
    from core import Room

MAX_FRAME = 2 * 1024 * 1024


def encode(value):
    data = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf8') + b'\n'
    if len(data) > MAX_FRAME:
        raise ValueError('消息超过 2 MiB，缩小共享场景')
    return data


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, token, log):
        self.token = token
        self.room = Room()
        self.lock = threading.RLock()
        self.peers = {}
        self.log = Path(log)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        super().__init__(address, Handler)

    def broadcast(self, message):
        data = encode(message)
        for cid, peer in list(self.peers.items()):
            try:
                peer.request.sendall(data)
            except OSError:
                self.peers.pop(cid, None)
                peer.request.close()

    def presence(self):
        self.broadcast({'type': 'presence', 'users': [p.name for p in self.peers.values()]})


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        server = self.server
        self.cid, self.name = uuid.uuid4().hex, ''
        self.request.settimeout(10)
        try:
            raw = self.rfile.readline(MAX_FRAME + 1)
            if not raw.endswith(b'\n') or len(raw) > MAX_FRAME:
                return
            hello = json.loads(raw)
            if (not isinstance(hello, dict) or hello.get('type') != 'hello'
                    or not hmac.compare_digest(str(hello.get('token', '')), server.token)):
                self.request.sendall(encode({'type': 'error', 'reason': '连接口令不正确'}))
                return
            self.name = str(hello.get('name', 'Guest'))[:40] or 'Guest'
            with server.lock:
                if len(server.peers) >= 8:
                    self.request.sendall(encode({'type': 'error', 'reason': '最多 8 个客户端'}))
                    return
                server.peers[self.cid] = self
                self.request.sendall(encode({'type': 'welcome', 'client': self.cid, **server.room.snapshot()}))
                server.presence()
            # Clients heartbeat every 2 seconds. Also bounds blocked sendall.
            self.request.settimeout(10)
            while True:
                raw = self.rfile.readline(MAX_FRAME + 1)
                if not raw:
                    break
                if not raw.endswith(b'\n') or len(raw) > MAX_FRAME:
                    break
                message = json.loads(raw)
                if not isinstance(message, dict):
                    break
                if message.get('type') == 'ping':
                    continue
                if message.get('type') != 'op':
                    break
                with server.lock:
                    response = server.room.submit(message.get('op'), self.cid)
                    with server.log.open('a', encoding='utf8') as f:
                        f.write(json.dumps({'time': time.time(), 'user': self.name,
                                            'request': message, 'response': response}, ensure_ascii=False) + '\n')
                    if response['type'] == 'commit':
                        server.broadcast(response)
                    else:
                        self.request.sendall(encode(response))
        except (OSError, ValueError, TypeError):
            pass
        finally:
            with server.lock:
                server.peers.pop(self.cid, None)
                server.presence()


class Client:
    def __init__(self, host, port, token, name):
        ipaddress.ip_address(host)  # no blocking DNS lookup in Blender
        self.sock = socket.create_connection((host, port), timeout=2)
        self.sock.setblocking(False)
        self.incoming = b''
        self.outgoing = encode({'type': 'hello', 'token': token, 'name': name})
        self.last_ping = time.monotonic()

    def send(self, value):
        packet = encode(value)
        if len(self.outgoing) + len(packet) > 2 * MAX_FRAME:
            raise OSError('发送缓冲区已满，连接已停止')
        self.outgoing += packet

    def poll(self):
        if time.monotonic() - self.last_ping > 2:
            self.send({'type': 'ping'})
            self.last_ping = time.monotonic()
        readable, writable, _ = select.select([self.sock], [self.sock] if self.outgoing else [], [], 0)
        if writable:
            sent = self.sock.send(self.outgoing)
            self.outgoing = self.outgoing[sent:]
        if readable:
            data = self.sock.recv(65536)
            if not data:
                raise OSError('服务端已断开；本地场景保留，请导出记录后重新连接')
            self.incoming += data
        if len(self.incoming) > MAX_FRAME:
            raise OSError('接收消息超过限制')
        messages = []
        while b'\n' in self.incoming:
            line, self.incoming = self.incoming.split(b'\n', 1)
            messages.append(json.loads(line))
        return messages

    def close(self):
        self.sock.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=18765)
    parser.add_argument('--token', required=True)
    parser.add_argument('--log', required=True)
    args = parser.parse_args()
    if len(args.token) < 8:
        parser.error('token must contain at least 8 characters')
    with Server((args.host, args.port), args.token, args.log) as server:
        print(json.dumps({'ready': True, 'host': args.host, 'port': server.server_address[1]}), flush=True)
        server.serve_forever(poll_interval=0.1)


if __name__ == '__main__':
    main()
