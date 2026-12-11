import argparse
from pathlib import Path
import sys
import unittest

from . import archive as thesis


def parser():
    cli = argparse.ArgumentParser(description="ThesisCreator tez kataloğu ve Word iş akışı")
    cli.add_argument("--arsiv", type=Path, default=thesis.ARCHIVE, help="Özel çalışma arşivinin kökü")
    commands = cli.add_subparsers(dest="command", required=True)
    catalog = commands.add_parser("katalog", help="Tez künyelerini ve aşama özeti listele")
    catalog.add_argument("--seviye", choices=thesis.LEVELS)
    search = commands.add_parser("ara", help="Yakın konuları künyelerden bul")
    search.add_argument("baslik")
    search.add_argument("--etiket", action="append", default=[])
    search.add_argument("--bolum", default="")
    create = commands.add_parser("yeni", help="Yeni tez klasörü ve künyesi oluştur")
    create.add_argument("--seviye", choices=thesis.LEVELS, required=True)
    create.add_argument("--yil", type=int, required=True)
    create.add_argument("--baslik", required=True)
    create.add_argument("--bolum", required=True)
    create.add_argument("--kurum", default="")
    create.add_argument("--dil", default="")
    create.add_argument("--ozet", default="")
    create.add_argument("--etiket", action="append", default=[])
    create.add_argument("--benzer", action="append", default=[])
    create.add_argument("--gerekce", default="")
    create.add_argument("--yayinlanmis-veri", action="store_true",
                        help="Yayımlanmış oranlar için kanıta bağlı Word akışını kullan")
    for name, description in {
        "durum": "Onayları, değişen dosyaları ve sıradaki aşamayı göster",
        "onayla": "Öğrenci kararını ve onaylanan dosya sürümlerini kaydet",
        "gerial": "Seçilen ve sonraki aşamaları gerekçeyle yeniden aç",
        "aday": "Tez JSON girdisinden incelenecek Word dosyası oluştur",
        "aday-kontrol": "Word adayını kaynağıyla karşılaştır ve farkları bildir",
        "kanit-kontrol": "Yayımlanmış veri girdilerini onaydan önce denetle",
        "teslim": "Onaylanan adayın aynısını çıktı klasörüne kopyala",
    }.items():
        stage = commands.add_parser(name, help=description)
        stage.add_argument("tez_yolu")
        if name in {"onayla", "gerial"}:
            stage.add_argument("asama", choices=thesis.GATES)
        if name == "onayla":
            stage.add_argument("--kisi", required=True)
            stage.add_argument("--tarih", required=True)
        if name == "gerial":
            stage.add_argument("--gerekce", required=True)
        if name == "aday":
            stage.add_argument("--yenile", action="store_true", help="Onaylanmamış mevcut adayı değiştir")
    sample = commands.add_parser("sablon", help="Düzenlenebilir Word şablonunu üret")
    sample.add_argument("docx", type=Path)
    check = commands.add_parser("check", help="Çalışma alanı testlerini çalıştır")
    check.add_argument("--hizli", action="store_true")
    from .ethics_cli import register

    register(commands)
    return cli


def build_candidate(path, replace, root=None):
    from .word import build_word

    with thesis.archive_lock(thesis.ARCHIVE if root is None else root):
        state = thesis.state_at(path)
        thesis.require_unchanged(path, state)
        if thesis.next_gate(state) != "inceleme":
            raise thesis.ThesisError("Aday için kanıt onaylanmış olmalı, inceleme onayı açık olmalıdır.")
        output = path / "tez-aday.docx"
        if output.exists() and not replace:
            raise thesis.ThesisError("Aday zaten var. Düzenlemeleri koruyun veya açıkça --yenile kullanın.")
        data = thesis.read_json(path / "tez.json")
        profile = thesis.read_json(path / "bicim.json")
        if thesis.uses_published_evidence(path):
            from .published import compose, read_evidence

            data, warnings = compose(data, read_evidence(path))
            for warning in warnings:
                print(f"UYARI | {warning}")
        build_word(data, profile, output, path)
    print(output)


def show(entry, prefix=""):
    state = thesis.state_at(entry.path)
    stage = thesis.next_gate(state)
    print(f"{prefix}{entry.key} | {entry.meta['baslik']} | {entry.meta['bolum']} | "
          f"{'sırada ' + stage if stage else 'teslim onayı var'}")
    summary = " | ".join(entry.meta.get(field, "") for field in ("kurum", "dil", "ozet")
                         if isinstance(entry.meta.get(field), str) and entry.meta[field])
    if summary:
        print(f"  {summary}")
    print(f"  {entry.path}")


def workspace_checks(fast):
    test_dir = thesis.ROOT / "tests"
    pattern = "test_archive.py" if fast else "test_*.py"
    suite = unittest.defaultTestLoader.discover(str(test_dir), pattern=pattern)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        print(f"KONTROL BAŞARILI ({'hızlı' if fast else 'tam'}, {result.testsRun} test)")
    return 0 if result.wasSuccessful() else 1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = parser().parse_args()
    root = args.arsiv.resolve()
    try:
        if args.command == "check":
            return workspace_checks(args.hizli)
        if args.command == "katalog":
            entries = [entry for entry in thesis.catalogue(root)
                       if not args.seviye or entry.meta["seviye"] == args.seviye]
            for entry in entries:
                show(entry)
            if not entries:
                print("Bu kapsamda kayıtlı tez bulunamadı.")
            return 0
        if args.command == "ara":
            matches = thesis.find_matches(args.baslik, args.etiket, args.bolum, root)
            for _, reason, entry in matches:
                show(entry, prefix=f"{reason} | ")
            if not matches:
                print("Künyelerde belirgin bir eşleşme bulunamadı.")
            return 0
        if args.command == "yeni":
            print(thesis.create_thesis(args.seviye, args.yil, args.baslik, args.bolum, args.etiket,
                                       args.benzer, args.gerekce, root=root, institution=args.kurum,
                                       language=args.dil, summary=args.ozet, published=args.yayinlanmis_veri))
            return 0
        if args.command == "sablon":
            from .word import build_word

            source = thesis.ROOT / "sablonlar"
            if args.docx.suffix.lower() != ".docx" or args.docx.exists():
                raise thesis.ThesisError("Mevcut olmayan bir .docx çıktı yolu girin.")
            build_word(thesis.read_json(source / "tez.json"), thesis.read_json(source / "bicim.json"),
                       args.docx, source)
            print(args.docx)
            return 0

        path = thesis.thesis_path(args.tez_yolu, root)
        from .ethics_cli import run

        outcome = run(args, path, root)
        if outcome is not None:
            return outcome
        if args.command == "kanit-kontrol":
            from .published import read_evidence

            if not thesis.uses_published_evidence(path):
                raise thesis.ThesisError("Bu denetim yayımlanmış veri akışı için kullanılabilir.")
            evidence = read_evidence(path)
            print(f"Ana yıllar {' / '.join(map(str, evidence.main))}")
            print(f"Ayrı bültenler {', '.join(map(str, evidence.separate)) or 'Yok'}")
            print(f"{len(evidence.indicators)} gösterge, {len(evidence.rates)} oran, "
                  f"{len(evidence.numerical_claims)} sayısal iddia. Girdi denetimi başarılı.")
        elif args.command == "durum":
            state = thesis.state_at(path)
            for item in state["onaylar"]:
                print(f"Onaylandı: {item['asama']} | {item['kisi']} | {item['tarih']}")
            change = thesis.first_changed(path, state)
            if change:
                gate, filename = change
                print(f"İlerleme durdu. '{gate}' aşamasını açın. Dosya değişti: {filename}")
            else:
                print(f"Sıradaki: {thesis.next_gate(state) or 'onaylar tamamlandı. teslim komutunu çalıştırın.'}")
        elif args.command == "onayla":
            thesis.approve(path, args.asama, args.kisi, args.tarih, root)
            print(f"Onay kaydedildi: {args.asama}")
        elif args.command == "gerial":
            thesis.reopen(path, args.asama, args.gerekce, root)
            print(f"Aşama yeniden açıldı: {args.asama}")
        elif args.command == "aday":
            build_candidate(path, args.yenile, root)
        elif args.command == "aday-kontrol":
            from .candidate import audit_candidate

            state = thesis.state_at(path)
            thesis.require_unchanged(path, {"onaylar": [
                approval for approval in state["onaylar"]
                if approval["asama"] in {"konu", "protokol", "kanit"}
            ]})
            checksum, findings, warnings = audit_candidate(path)
            print(f"Aday SHA-256 {checksum}")
            for warning in warnings:
                print(f"UYARI | {warning}")
            for finding in findings:
                print(f"FARK | {finding.message()}")
            if not findings:
                print("Word içeriği kaynak girdilerle eşleşiyor.")
            return int(bool(findings))
        elif args.command == "teslim":
            print(thesis.deliver(path, root))
    except (OSError, ValueError, ImportError) as error:
        print(f"İşlem tamamlanamadı: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
