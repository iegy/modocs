"""Mo Drop — Powered by Jisr: a temporary private room between this PC and a
phone browser on the same Wi-Fi.

One TLS listener on one private address, started by the person and closed at
the end of the session. The phone proves a one-time QR secret or a six-digit
PIN, then the person allows it on the PC. Every piece and every finished file
is checked with SHA-256.
"""
import datetime
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import tempfile
import threading
import time
from urllib.parse import parse_qs, quote, unquote, urlsplit

from toolkit import mark_web, ToolError, api, move_new, regular_file, resource, safe_name, unused

PIECE = 4 * 1024**2
MAX_FILE = 20 * 1024**3
room = None


def addresses():
    """Private IPv4 addresses, the default route first."""
    found = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))  # Picks a route; sends nothing.
            found.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        found += [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    result = []
    for item in found:
        address = ipaddress.ip_address(item)
        if address.is_private and not address.is_loopback and not address.is_link_local and item not in result:
            result.append(item)
    return result


def certificate(host):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "MoDocs Mo Drop")])
    now = datetime.datetime.now(datetime.timezone.utc)
    made = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(hours=1)).not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]), False).sign(key, hashes.SHA256()))
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()) + made.public_bytes(serialization.Encoding.PEM)
    return pem, made.fingerprint(hashes.SHA256()).hex(":").upper()


class Room:
    def __init__(self, folder, host, minutes=15):
        self.folder = Path(folder)
        self.hold = Path(tempfile.mkdtemp(prefix="modocs-drop-"))
        self.secret, self.pin = secrets.token_urlsafe(24), f"{secrets.randbelow(10**6):06d}"
        self.life, self.touched = minutes * 60, time.monotonic()
        self.guests, self.offers, self.incoming, self.received = {}, {}, {}, []
        self.failures, self.closed, self.lock = 0, False, threading.Lock()
        pem, self.fingerprint = certificate(host)
        store = self.hold / "tls.pem"
        store.write_bytes(pem)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(store)
        store.unlink()
        outer = self

        class Server(ThreadingHTTPServer):
            daemon_threads = True
            request_queue_size = 8

            def get_request(self):
                connection, address = self.socket.accept()
                connection.settimeout(30)
                return context.wrap_socket(connection, server_side=True, do_handshake_on_connect=False), address

            def handle_error(self, request, address):
                pass

        class Handler(Guest):
            room = outer
        self.server = Server((host, 0), Handler)
        self.url = f"https://{host}:{self.server.server_address[1]}/"
        threading.Thread(target=self.server.serve_forever, kwargs=dict(poll_interval=0.3), daemon=True).start()
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        while not self.closed:
            time.sleep(1)
            if time.monotonic() - self.touched > self.life:
                self.close()

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
        self.server.shutdown()
        self.server.server_close()
        for upload in self.incoming.values():
            upload["file"].close()
        shutil.rmtree(self.hold, ignore_errors=True)

    def offer(self, files):
        for file in files:
            path = regular_file(file)
            ident = secrets.token_urlsafe(9)
            info = path.stat()
            with open(path, "rb") as data:
                digest = hashlib.file_digest(data, "sha256").hexdigest()
            self.offers[ident] = dict(id=ident, name=path.name, size=info.st_size, path=path, sha256=digest, stamp=(info.st_mtime_ns, info.st_size), sent=0)

    def guest(self, token):
        with self.lock:
            return next((g for key, g in self.guests.items() if hmac.compare_digest(key, token)), None)

    def join(self, proof, address, agent):
        with self.lock:
            if self.failures >= 5 or self.closed:
                return None
            if not (hmac.compare_digest(proof.encode(), self.secret.encode()) or hmac.compare_digest(proof.encode(), self.pin.encode())):
                self.failures += 1
                if self.failures >= 5:
                    threading.Thread(target=self.close, daemon=True).start()
                return None
            token = secrets.token_urlsafe(32)
            kind = "iPhone" if "iPhone" in agent else "iPad" if "iPad" in agent else "Android" if "Android" in agent else "Browser"
            self.guests[token] = dict(id=secrets.token_hex(4), address=address, kind=kind, state="waiting")
            self.pin = f"{secrets.randbelow(10**6):06d}"  # A used code never works twice.
            self.secret = secrets.token_urlsafe(24)
            return token


class Guest(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "MoDrop", ""
    room = None

    def log_message(self, *unused_):
        pass

    def reply(self, code, body=b"", kind="application/json; charset=utf-8", **headers):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.safe_headers()
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def safe_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; form-action 'none'; base-uri 'none'")

    def body(self, limit):
        size = int(self.headers.get("Content-Length") or 0)
        if not 0 <= size <= limit:
            self.close_connection = True
            self.reply(413, {"error": "size"})
            return None
        return self.rfile.read(size)

    def allowed(self):
        cookie = {k.strip(): v for k, _, v in (p.partition("=") for p in (self.headers.get("Cookie") or "").split(";"))}
        guest = self.room.guest(cookie.get("modrop", ""))
        if guest is None or guest["address"] != self.client_address[0]:
            self.close_connection = True
            self.reply(401, {"error": "pair"})
            return None
        if guest["state"] != "allowed":
            self.close_connection = self.command != "GET"
            self.reply(403, {"error": guest["state"]})
            return None
        self.room.touched = time.monotonic()
        return guest

    def trusted(self):
        # A phone keeps its connection open. Closing the room on the PC must end that too.
        if self.room.closed:
            self.close_connection = True
            self.reply(410, {"error": "closed"})
            return False
        origin = self.headers.get("Origin")
        host = urlsplit(self.room.url).netloc
        if self.headers.get("Host") != host or (origin and urlsplit(origin).netloc != host):
            self.close_connection = True
            self.reply(403, {"error": "origin"})
            return False
        return True

    def do_GET(self):
        if not self.trusted():
            return
        path = urlsplit(self.path).path
        if path == "/":
            return self.reply(200, resource("drop", "index.html").read_bytes(), "text/html; charset=utf-8")
        if path in ("/drop.js", "/drop.css"):
            return self.reply(200, resource("drop", path[1:]).read_bytes(), "text/javascript" if path.endswith("js") else "text/css")
        if path == "/state":
            if self.allowed():
                self.reply(200, dict(files=[{k: o[k] for k in ("id", "name", "size", "sha256")} for o in self.room.offers.values()],
                                     received=[dict(name=r["name"], size=r["size"], sha256=r["sha256"]) for r in self.room.received]))
            return
        if path.startswith("/file/"):
            if self.allowed():
                self.send_file(path[6:])
            return
        self.reply(404, {"error": "missing"})

    def send_file(self, ident):
        offer = self.room.offers.get(ident)
        if not offer:
            return self.reply(404, {"error": "missing"})
        try:
            file = open(offer["path"], "rb")
        except OSError:
            return self.reply(410, {"error": "gone"})
        with file:
            info = os.fstat(file.fileno())
            if (info.st_mtime_ns, info.st_size) != offer["stamp"]:
                return self.reply(410, {"error": "changed"})
            first, last, code = 0, offer["size"] - 1, 200
            span = self.headers.get("Range")
            if span:
                try:
                    a, _, b = span.removeprefix("bytes=").partition("-")
                    first = int(a) if a else max(0, offer["size"] - int(b))
                    last = min(last, int(b)) if a and b else last
                    code = 206
                except ValueError:
                    first = offer["size"]
                if first > last:
                    return self.reply(416, {"error": "range"})
            self.send_response(code)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(max(0, last - first + 1)))
            self.send_header("Accept-Ranges", "bytes")
            if code == 206:
                self.send_header("Content-Range", f"bytes {first}-{last}/{offer['size']}")
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(offer["name"]))
            self.send_header("X-SHA256", offer["sha256"])
            self.safe_headers()
            self.end_headers()
            file.seek(first)
            left = last - first + 1
            while left > 0 and not self.room.closed:
                piece = file.read(min(262144, left))
                if not piece:
                    break
                self.wfile.write(piece)
                left -= len(piece)
                offer["sent"] = max(offer["sent"], last + 1 - left)
                self.room.touched = time.monotonic()

    def do_POST(self):
        if not self.trusted():
            return
        path = urlsplit(self.path).path
        if path == "/pair":
            data = self.body(1024)
            if data is None:
                return
            try:
                proof = str(json.loads(data)["proof"])[:100]
            except (ValueError, KeyError, TypeError):
                return self.reply(400, {"error": "bad"})
            token = self.room.join(proof, self.client_address[0], self.headers.get("User-Agent", ""))
            if not token:
                time.sleep(0.6)
                return self.reply(403, {"error": "code", "left": max(0, 5 - self.room.failures)})
            return self.reply(200, {"ok": True}, Set_Cookie=f"modrop={token}; Secure; HttpOnly; SameSite=Strict; Path=/")
        guest = self.allowed()
        if not guest:
            return
        if path == "/begin":
            data = self.body(4096)
            if data is None:
                return
            try:
                wanted = json.loads(data)
                name, size, stamp = safe_name(str(wanted["name"])), int(wanted["size"]), str(wanted.get("stamp", ""))[:80]
            except (ValueError, KeyError, TypeError):
                return self.reply(400, {"error": "bad"})
            if not 0 <= size <= MAX_FILE:
                return self.reply(413, {"error": "size"})
            if size > shutil.disk_usage(self.room.hold).free - 256 * 1024**2 or size > shutil.disk_usage(self.room.folder).free - 64 * 1024**2:
                return self.reply(507, {"error": "space"})
            key = hashlib.sha256(f"{guest['id']}|{name}|{size}|{stamp}".encode()).hexdigest()[:24]
            with self.room.lock:
                upload = self.room.incoming.get(key)
                if upload is None:
                    if len(self.room.incoming) >= 20:
                        return self.reply(429, {"error": "busy"})
                    upload = dict(id=key, name=name, size=size, done=0, guest=guest["id"], file=open(self.room.hold / key, "w+b"), gate=threading.Lock(), hash=hashlib.sha256())
                    self.room.incoming[key] = upload
            return self.reply(200, {"id": key, "offset": upload["done"], "piece": PIECE})
        self.reply(404, {"error": "missing"})

    def do_PUT(self):
        if not self.trusted():
            return
        guest = self.allowed()
        if not guest:
            return
        url = urlsplit(self.path)
        upload = self.room.incoming.get(url.path.removeprefix("/up/"))
        if not upload or upload["guest"] != guest["id"]:
            self.close_connection = True
            return self.reply(404, {"error": "missing"})
        data = self.body(PIECE)
        if data is None:
            return
        with upload["gate"]:
            offset = int((parse_qs(url.query).get("offset") or ["-1"])[0])
            if offset != upload["done"] or offset + len(data) > upload["size"]:
                return self.reply(409, {"offset": upload["done"]})
            if hashlib.sha256(data).hexdigest() != self.headers.get("X-SHA256", "").lower():
                return self.reply(422, {"error": "digest", "offset": upload["done"]})
            upload["file"].seek(offset)
            upload["file"].write(data)
            upload["hash"].update(data)
            upload["done"] += len(data)
            self.room.touched = time.monotonic()
            if upload["done"] < upload["size"]:
                return self.reply(200, {"offset": upload["done"]})
            self.finish_upload(upload)
        self.reply(200, {"offset": upload["done"], "sha256": upload["hash"].hexdigest()})

    def finish_upload(self, upload):
        file = upload["file"]
        file.flush()
        os.fsync(file.fileno())
        file.close()
        name = Path(upload["name"])
        target = unused(self.room.folder, name.stem, name.suffix)
        stage = target.with_name(".modocs-" + secrets.token_hex(12))
        shutil.move(self.room.hold / upload["id"], stage)
        try:
            with open(stage, "rb") as check:
                if hashlib.file_digest(check, "sha256").hexdigest() != upload["hash"].hexdigest():
                    raise OSError("digest")
            mark_web(stage)
            move_new(stage, target)
        finally:
            stage.unlink(missing_ok=True)
        self.room.received.append(dict(name=target.name, path=str(target), size=upload["size"], sha256=upload["hash"].hexdigest()))
        del self.room.incoming[upload["id"]]


def need():
    if room is None or room.closed:
        raise ToolError("The room is closed.", "الغرفة مغلقة.")
    return room


@api("drop.start")
def start(job, folder, files=(), address=None, **unused_):
    global room
    if room and not room.closed:
        room.close()
    known = addresses()
    if not known:
        raise ToolError("Connect this PC to a private Wi-Fi or network first.", "وصّل الجهاز بشبكة Wi-Fi خاصة أولًا.")
    host = address if address in known else known[0]
    if not Path(folder).is_dir():
        raise ToolError("Choose a folder for received files.", "اختر مجلدًا للملفات المستلمة.")
    room = Room(folder, host)
    room.offer(files)
    return dict(status(job), addresses=known, address=host)


@api("drop.status")
def status(job, **unused_):
    here = need()
    import segno
    link = f"{here.url}#{here.secret}"
    code = segno.make(link, error="m", micro=False)
    return dict(url=here.url, link=link, pin=here.pin, fingerprint=here.fingerprint, left=max(0, int(here.life - (time.monotonic() - here.touched))),
                qr=["".join("1" if cell else "0" for cell in row) for row in code.matrix],
                guests=[dict(id=g["id"], kind=g["kind"], address=g["address"], state=g["state"]) for g in list(here.guests.values())],
                offers=[dict(name=o["name"], size=o["size"], sent=o["sent"], id=o["id"]) for o in list(here.offers.values())],
                incoming=[dict(name=u["name"], size=u["size"], done=u["done"]) for u in list(here.incoming.values())],
                received=list(here.received))


@api("drop.allow")
def allow(job, id, yes=True, **unused_):
    here = need()
    with here.lock:
        for token, guest in list(here.guests.items()):
            if guest["id"] == id:
                if yes:
                    guest["state"] = "allowed"
                else:
                    del here.guests[token]
    return status(job)


@api("drop.offer")
def offer(job, files, **unused_):
    need().offer(files)
    return status(job)


@api("drop.withdraw")
def withdraw(job, id, **unused_):
    need().offers.pop(id, None)
    return status(job)


@api("drop.stop")
def stop(job, **unused_):
    global room
    if room:
        room.close()
    room = None
    return {}
