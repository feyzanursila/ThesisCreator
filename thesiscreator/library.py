"""Private thesis library. A revision contains an intact ThesisCreator folder."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
from io import BytesIO
from pathlib import Path
import secrets
import sqlite3
import stat
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from . import archive


class Missing(LookupError):
    pass


class Conflict(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def inventory(folder):
    root_info = folder.lstat()
    if not stat.S_ISDIR(root_info.st_mode) or getattr(root_info, "st_file_attributes", 0) & 1024:
        raise ValueError("Tez kökü normal bir klasör olmalı.")
    items = {}
    for path in sorted(folder.rglob("*")):
        info = path.lstat()
        key = path.relative_to(folder).as_posix()
        if path.is_symlink() or getattr(info, "st_file_attributes", 0) & 1024:
            raise ValueError(f"Bağlantı içeren klasör aktarılamaz: {key}")
        if stat.S_ISDIR(info.st_mode):
            items[key + "/"] = None
        elif stat.S_ISREG(info.st_mode):
            items[key] = archive.digest(path)
        else:
            raise ValueError(f"Desteklenmeyen dosya: {key}")
    return items


def pack(folder):
    expected = inventory(folder)
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as zipped:
        for name in expected:
            zipped.write(folder / name, name)
    data = buffer.getvalue()
    with ZipFile(BytesIO(data)) as zipped:
        actual = {
            entry.filename: None if entry.is_dir() else archive_hash(zipped, entry)
            for entry in zipped.infolist()
        }
    if actual != expected or inventory(folder) != expected:
        raise Conflict("Dosyalar okunurken değişti. Düzenleme bittikten sonra yeniden deneyin.")
    return data, expected


def archive_hash(zipped, entry):
    with zipped.open(entry) as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


@contextmanager
def unpack(data):
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        with ZipFile(BytesIO(data)) as zipped:
            # Only snapshots created by pack() enter the database.
            zipped.extractall(folder)
        yield folder


def summary(folder):
    meta = archive.read_json(folder / "KUNYE.json")
    if (meta.get("seviye") not in tuple(archive.LEVELS) or type(meta.get("yil")) is not int
            or not 1000 <= meta["yil"] <= 9999
            or not isinstance(meta.get("kimlik"), str)
            or meta["kimlik"] in {"", ".", ".."} or any(c in meta["kimlik"] for c in "/\\:")
            or not isinstance(meta.get("baslik"), str) or not meta["baslik"].strip()
            or not isinstance(meta.get("bolum"), str) or not meta["bolum"].strip()
            or not isinstance(meta.get("etiketler"), list)
            or not all(isinstance(tag, str) for tag in meta["etiketler"])):
        raise ValueError("Tez künyesi eksik veya uyumsuz.")
    state = archive.state_at(folder)
    changed = archive.first_changed(folder, state)
    stage = changed[0] if changed else archive.next_gate(state)
    progress = list(archive.GATES).index(stage) if stage else len(archive.GATES)
    return meta, stage, progress, changed


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 << 20)


class Library:
    def __init__(self, database):
        self.database = Path(database)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS account (
                    name TEXT PRIMARY KEY, salt BLOB NOT NULL, password BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS session (
                    token BLOB PRIMARY KEY, owner TEXT NOT NULL REFERENCES account(name),
                    expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS thesis (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES account(name),
                    origin TEXT, created TEXT, updated TEXT, status TEXT NOT NULL,
                    head INTEGER NOT NULL);
                CREATE UNIQUE INDEX IF NOT EXISTS thesis_origin ON thesis(origin);
                CREATE TABLE IF NOT EXISTS revision (
                    thesis TEXT NOT NULL REFERENCES thesis(id) ON DELETE CASCADE,
                    number INTEGER NOT NULL, saved TEXT NOT NULL, content BLOB NOT NULL,
                    PRIMARY KEY(thesis, number));
                CREATE TABLE IF NOT EXISTS advisor_access (
                    thesis TEXT NOT NULL REFERENCES thesis(id) ON DELETE CASCADE,
                    advisor TEXT NOT NULL REFERENCES account(name), PRIMARY KEY(thesis, advisor));
                CREATE TABLE IF NOT EXISTS advisor_note (
                    id INTEGER PRIMARY KEY,
                    thesis TEXT NOT NULL REFERENCES thesis(id) ON DELETE CASCADE,
                    advisor TEXT NOT NULL REFERENCES account(name),
                    revision INTEGER NOT NULL, decision TEXT NOT NULL, note TEXT NOT NULL, saved TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS security_event (
                    id INTEGER PRIMARY KEY, event TEXT NOT NULL, saved TEXT NOT NULL);
            """)

    @contextmanager
    def connect(self, write=False):
        db = sqlite3.connect(self.database, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA secure_delete = ON")
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def add_user(self, name, password):
        if not name.strip() or len(name) > 80 or not 12 <= len(password) <= 1024:
            raise ValueError("Hesap adı 1–80, parola 12–1024 karakter olmalı.")
        salt = secrets.token_bytes(16)
        with self.connect(write=True) as db:
            db.execute("INSERT INTO account VALUES (?, ?, ?)", (name, salt, password_hash(password, salt)))

    def login(self, name, password):
        if len(name) > 80 or len(password) > 1024:
            raise Missing("Hesap adı veya parola hatalı.")
        with self.connect() as db:
            user = db.execute("SELECT * FROM account WHERE name = ?", (name,)).fetchone()
        if not hmac.compare_digest(password_hash(password, user["salt"] if user else bytes(16)),
                                   user["password"] if user else bytes(64)) or not user:
            self.security_event("login_rejected")
            raise Missing("Hesap adı veya parola hatalı.")
        token = secrets.token_urlsafe(32)
        timestamp = datetime.now(timezone.utc).timestamp()
        with self.connect(write=True) as db:
            db.execute("DELETE FROM session WHERE expires <= ?", (timestamp,))
            db.execute("INSERT INTO session VALUES (?, ?, ?)", (self.token_hash(token), name, timestamp + 43200))
        return token

    @staticmethod
    def token_hash(token):
        return hashlib.sha256(token.encode()).digest()

    def user(self, token):
        with self.connect() as db:
            row = db.execute("SELECT owner FROM session WHERE token = ? AND expires > ?",
                             (self.token_hash(token), datetime.now(timezone.utc).timestamp())).fetchone()
        return row["owner"] if row else None

    def logout(self, token):
        with self.connect(write=True) as db:
            db.execute("DELETE FROM session WHERE token = ?", (self.token_hash(token),))

    def create(self, owner, folder, origin=None, expected=None):
        summary(folder)
        data, files = pack(folder)
        with unpack(data) as snapshot:
            if inventory(snapshot) != files:
                raise Conflict("Aktarım kopyası kaynakla uyuşmuyor.")
        if expected is not None and files != expected:
            raise Conflict("Kaynak ön kontrolden sonra değişti.")
        key, saved = secrets.token_hex(16), now()
        with self.connect(write=True) as db:
            if origin is not None:
                existing = db.execute("SELECT id, owner FROM thesis WHERE origin = ?", (origin,)).fetchone()
                if existing:
                    if existing["owner"] != owner:
                        raise Conflict("Bu kaynak başka bir aktarımla zaten kaydedilmiş.")
                    first = self.revision(db, existing["id"], 1)
                    with unpack(first) as folder:
                        if inventory(folder) != files:
                            raise Conflict("Bu kaynak farklı içerikle daha önce aktarıldı.")
                    return existing["id"]
            date = saved if origin is None else None
            db.execute("INSERT INTO thesis VALUES (?, ?, ?, ?, ?, 'active', 1)",
                       (key, owner, origin, date, date))
            db.execute("INSERT INTO revision VALUES (?, 1, ?, ?)", (key, saved, data))
        return key

    @staticmethod
    def owned(db, owner, key):
        row = db.execute("SELECT * FROM thesis WHERE owner = ? AND id = ?", (owner, key)).fetchone()
        if not row:
            raise Missing("Tez bulunamadı.")
        return row

    @staticmethod
    def revision(db, key, number):
        row = db.execute("SELECT content FROM revision WHERE thesis = ? AND number = ?", (key, number)).fetchone()
        if not row:
            raise Missing("Sürüm bulunamadı.")
        return row["content"]

    def list(self, owner):
        with self.connect() as db:
            return db.execute("SELECT * FROM thesis WHERE owner = ? ORDER BY updated DESC, id", (owner,)).fetchall()

    def read(self, owner, key, number=None):
        with self.connect() as db:
            with db:
                db.execute("BEGIN")
                row = self.owned(db, owner, key)
                return row, self.revision(db, key, row["head"] if number is None else number)

    def history(self, owner, key):
        with self.connect() as db:
            self.owned(db, owner, key)
            return db.execute("SELECT number, saved FROM revision WHERE thesis = ? ORDER BY number DESC",
                              (key,)).fetchall()

    def save(self, owner, key, base, data):
        with self.connect(write=True) as db:
            row = self.owned(db, owner, key)
            if row["status"] != "active" or row["head"] != base:
                raise Conflict("Tez başka bir işlemle değişti. Düzenlemenizin kopyasını alın ve güncel sürümü açın.")
            if data == self.revision(db, key, base):
                return base
            saved = now()
            db.execute("INSERT INTO revision VALUES (?, ?, ?, ?)", (key, base + 1, saved, data))
            db.execute("UPDATE thesis SET head = ?, updated = ? WHERE id = ?", (base + 1, saved, key))
            return base + 1

    def lifecycle(self, owner, key, action):
        transitions = {
            "archive": ({"active"}, "archived"),
            "trash": ({"active", "archived"}, "trashed"),
            "restore": ({"archived", "trashed"}, "active"),
            "purge": ({"trashed"}, None),
        }
        allowed, target = transitions[action]
        with self.connect(write=True) as db:
            row = self.owned(db, owner, key)
            if row["status"] not in allowed:
                raise Conflict("Tezin durumu değişti.")
            if target:
                db.execute("UPDATE thesis SET status = ? WHERE id = ?", (target, key))
            else:
                db.execute("DELETE FROM thesis WHERE id = ?", (key,))

    def advisor_share(self, owner, key, advisor, grant):
        with self.connect(write=True) as db:
            row = self.owned(db, owner, key)
            if row["status"] != "active" or advisor == owner:
                raise Conflict("Etkin bir tez ve ayrı bir danışman hesabı gerekir.")
            if grant:
                if not db.execute("SELECT 1 FROM account WHERE name = ?", (advisor,)).fetchone():
                    raise Missing("Danışman hesabı bulunamadı.")
                db.execute("INSERT OR IGNORE INTO advisor_access VALUES (?, ?)", (key, advisor))
            else:
                db.execute("DELETE FROM advisor_access WHERE thesis = ? AND advisor = ?", (key, advisor))

    @staticmethod
    def advisor_scope(db, advisor, key):
        row = db.execute("""SELECT t.* FROM thesis t JOIN advisor_access a ON t.id = a.thesis
                            WHERE t.id = ? AND a.advisor = ? AND t.status = 'active'""", (key, advisor)).fetchone()
        if not row:
            raise Missing()
        return row

    def advisor_list(self, advisor):
        with self.connect() as db:
            return db.execute("""SELECT t.* FROM thesis t JOIN advisor_access a ON t.id = a.thesis
                                 WHERE a.advisor = ? AND t.status = 'active'""", (advisor,)).fetchall()

    def advisor_read(self, advisor, key):
        with self.connect() as db:
            db.execute("BEGIN")
            row = self.advisor_scope(db, advisor, key)
            return row, self.revision(db, key, row["head"])

    def advisor_note(self, advisor, key, revision, decision, note):
        if decision not in ("yorum", "duzeltme", "onay") or not 1 <= len(note.strip()) <= 5000:
            raise ValueError("Karar ve en fazla 5.000 karakterlik gerekçe girin.")
        with self.connect(write=True) as db:
            row = self.advisor_scope(db, advisor, key)
            if row["head"] != revision:
                raise Conflict("Sürüm değişti. Güncel tezi yeniden inceleyin.")
            db.execute("INSERT INTO advisor_note(thesis, advisor, revision, decision, note, saved) VALUES (?, ?, ?, ?, ?, ?)",
                       (key, advisor, revision, decision, note.strip(), now()))

    def advisor_feedback(self, owner, key):
        with self.connect() as db:
            self.owned(db, owner, key)
            grants = db.execute("SELECT advisor FROM advisor_access WHERE thesis = ? ORDER BY advisor", (key,)).fetchall()
            notes = db.execute("SELECT * FROM advisor_note WHERE thesis = ? ORDER BY id DESC", (key,)).fetchall()
            return grants, notes

    def advisor_approval(self, owner, key, note_id, candidate):
        from . import ethics

        if type(note_id) is not int or not 0 < note_id < 10**18:
            raise ValueError("Danışman kararı kimliği geçersiz.")
        with self.connect() as db:
            self.owned(db, owner, key)
            note = db.execute("""SELECT * FROM advisor_note WHERE thesis = ? AND id = ? AND decision = 'onay'""",
                              (key, note_id)).fetchone()
            if not note:
                raise Missing("Bu tez için danışman onayı bulunamadı.")
            data = self.revision(db, key, note["revision"])
        with unpack(data) as folder:
            path = folder / ethics.CANDIDATE
            if not candidate or not path.is_file() or archive.digest(path) != candidate:
                raise Conflict("Danışman kararı bu Word adayına ait değil.")
        return dict(note)

    def security_event(self, event):
        with self.connect(write=True) as db:
            db.execute("INSERT INTO security_event(event, saved) VALUES (?, ?)", (event, now()))
