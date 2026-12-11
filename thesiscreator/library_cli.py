"""Operator commands for the single-server installation."""

import argparse
from getpass import getpass
import json
from os.path import normcase
from pathlib import Path
import shutil
import sqlite3
from urllib.parse import urlsplit

from . import archive
from .library import Conflict, Library, Missing, inventory, pack, summary, unpack
from .web import Web


def plan(root, owner):
    root = root.resolve(strict=True)
    theses, issues = {}, {}
    for level in archive.LEVELS:
        for year in sorted((root / level).glob("[0-9][0-9][0-9][0-9]")):
            if not year.is_dir():
                continue
            for folder in sorted(year.iterdir()):
                if not folder.is_dir() or folder.name.startswith("."):
                    continue
                key = folder.relative_to(root).as_posix()
                try:
                    if any(path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 1024
                           for path in (root / level, year, folder)):
                        raise ValueError("Bağlantı içeren tez yolu.")
                    files = inventory(folder)
                    meta, _, _, _ = summary(folder)
                    if (meta.get("seviye"), meta.get("yil"), meta.get("kimlik")) != (level, int(year.name), folder.name):
                        raise ValueError("Künye ve klasör uyuşmuyor.")
                    theses[key] = files
                except (OSError, ValueError) as error:
                    issues[key] = str(error)
    return {"root": str(root), "owner": owner, "theses": theses, "issues": issues}


def migrate(library, manifest):
    root = Path(manifest["root"])
    owner = manifest["owner"]
    current = plan(root, owner)
    if current != manifest:
        raise Conflict("Kaynak veya envanter değişmiş. Aktarım planını yeniden oluşturun.")
    results = {}
    for key, files in manifest["theses"].items():
        try:
            origin = normcase(str(root.resolve() / key))
            results[key] = library.create(owner, root / key, origin, files)
        except (OSError, ValueError, sqlite3.Error) as error:
            results[key] = {"hata": str(error)}
    return {"aktarım": results, "kaynak_sorunları": manifest["issues"]}


def application(args, library):
    origin = urlsplit(args.origin)
    if not origin.hostname or origin.username or origin.path or origin.query or origin.fragment:
        raise ValueError("Kökeni şema ve ana makineyle girin. Sonda eğik çizgi kullanmayın.")
    if origin.scheme != "https" and not (args.local and origin.scheme == "http"
                                         and origin.hostname in {"localhost", "127.0.0.1"}):
        raise ValueError("Ağ üzerinden kullanım için HTTPS kökeni gerekli.")
    return Web(library, args.origin, args.soffice, secure=not args.local)


def main():
    cli = argparse.ArgumentParser(description="ThesisCreator Tezlerim sunucu yönetimi")
    cli.add_argument("--db", required=True, type=Path)
    commands = cli.add_subparsers(dest="command", required=True)
    user = commands.add_parser("hesap")
    user.add_argument("owner")
    preview = commands.add_parser("aktarim-planla")
    preview.add_argument("owner")
    preview.add_argument("root", type=Path)
    preview.add_argument("manifest", type=Path)
    apply = commands.add_parser("aktar")
    apply.add_argument("manifest", type=Path)
    for command in ("cikar", "isle"):
        operation = commands.add_parser(command)
        operation.add_argument("owner")
        operation.add_argument("key")
        operation.add_argument("folder", type=Path)
        if command == "isle":
            operation.add_argument("base", type=int)
    backup = commands.add_parser("yedekle")
    backup.add_argument("target", type=Path)
    server = commands.add_parser("sun")
    server.add_argument("--origin", required=True)
    server.add_argument("--local", action="store_true")
    server.add_argument("--port", type=int, default=8080)
    server.add_argument("--soffice")
    args = cli.parse_args()
    try:
        if args.command == "aktarim-planla":
            value = plan(args.root, args.owner)
            with args.manifest.open("x", encoding="utf-8") as stream:
                json.dump(value, stream, ensure_ascii=False, indent=2)
            print(f"{len(value['theses'])} tez, {len(value['issues'])} sorun.")
            return 0
        library = Library(args.db)
        if args.command == "hesap":
            password = getpass("Parola: ")
            if getpass("Parola tekrar: ") != password:
                raise ValueError("Parolalar uyuşmuyor.")
            library.add_user(args.owner, password)
        elif args.command == "aktar":
            result = migrate(library, json.loads(args.manifest.read_text(encoding="utf-8")))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return int(bool(result["kaynak_sorunları"] or any(isinstance(v, dict) for v in result["aktarım"].values())))
        elif args.command == "cikar":
            row, data = library.read(args.owner, args.key)
            with unpack(data) as folder:
                meta, _, _, _ = summary(folder)
                target = args.folder / meta["seviye"] / str(meta["yil"]) / meta["kimlik"]
                shutil.copytree(folder, target)
            print(f"Tez yolu: {target.resolve()}")
            print(f"Taban sürüm: {row['head']}")
        elif args.command == "isle":
            row, previous = library.read(args.owner, args.key)
            with unpack(previous) as folder:
                old_meta, _, _, _ = summary(folder)
            meta, _, _, _ = summary(args.folder)
            if any(meta[key] != old_meta[key] for key in ("kimlik", "seviye", "yil")):
                raise ValueError("Tezin künye kimliği değiştirilemez.")
            content, _ = pack(args.folder)
            print(f"Sürüm: {library.save(args.owner, args.key, args.base, content)}")
        elif args.command == "yedekle":
            args.target.touch(exist_ok=False)
            with library.connect() as source:
                target = sqlite3.connect(args.target)
                try:
                    source.backup(target)
                    if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise ValueError("Yedek bütünlük denetimini geçemedi.")
                finally:
                    target.close()
        elif args.command == "sun":
            app = application(args, library)
            if args.local:
                from wsgiref.simple_server import make_server
                with make_server("127.0.0.1", args.port, app) as http:
                    http.serve_forever()
            else:
                try:
                    from waitress import serve
                except ImportError as error:
                    raise ValueError("Sunucu bağımlılığını requirements-web.txt üzerinden kurun.") from error
                serve(app, host="127.0.0.1", port=args.port, max_request_body_size=2 * 1024 * 1024)
        return 0
    except (Missing, OSError, ValueError, sqlite3.Error) as error:
        cli.exit(1, f"Hata: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
