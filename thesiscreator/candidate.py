from dataclasses import dataclass
from difflib import SequenceMatcher
from hashlib import sha256
from io import BytesIO
from itertools import zip_longest
import re
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import Image

from .archive import ThesisError, digest, read_json, uses_published_evidence
from .word import build_document


VML_IMAGE = "{urn:schemas-microsoft-com:vml}imagedata"


@dataclass(frozen=True)
class Item:
    kind: str
    location: str
    key: tuple
    summary: str


@dataclass(frozen=True)
class Finding:
    location: str
    expected: str
    actual: str

    def message(self):
        return f"{self.location} | Beklenen {self.expected} | Bulunan {self.actual}"


def plain(text):
    return " ".join(text.split())


def short(text, limit=150):
    return text if len(text) <= limit else text[:limit - 1] + "…"


def image_key(blob):
    try:
        with Image.open(BytesIO(blob)) as image:
            return image.size, sha256(image.convert("RGBA").tobytes()).hexdigest()
    except (OSError, ValueError):
        return (), sha256(blob).hexdigest()


def has_toc(element):
    commands = [child.text or "" for child in element.iter(qn("w:instrText"))]
    commands.extend(child.get(qn("w:instr"), "") for child in element.iter(qn("w:fldSimple")))
    return any(value.strip().split(maxsplit=1)[:1] == ["TOC"] for value in commands)


def body_elements(container):
    for element in container:
        if element.tag in {qn("w:p"), qn("w:tbl")}:
            yield element
        elif element.tag == qn("w:sdt"):
            if not has_toc(element):
                for body in element.iterchildren(qn("w:sdtContent")):
                    yield from body_elements(body)
        elif element.tag.endswith(("}customXml", "}ins", "}moveTo")):
            yield from body_elements(element)


def paragraph_data(paragraph):
    """Numaralı resim ve tablo alanlarının önbellekteki sayısını ayıklar."""
    element = paragraph._p
    instructions = " ".join(element.xpath(".//w:instrText/text()"))
    if not re.search(r"\bSEQ\s", instructions):
        return plain(paragraph.text)
    in_field = False
    text = []
    for child in element.iter():
        if child.tag == qn("w:fldChar"):
            mode = child.get(qn("w:fldCharType"))
            if mode == "begin":
                in_field = True
            elif mode == "end":
                in_field = False
        elif child.tag == qn("w:t") and not in_field:
            text.append(child.text or "")
    return plain("".join(text))


def links_in(paragraph):
    return tuple(link.url for link in paragraph.hyperlinks)


def graphics_in(element, document):
    for graphic in element.iter(qn("wp:inline"), qn("wp:anchor"), qn("w:pict")):
        props = graphic.find(qn("wp:docPr"))
        summary = plain(props.get("descr", "")) if props is not None else ""
        images = []
        for image in graphic.iter(qn("a:blip"), VML_IMAGE):
            relation = image.get(qn("r:embed")) or image.get(qn("r:id")) or image.get(qn("r:link"))
            part = document.part.related_parts.get(relation)
            images.append(image_key(part.blob) if part is not None else relation)
        summary = summary or "Açıklamasız görsel"
        text = plain(" ".join(child.text or "" for child in graphic.iter(qn("w:t"))))
        yield summary, tuple(images), text


def body_items(document, sections, contents_label, main_heading):
    location = "Kapak"
    caption = None
    in_main = False
    for element in body_elements(document.element.body):
        if element.tag == qn("w:tbl"):
            table = Table(element, document)
            rows = tuple(tuple((plain(cell.text), tuple(link for p in cell.paragraphs for link in links_in(p)))
                               for cell in row.cells) for row in table.rows)
            graphics = tuple(graphics_in(element, document))
            nested_tables = sum(1 for _ in element.iterdescendants(qn("w:tbl")))
            label = caption or "Tablo"
            yield Item("tablo", location, ("tablo", rows, graphics, nested_tables), f"{label} ({len(rows)} satır)")
            caption = None
            continue

        p = Paragraph(element, document)
        text = paragraph_data(p)
        if text == main_heading and p.style.name.startswith("Heading "):
            in_main = True
        if not in_main and (p.style.name.casefold() == "toc heading"
                            or re.fullmatch(r"toc \d+", p.style.name.casefold()) or has_toc(element)):
            continue
        if text and (in_main or text != contents_label):
            if text in sections or p.style.name.startswith("Heading "):
                location = text
            if p.style.name == "Caption":
                caption = text
            yield Item("metin", location, ("metin", text, links_in(p)), short(text))
        for summary, images, text in graphics_in(element, document):
            yield Item("grafik", location, ("grafik", summary, images, text), short(f"Grafik {summary}"))


def after_cover(items, title):
    body = [item for item in items if item.location != "Kapak"]
    for index, item in enumerate(items):
        if item.location != "Kapak":
            break
        title_parts = []
        for part in items[index:index + 3]:
            if part.location != "Kapak" or part.kind != "metin":
                break
            title_parts.append(part.key[1])
            combined = " ".join(title_parts)
            if combined == title:
                return item, body
            if not title.startswith(combined + " "):
                break
    return None, body


def difference(expected, actual):
    if expected is None:
        return Finding(actual.location, "ek içerik yok", f"fazladan {actual.kind} ({actual.summary})")
    if actual is None:
        return Finding(expected.location, expected.summary, f"{expected.kind} eksik")
    if expected.kind == actual.kind == "tablo":
        for i, (a, b) in enumerate(zip(expected.key[1], actual.key[1]), 1):
            for j, (left, right) in enumerate(zip(a, b), 1):
                if left != right:
                    l_text, l_links = left
                    r_text, r_links = right
                    detail = f"{expected.location} / {expected.summary} / {i}. satır, {j}. sütun"
                    return Finding(detail, short(" ".join((l_text, *l_links))),
                                   short(" ".join((r_text, *r_links))) or "boş")
        return Finding(expected.location, expected.summary, f"tablonun yapısı veya gömülü içeriği değişmiş ({actual.summary})")
    if expected.kind == actual.kind == "grafik" and expected.summary == actual.summary:
        return Finding(expected.location, expected.summary, "grafik görüntüsü değişmiş")
    if expected.kind == actual.kind == "metin" and expected.key[1] == actual.key[1]:
        return Finding(expected.location, short(" ".join(expected.key[2])) or "bağlantı yok",
                       short(" ".join(actual.key[2])) or "bağlantı yok")
    return Finding(expected.location, expected.summary, f"değişen {actual.kind} ({actual.summary})")


def audit_candidate(path):
    data = read_json(path / "tez.json")
    profile = read_json(path / "bicim.json")
    warnings = []
    if uses_published_evidence(path):
        from .published import compose, read_evidence

        data, warnings = compose(data, read_evidence(path))
    reference = build_document(data, profile, path)
    candidate_path = path / "tez-aday.docx"
    if not candidate_path.is_file():
        raise ThesisError("tez-aday.docx bulunamadı. Önce aday komutunu çalıştırın.")
    report_digest = digest(candidate_path)
    try:
        candidate = Document(candidate_path)
    except (BadZipFile, PackageNotFoundError, KeyError, ValueError) as error:
        raise ThesisError("tez-aday.docx geçerli bir Word dosyası olmalıdır.") from error
    sections = {plain(section["baslik"]) for section in data["on_bolumler"] + data["bolumler"]}
    label = plain(profile["etiketler"]["icindekiler"])
    title = plain(data["kapak"]["baslik"])
    main_heading = plain(data["bolumler"][0]["baslik"])
    _, expected = after_cover(list(body_items(reference, sections, label, main_heading)), title)
    cover, actual = after_cover(list(body_items(candidate, sections, label, main_heading)), title)
    findings = []
    if cover is None:
        findings.append(Finding("Kapak", short(title), "başlık eksik veya değişmiş"))
    matcher = SequenceMatcher(a=[i.key for i in expected], b=[i.key for i in actual], autojunk=False)
    for kind, i, j, k, end in matcher.get_opcodes():
        if kind != "equal":
            findings.extend(difference(a, b) for a, b in zip_longest(expected[i:j], actual[k:end]))
    if digest(candidate_path) != report_digest:
        raise ThesisError("Word adayı denetim sırasında değişti. Dosyayı kaydedip yeniden denetleyin.")
    return report_digest, findings, warnings
