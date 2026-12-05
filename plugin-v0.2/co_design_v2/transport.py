"""Fraction-preserving JSON/TCP transport for CoDesign 0.2 (standalone server + non-blocking Blender poll client)."""
import argparse
import hmac
import ipaddress
import os
from pathlib import Path
import select
import socket
import socketserver
import threading
import time
import uuid

try:
    from .codec import decode, encode
    from .core import POLICIES, Room
except ImportError:
    from codec import decode, encode
    from core import POLICIES, Room

MAX_FRAME = 2 * 1024 * 1024


def frame(value):
    data = encode(value).encode('utf-8') + b'\n'
    if len(data) > MAX_FRAME:
        raise ValueError('消息超过 2 MiB，请缩小共享场景')
    return data


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, token, log, policy='hc2_v02', allow_smt=None):
        self.token = token
        self.room = Room(policy=policy, allow_smt=allow_smt)
        self.lock = threading.RLock()
        self.peers = {}
        self.staged_batch = []
        self.log = Path(log)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        super().__init__(address, Handler)

    def write_log(self, entry):
        with self.log.open('a', encoding='utf-8') as f:
            f.write(encode({'time': time.time(), **entry}) + '\n')

    def broadcast(self, message):
        data = frame(message)
        for cid, peer in list(self.peers.items()):
            try:
                peer.request.sendall(data)
            except OSError:
                self.peers.pop(cid, None)
                peer.request.close()

    def presence(self):
        self.broadcast({
            'type': 'presence',
            'users': [p.name for p in self.peers.values()],
            'staged_count': len(self.staged_batch),
        })


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        server = self.server
        self.cid, self.name = uuid.uuid4().hex, ''
        self.request.settimeout(15)
        try:
            raw = self.rfile.readline(MAX_FRAME + 1)
            if not raw.endswith(b'\n') or len(raw) > MAX_FRAME:
                return
            hello = decode(raw)
            if (not isinstance(hello, dict) or hello.get('type') != 'hello'
                    or not hmac.compare_digest(str(hello.get('token', '')), server.token)):
                self.request.sendall(frame({'type': 'error', 'reason': '连接口令不正确'}))
                return
            self.name = str(hello.get('name', 'Guest'))[:40] or 'Guest'
            with server.lock:
                if len(server.peers) >= 8:
                    self.request.sendall(frame({'type': 'error', 'reason': '最多支持 8 个在线客户端'}))
                    return
                server.peers[self.cid] = self
                self.request.sendall(frame({
                    'type': 'welcome',
                    'client': self.cid,
                    'staged_count': len(server.staged_batch),
                    **server.room.snapshot(),
                }))
                server.presence()

            self.request.settimeout(15)
            while True:
                raw = self.rfile.readline(MAX_FRAME + 1)
                if not raw or not raw.endswith(b'\n') or len(raw) > MAX_FRAME:
                    break
                message = decode(raw)
                if not isinstance(message, dict):
                    break
                mtype = message.get('type')
                if mtype == 'ping':
                    continue
                with server.lock:
                    if mtype == 'op':
                        if message.get('hold_in_batch', False):
                            op_obj = message.get('op') or {}
                            server.staged_batch.append(dict(
                                op=op_obj,
                                client=self.cid,
                                user=self.name,
                                sidecar=message.get('sidecar'),
                                inspection=message.get('inspection'),
                                is_carried=bool(message.get('is_carried', False)),
                            ))
                            ack = {
                                'type': 'staged',
                                'op_id': op_obj.get('id'),
                                'client': self.cid,
                                'staged_count': len(server.staged_batch),
                                'revision': server.room.revision,
                            }
                            server.write_log({'user': self.name, 'request': message, 'response': ack})
                            self.request.sendall(frame(ack))
                            server.presence()
                        else:
                            resp = server.room.submit(
                                message.get('op'),
                                self.cid,
                                sidecar=message.get('sidecar'),
                                inspection=message.get('inspection'),
                                is_carried=bool(message.get('is_carried', False)),
                            )
                            server.write_log({'user': self.name, 'request': message, 'response': resp})
                            if resp['type'] == 'commit':
                                server.broadcast(resp)
                            else:
                                self.request.sendall(frame(resp))
                    elif mtype == 'flush_batch':
                        batch_items = list(server.staged_batch)
                        server.staged_batch.clear()
                        if not batch_items:
                            self.request.sendall(frame({
                                'type': 'batch_empty',
                                'revision': server.room.revision,
                            }))
                            continue
                        resp = server.room.submit_batch(batch_items)
                        server.write_log({'user': self.name, 'request': message, 'batch_size': len(batch_items), 'response': resp})
                        if resp['type'] == 'commit_batch':
                            server.broadcast(resp)
                            server.presence()
                        else:
                            # Notify each participant who had staged operations in this rejected batch
                            owners = {}
                            for item in batch_items:
                                owners.setdefault(item['client'], []).append(item['op'])
                            for cid, ops_list in owners.items():
                                peer = server.peers.get(cid)
                                if peer is not None:
                                    try:
                                        peer.request.sendall(frame({
                                            'type': 'reject',
                                            'category': resp['category'],
                                            'reason': resp['reason'],
                                            'certificate': resp['certificate'],
                                            'witnesses': resp.get('witnesses', []),
                                            'op_id': ops_list[-1].get('id'),
                                            'rejected_ops': ops_list,
                                            'client': cid,
                                            **server.room.snapshot(),
                                        }))
                                    except OSError:
                                        pass
                            server.presence()
                    elif mtype == 'undo':
                        resp = server.room.submit_undo(
                            message.get('target_revision'),
                            self.cid,
                            op_id=message.get('op_id'),
                        )
                        server.write_log({'user': self.name, 'request': message, 'response': resp})
                        if resp['type'] == 'commit':
                            server.broadcast(resp)
                        else:
                            self.request.sendall(frame(resp))
                    elif mtype == 'get_lineage':
                        snap = server.room.disposition.snapshot()
                        self.request.sendall(frame({
                            'type': 'lineage',
                            'disposition': snap,
                            'undone_revisions': server.room.undone_revisions,
                            'revision': server.room.revision,
                        }))
                    else:
                        break
        except (OSError, ValueError, TypeError):
            pass
        finally:
            with server.lock:
                server.peers.pop(self.cid, None)
                server.presence()


class Client:
    def __init__(self, host, port, token, name):
        ipaddress.ip_address(host)
        self.sock = socket.create_connection((host, port), timeout=3)
        self.sock.setblocking(False)
        self.incoming = b''
        self.outgoing = frame({'type': 'hello', 'token': token, 'name': name})
        self.last_ping = time.monotonic()

    def send(self, value):
        packet = frame(value)
        if len(self.outgoing) + len(packet) > 2 * MAX_FRAME:
            raise OSError('发送缓冲区已满，连接已停止')
        self.outgoing += packet

    def poll(self):
        if time.monotonic() - self.last_ping > 2.0:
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
            messages.append(decode(line))
        return messages

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=18766)
    parser.add_argument('--token', required=True)
    parser.add_argument('--log', required=True)
    parser.add_argument('--policy', default='hc2_v02', choices=POLICIES)
    parser.add_argument('--z3-path', default='')
    parser.add_argument('--disable-smt', action='store_true')
    args = parser.parse_args()
    if len(args.token) < 8:
        parser.error('token must contain at least 8 characters')
    if args.z3_path:
        os.environ['CODESIGN_Z3_PATH'] = args.z3_path
    allow_smt = False if args.disable_smt else None
    with Server((args.host, args.port), args.token, args.log, policy=args.policy, allow_smt=allow_smt) as server:
        print(encode({
            'ready': True,
            'host': args.host,
            'port': server.server_address[1],
            'policy': server.room.policy,
            'solver_backend': server.room.snapshot()['solver_backend'],
        }), flush=True)
        server.serve_forever(poll_interval=0.05)


if __name__ == '__main__':
    main()
