"""Mo Vault and Mo Time Machine storage.

Files are sealed with AES-256-GCM in numbered 1 MiB pieces, so reordering,
cutting or editing a piece fails to open. The vault key is random; the password
(Argon2id) and a printed recovery key each wrap it. Time Machine uses the same
sealed format with a key that Windows protects for the signed-in user.
"""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import shutil
import struct
import time
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from toolkit import Staged, ToolError, api, regular_file, safe_name

PIECE = 1024**2
MAGIC = b"MODOCS1\0"
root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "MoDocs"


def seal(key, source, target, label):
    """source and target are open binary files."""
    prefix = secrets.token_bytes(8)
    target.write(MAGIC + prefix)
    cipher, number = AESGCM(key), 0
    piece = source.read(PIECE)
    while True:
        after = source.read(PIECE)
        last = not after
        target.write(cipher.encrypt(prefix + struct.pack(">I", number), piece, label + bytes([last])))
        if last:
            return
        piece, number = after, number + 1


def unseal(key, source, target, label):
    if source.read(8) != MAGIC:
        raise ToolError("This protected file is damaged.", "الملف المحمي تالف.")
    prefix = source.read(8)
    cipher, number = AESGCM(key), 0
    piece = source.read(PIECE + 16)
    while True:
        after = source.read(PIECE + 16)
        last = not after
        try:
            target.write(cipher.decrypt(prefix + struct.pack(">I", number), piece, label + bytes([last])))
        except InvalidTag:
            raise ToolError("This protected file was changed or damaged and was not opened.", "الملف المحمي تغيّر أو تلف ولم يتم فتحه.") from None
        if last:
            return
        piece, number = after, number + 1


def derive(password, salt, settings):
    from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
    return Argon2id(salt=salt, length=32, iterations=settings["t"], lanes=settings["p"], memory_cost=settings["m"]).derive(password.encode("utf-8"))


b64 = lambda data: base64.b64encode(data).decode()
raw = base64.b64decode


def write_json(path, value):
    stage = path.with_name(path.name + ".new")
    with open(stage, "wb") as output:
        output.write(value)
        output.flush()
        os.fsync(output.fileno())
    os.replace(stage, path)


class Vault:
    key = None
    touched = 0.0
    folder = property(lambda self: root / "Vault")

    def exists(self):
        return (self.folder / "vault.json").is_file()

    def create(self, password):
        if self.exists():
            raise ToolError("A vault already exists on this PC.", "توجد خزنة بالفعل على هذا الجهاز.")
        if len(password) < 8:
            raise ToolError("Use a password of 8 characters or more.", "استخدم كلمة سر من ٨ أحرف على الأقل.")
        (self.folder / "files").mkdir(parents=True, exist_ok=True)
        key, recovery = secrets.token_bytes(32), secrets.token_bytes(20)
        settings = dict(t=3, p=1, m=65536)
        salt = secrets.token_bytes(16)
        shown = base64.b32encode(recovery).decode()
        shown = "-".join(shown[i:i + 4] for i in range(0, 32, 4))
        nonce_a, nonce_b = secrets.token_bytes(12), secrets.token_bytes(12)
        head = dict(version=1, kdf="argon2id", settings=settings, salt=b64(salt),
                    password=[b64(nonce_a), b64(AESGCM(derive(password, salt, settings)).encrypt(nonce_a, key, b"password"))],
                    recovery=[b64(nonce_b), b64(AESGCM(hashlib.sha256(b"modocs-recovery" + recovery).digest()).encrypt(nonce_b, key, b"recovery"))])
        write_json(self.folder / "vault.json", json.dumps(head).encode())
        self.key, self.touched = key, time.monotonic()
        self.save_index([])
        return shown

    def head(self):
        try:
            return json.loads((self.folder / "vault.json").read_bytes())
        except (OSError, ValueError):
            raise ToolError("The vault file is missing or damaged.", "ملف الخزنة مفقود أو تالف.") from None

    def unlock(self, password="", recovery=""):
        head = self.head()
        try:
            if recovery:
                code = recovery.upper().replace("-", "").replace(" ", "")
                try:
                    wrap = hashlib.sha256(b"modocs-recovery" + base64.b32decode(code)).digest()
                except ValueError:
                    raise InvalidTag() from None
                self.key = AESGCM(wrap).decrypt(raw(head["recovery"][0]), raw(head["recovery"][1]), b"recovery")
            else:
                self.key = AESGCM(derive(password, raw(head["salt"]), head["settings"])).decrypt(raw(head["password"][0]), raw(head["password"][1]), b"password")
        except InvalidTag:
            time.sleep(0.5)
            raise ToolError("The password or recovery key is not correct.", "كلمة السر أو مفتاح الاسترداد غير صحيح.") from None
        self.touched = time.monotonic()

    def change(self, password):
        self.need()
        if len(password) < 8:
            raise ToolError("Use a password of 8 characters or more.", "استخدم كلمة سر من ٨ أحرف على الأقل.")
        head, salt, nonce = self.head(), secrets.token_bytes(16), secrets.token_bytes(12)
        head["salt"] = b64(salt)
        head["password"] = [b64(nonce), b64(AESGCM(derive(password, salt, head["settings"])).encrypt(nonce, self.key, b"password"))]
        write_json(self.folder / "vault.json", json.dumps(head).encode())

    def lock(self):
        self.key = None

    def need(self):
        if self.key is None:
            raise ToolError("Unlock the vault first.", "افتح الخزنة أولًا.")
        self.touched = time.monotonic()
        return self.key

    def index(self):
        nonce_and_data = (self.folder / "index.bin").read_bytes()
        try:
            return json.loads(AESGCM(self.need()).decrypt(nonce_and_data[:12], nonce_and_data[12:], b"index"))
        except InvalidTag:
            raise ToolError("The vault list was changed or damaged.", "قائمة الخزنة تغيرت أو تلفت.") from None

    def save_index(self, items):
        nonce = secrets.token_bytes(12)
        write_json(self.folder / "index.bin", nonce + AESGCM(self.need()).encrypt(nonce, json.dumps(items, ensure_ascii=False).encode(), b"index"))

    def add(self, source, replace=None):
        source = regular_file(source)
        ident = uuid.uuid4().hex
        target = self.folder / "files" / ident
        with open(source, "rb") as plain, open(target, "xb") as output:
            seal(self.need(), plain, output, ident.encode())
            output.flush()
            os.fsync(output.fileno())
        digest = hashlib.sha256()
        with open(target, "rb") as check:
            unseal(self.key, check, Sink(digest), ident.encode())
        with open(source, "rb") as plain:
            if hashlib.file_digest(plain, "sha256").digest() != digest.digest():
                target.unlink()
                raise ToolError("The file changed while it was being protected. Try again.", "تغيّر الملف أثناء حمايته. حاول مرة أخرى.")
        items = self.index()
        entry = dict(id=ident, name=source.name, size=source.stat().st_size, added=int(time.time()))
        old = next((i for i in items if i["id"] == replace), None)
        if old:
            entry["name"] = old["name"]
            items[items.index(old)] = entry
        else:
            items.append(entry)
        self.save_index(items)
        if old:
            (self.folder / "files" / old["id"]).unlink(missing_ok=True)
        return entry

    def entry(self, ident):
        found = next((i for i in self.index() if i["id"] == ident), None)
        if not found:
            raise ToolError("The file is not in the vault.", "الملف غير موجود في الخزنة.")
        return found

    def export(self, ident, target):
        self.entry(ident)
        with Staged(Path(target)) as stage, open(self.folder / "files" / ident, "rb") as source:
            with open(stage, "wb") as output:
                unseal(self.need(), source, output, ident.encode())

    def remove(self, ident):
        items = [i for i in self.index() if i["id"] != ident]
        self.save_index(items)
        (self.folder / "files" / ident).unlink(missing_ok=True)


class Sink:
    def __init__(self, digest):
        self.write = digest.update


vault = Vault()


@api("vault.state")
def state(job, **unused):
    return dict(exists=vault.exists(), open=vault.key is not None, idle=int(time.monotonic() - vault.touched) if vault.key else 0)


@api("vault.create")
def create(job, password, **unused):
    return dict(recovery=vault.create(password))


@api("vault.unlock")
def unlock(job, password="", recovery="", **unused):
    vault.unlock(password, recovery)
    return listing(job)


@api("vault.lock")
def lock(job, **unused):
    vault.lock()
    return {}


@api("vault.password")
def password(job, password, **unused):
    vault.change(password)
    return {}


@api("vault.list")
def listing(job, **unused):
    return dict(items=sorted(vault.index(), key=lambda i: i["name"].casefold()))


@api("vault.add")
def add(job, files, **unused):
    for number, file in enumerate(files):
        job.step(number / len(files), Path(file).name)
        vault.add(file)
    return listing(job)


@api("vault.export")
def export(job, id, target, **unused):
    vault.export(id, target)
    return {}


@api("vault.open")
def open_entry(job, id, session, **unused):
    """A private working copy for editing. The shell seals it again on close."""
    entry = vault.entry(id)
    hold = Path(session) / uuid.uuid4().hex
    hold.mkdir()
    target = hold / safe_name(entry["name"])
    vault.export(id, target)
    return dict(path=str(target))


@api("vault.update")
def update(job, id, path, **unused):
    entry = vault.add(path, id)
    wipe(Path(path))
    return dict(id=entry["id"])


@api("vault.remove")
def remove(job, id, **unused):
    vault.remove(id)
    return listing(job)


def wipe(path):
    """Overwrite then delete a working copy. SSDs may still keep old blocks."""
    try:
        size = path.stat().st_size
        with open(path, "r+b") as file:
            for _ in range(0, size, PIECE):
                file.write(b"\0" * min(PIECE, size))
            file.flush()
            os.fsync(file.fileno())
    finally:
        path.unlink(missing_ok=True)


# Mo Time Machine -------------------------------------------------------

def user_key():
    """A random key protected by Windows for this user account."""
    store = root / "Versions"
    store.mkdir(parents=True, exist_ok=True)
    file = store / "key.bin"
    if file.exists():
        return guard(file.read_bytes(), False)
    key = secrets.token_bytes(32)
    write_json(file, guard(key, True))
    return key


def guard(data, protect):
    if os.name != "nt":
        return data
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]
    buffer = ctypes.create_string_buffer(data, len(data))
    source, result = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), Blob()
    call = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ToolError("Windows could not open the version history for this account.", "تعذر على ويندوز فتح سجل الإصدارات لهذا الحساب.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(result.data)


def history(path):
    name = os.path.normcase(os.path.abspath(path))
    return root / "Versions" / hmac.new(user_key(), name.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def records(folder):
    try:
        data = (folder / "list.bin").read_bytes()
        return json.loads(AESGCM(user_key()).decrypt(data[:12], data[12:], b"versions"))
    except (OSError, ValueError, InvalidTag):
        return dict(path="", items=[])


def save_records(folder, value):
    nonce = secrets.token_bytes(12)
    write_json(folder / "list.bin", nonce + AESGCM(user_key()).encrypt(nonce, json.dumps(value, ensure_ascii=False).encode(), b"versions"))


def open_shared(path):
    """Read a user's document without stopping another program from replacing it meanwhile."""
    if os.name != "nt":
        return open(path, "rb")
    import ctypes
    import msvcrt
    from ctypes import wintypes
    create = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    handle = create(str(path), 0x80000000, 1 | 2 | 4, None, 3, 0x08000000, None)  # GENERIC_READ, share all, OPEN_EXISTING
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY), "rb")


@api("versions.add")
def add_version(job, path, keep=30, quota=1024**3, **unused):
    source = regular_file(path)
    if source.stat().st_size > 200 * 1024**2:
        return dict(added=False)
    folder = history(source)
    folder.mkdir(parents=True, exist_ok=True)
    known = records(folder)
    # One handle for both passes: a save may replace the document while it is read here.
    with open_shared(source) as plain:
        digest = hashlib.file_digest(plain, "sha256").hexdigest()
        if known["items"] and known["items"][-1]["sha256"] == digest:
            return dict(added=False)
        size = plain.tell()
        plain.seek(0)
        ident = uuid.uuid4().hex
        with open(folder / ident, "xb") as output:
            seal(user_key(), plain, output, ident.encode())
            output.flush()
            os.fsync(output.fileno())
    known["path"] = str(source)
    known["items"].append(dict(id=ident, time=int(time.time()), size=size, sha256=digest))
    dropped = []
    while len(known["items"]) > keep or (len(known["items"]) > 1 and sum(i["size"] for i in known["items"]) > quota):
        dropped.append(known["items"].pop(0))
    save_records(folder, known)
    listed = {i["id"] for i in known["items"]} | {"list.bin", "list.bin.new"}
    for stray in folder.iterdir():  # Also clears copies left by an interruption.
        if stray.name not in listed:
            stray.unlink(missing_ok=True)
    return dict(added=True, count=len(known["items"]))


@api("versions.list")
def versions(job, path, **unused):
    return dict(items=records(history(path))["items"][::-1])


@api("versions.restore")
def restore(job, path, id, target, **unused):
    folder = history(path)
    entry = next((i for i in records(folder)["items"] if i["id"] == id), None)
    if not entry:
        raise ToolError("This version is no longer stored.", "هذا الإصدار لم يعد محفوظًا.")
    with Staged(Path(target)) as stage, open(folder / id, "rb") as source, open(stage, "wb") as output:
        unseal(user_key(), source, output, id.encode())
        output.flush()
        with open(stage, "rb") as check:
            if hashlib.file_digest(check, "sha256").hexdigest() != entry["sha256"]:
                raise ToolError("This stored version is damaged.", "الإصدار المحفوظ تالف.")
    return dict(path=str(target))


@api("versions.clear")
def clear(job, path="", **unused):
    if path:
        shutil.rmtree(history(path), ignore_errors=True)
    else:
        shutil.rmtree(root / "Versions", ignore_errors=True)
    return {}
