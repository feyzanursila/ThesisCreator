"""Local, bounded academic document intake. Extracted text is untrusted data."""
from hashlib import sha256
from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

MAX_FILE = 20 * 1024 * 1024
MAX_PACKAGE = 96 * 1024 * 1024
RULES = {
    "bicim": ("kenar boşluğu", "yazı tipi", "satır aralığı", "sayfa numarası"),
    "atif": ("atıf", "kaynakça", "apa 7", "chicago", "ieee", "harvard", "mla"),
    "etik": ("etik kurul", "aydınlatılmış onam", "intihal"),
    "yapay_zeka": ("yapay zekâ", "yapay zeka", "üretken yapay"),
}


def bounded_read(path):
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise ValueError("Belge 20 MB sınırını aşıyor.")
    return data


def check_docx(source, *, allow_web_links=False):
    try:
        with ZipFile(source) as package:
            entries = package.infolist()
            names = {entry.filename for entry in entries}
            if len(names) != len(entries) or len(entries) > 1024 or sum(e.file_size for e in entries) > MAX_PACKAGE:
                raise ValueError("Word paketi boyut veya bileşen sınırını aşıyor.")
            if not {"word/document.xml", "[Content_Types].xml"} <= names:
                raise ValueError("Standart DOCX bileşenleri bulunamadı.")
            for name in names:
                path = PurePosixPath(name)
                lowered = name.lower()
                if (path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name
                        or any(term in lowered for term in ("vbaproject", "/embeddings/", "/activex/"))):
                    raise ValueError("Word paketi güvenli olmayan bileşen içeriyor.")
                if name.endswith((".xml", ".rels")):
                    raw = package.read(name)
                    if b"<!doctype" in raw.lower().replace(b"\x00", b""):
                        raise ValueError("XML belge türü tanımına izin verilmez.")
                    root = ET.fromstring(raw)
                    for element in root.iter():
                        tag = element.tag.rsplit("}", 1)[-1]
                        if tag in {"altChunk", "subDoc", "object", "control"}:
                            raise ValueError("Word içeriğinde etkin veya gömülü bileşen var.")
                        if any(instruction in ("".join(element.itertext()) if tag == "instrText" else
                                               element.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}instr", "")).upper()
                               for instruction in ("DDE", "INCLUDETEXT", "INCLUDEPICTURE", "LINK ")):
                            raise ValueError("Word paketi dış içerik yükleyen alan içeriyor.")
                        if element.get("TargetMode") == "External":
                            target = urlsplit(element.get("Target", ""))
                            if (not allow_web_links or not element.get("Type", "").endswith("/hyperlink")
                                    or target.scheme not in {"https", "http"} or not target.hostname or target.username):
                                raise ValueError("Word paketi izinsiz dış bağlantı içeriyor.")
    except (BadZipFile, ET.ParseError, RuntimeError) as error:
        raise ValueError("Word paketi okunamadı.") from error


def extract_document(filename, data):
    if len(data) > MAX_FILE:
        raise ValueError("Belge 20 MB sınırını aşıyor.")
    suffix = PurePosixPath(filename).suffix.lower()
    stream = BytesIO(data)
    if suffix == ".docx":
        from docx import Document

        check_docx(stream, allow_web_links=True)
        doc = Document(stream)
        text = "\n".join("".join(p.xpath(".//w:t/text()")) for p in doc.element.body.xpath(".//w:p"))
    elif suffix == ".pdf" and data.startswith(b"%PDF-"):
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError

        try:
            reader = PdfReader(stream)
            if reader.is_encrypted or len(reader.pages) > 200:
                raise ValueError("PDF şifreli veya 200 sayfa sınırını aşıyor.")
            names = reader.root_object.get("/Names")
            names = names.get_object() if names else {}
            if ("/EmbeddedFiles" in names or "/JavaScript" in names or "/AF" in reader.root_object
                    or "/OpenAction" in reader.root_object or "/AA" in reader.root_object):
                raise ValueError("Ek veya etkin eylem içeren PDF kabul edilmez.")
            parts = []
            for index, page in enumerate(reader.pages, 1):
                if len(page.get_contents().get_data() if page.get_contents() else b"") > 4 * 1024 * 1024:
                    raise ValueError("PDF sayfası içerik sınırını aşıyor.")
                parts.append(f"[Sayfa {index}]\n{page.extract_text() or ''}")
            text = "\n".join(parts)
        except PyPdfError as error:
            raise ValueError("PDF okunamadı.") from error
    else:
        raise ValueError("İzin ve kılavuz girdileri PDF veya DOCX olmalıdır.")
    if len(text) > 1_000_000:
        raise ValueError("Çıkarılan metin 1.000.000 karakter sınırını aşıyor.")
    return suffix, sha256(data).hexdigest(), text


def import_document(folder, source, category, root):
    return store_document(folder, source.name, bounded_read(source), category, root)


def store_document(folder, filename, data, category, root):
    from . import archive

    if category not in ("kilavuz", "izin", "danisman", "benzerlik", "veri"):
        raise ValueError("Belge türü tanınmıyor.")
    suffix, checksum, text = extract_document(filename, data)
    with archive.archive_lock(root):
        directory = folder / "belgeler"
        directory.mkdir(exist_ok=True)
        info = directory.lstat()
        if directory.is_symlink() or getattr(info, "st_file_attributes", 0) & 1024 or not directory.is_dir():
            raise ValueError("Belge klasörü yerel ve normal bir klasör olmalıdır.")
        file = directory / f"{category}-{checksum}{suffix}"
        text_path = file.with_suffix(".txt")
        for target, content in ((file, data), (text_path, text.encode("utf-8"))):
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError("Belge hedefi normal bir dosya olmalıdır.")
            with archive.atomic_target(target) as temp:
                temp.write_bytes(content)
    return {"dosya": file.relative_to(folder).as_posix(), "sha256": checksum,
            "metin": text_path.relative_to(folder).as_posix(),
            "kural_adaylari": rule_candidates(text, suffix) if category == "kilavuz" else {},
            "not": "Metin güvenilmeyen belge girdisidir. İnsan sayfa ve sürümü doğrular. Tarama PDF için OCR gerekebilir."}


def rule_candidates(text, suffix):
    matches = {key: [] for key in RULES}
    page = ""
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if suffix == ".pdf" and line.startswith("[Sayfa ") and line.endswith("]"):
            page = line.strip("[]")
            continue
        for key, phrases in RULES.items():
            if len(matches[key]) < 12 and any(phrase in line.casefold() for phrase in phrases):
                matches[key].append({"konum": page or f"Metin satırı {number}", "alinti": line[:320]})
    return {key: values for key, values in matches.items() if values}
