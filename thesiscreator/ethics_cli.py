"""CLI adapters for academic reliability records."""
from dataclasses import asdict
import json
from pathlib import Path

from . import archive, ethics


def register(commands):
    options = {
        "etik-baslat": "Mevcut açık tez için akademik güvenilirlik akışını etkinleştir",
        "etik-kontrol": "Akademik riskleri ve etik inceleme bağını göster",
        "etik-rapor": "Etik raporunu Word veya PDF olarak dışa aktar",
        "yz-beyan": "Düzenlenebilir yapay zekâ kullanım beyanı taslağı üret",
        "katki": "Çalışma dosyasına bağlı katkı olayını kaydet",
        "etik-belge": "Kılavuz veya izin belgesini yerel dosyadan al ve metnini çıkar",
        "kaynak-kontrol": "Bir açık DOI'nin Crossref metadatasını doğrula",
    }
    for name, help_text in options.items():
        command = commands.add_parser(name, help=help_text)
        command.add_argument("tez_yolu")
        if name in ("etik-rapor", "yz-beyan"):
            command.add_argument("cikti", type=Path)
        if name == "katki":
            command.add_argument("olay", type=Path, help="Öğrenci veya ajan işleminin JSON kaydı")
        if name == "kaynak-kontrol":
            command.add_argument("kaynak_id")
            command.add_argument("--crossref-onay", action="store_true", required=True,
                                 help="Yalnız açık DOI'nin Crossref'e gönderilmesine izin ver")
        if name == "etik-belge":
            command.add_argument("belge", type=Path)
            command.add_argument("--tur", required=True, choices=("kilavuz", "izin", "danisman", "benzerlik", "veri"))


def run(args, folder, root):
    command = args.command
    if command == "etik-baslat":
        ethics.activate(folder, root)
        print("Akademik güvenilirlik akışı etkin.")
    elif command == "etik-kontrol":
        result = ethics.evaluate(folder)
        print(json.dumps(result, default=asdict, ensure_ascii=False, indent=2))
        return int(not result["hazir"])
    elif command == "katki":
        ethics.append_event(folder, archive.read_json(args.olay), root)
        print("Katkı ve dosya sürümü kaydedildi.")
    elif command == "etik-belge":
        from .intake import import_document

        print(json.dumps(import_document(folder, args.belge, args.tur, root), ensure_ascii=False, indent=2))
    elif command == "kaynak-kontrol":
        from .source_lookup import verify_doi

        result = verify_doi(folder, args.kaynak_id, root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(result["durum"] != "metadata_bulundu")
    elif command in ("etik-rapor", "yz-beyan"):
        from .ethics_report import export

        suffix = args.cikti.suffix.lower()
        if args.cikti.exists() or suffix not in (".docx", ".pdf") or (command == "yz-beyan" and suffix != ".docx"):
            raise ValueError("Yeni bir .docx yolu, etik raporu için isteğe bağlı .pdf yolu girin.")
        result = export(ethics.evaluate(folder), suffix[1:], declaration=command == "yz-beyan")
        with args.cikti.open("xb") as stream:
            stream.write(result)
        print(args.cikti)
    else:
        return None
    return 0
