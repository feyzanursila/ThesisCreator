from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .archive import ThesisError, atomic_target

ALIGNMENTS = {
    "sol": WD_ALIGN_PARAGRAPH.LEFT,
    "iki-yana": WD_ALIGN_PARAGRAPH.JUSTIFY,
    "orta": WD_ALIGN_PARAGRAPH.CENTER,
    "sag": WD_ALIGN_PARAGRAPH.RIGHT,
}


def child(element, name, **attributes):
    sub = OxmlElement(f"w:{name}")
    for attribute, value in attributes.items():
        sub.set(qn(f"w:{attribute}"), str(value))
    element.append(sub)
    return sub


def field(paragraph, command, cached=""):
    run = paragraph.add_run()
    child(run._r, "fldChar", fldCharType="begin", dirty="true")
    instruction = child(run._r, "instrText")
    instruction.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    instruction.text = f" {command} "
    child(run._r, "fldChar", fldCharType="separate")
    if cached:
        paragraph.add_run(cached)
    child(paragraph.add_run()._r, "fldChar", fldCharType="end")


def sty(document, name):
    if name not in document.styles:
        document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    return document.styles[name]


def apply_styles(document, profile):
    normal = document.styles["Normal"]
    size = profile["govde_pt"]
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3", "Caption",
                 "Footer", "TOC Heading", "TOC 1", "TOC 2", "TOC 3", "Kaynakça"):
        style = sty(document, name)
        style.font.name = profile["yazi_tipi"]
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.italic = False
        fonts = style.element.get_or_add_rPr().rFonts
        for attribute in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{attribute}"), None)
        child(style.element.get_or_add_rPr(), "lang", val=profile["dil"])
    p = normal.paragraph_format
    p.alignment = ALIGNMENTS[profile["govde_hizasi"]]
    p.space_after = Pt(profile["paragraf_sonrasi_pt"])
    p.line_spacing = profile["satir_araligi"]
    p.first_line_indent = Cm(profile["ilk_satir_cm"])
    p.widow_control = True
    for number, points in enumerate(profile["baslik_pt"], start=1):
        heading = document.styles[f"Heading {number}"]
        heading.font.size = Pt(points)
        heading.font.bold = True
        fmt = heading.paragraph_format
        fmt.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fmt.first_line_indent = Cm(0)
        fmt.space_before = Pt(12 if number > 1 else 0)
        fmt.space_after = Pt(8)
        fmt.keep_with_next = True
    title = document.styles["Title"]
    title.font.size = Pt(profile["baslik_pt"][0] + 4)
    title.font.bold = True
    title.paragraph_format.space_after = Pt(16)
    properties = title.element.get_or_add_pPr()
    for border in properties.findall(qn("w:pBdr")):
        properties.remove(border)
    for name in ("Title", "Caption", "Footer", "TOC Heading", "TOC 1", "TOC 2", "TOC 3"):
        sty(document, name).paragraph_format.first_line_indent = Cm(0)
    toc_heading = sty(document, "TOC Heading")
    toc_heading.font.bold = True
    toc_heading.font.size = Pt(profile["baslik_pt"][0])
    outline = toc_heading.element.get_or_add_pPr().find(qn("w:outlineLvl"))
    if outline is not None:
        outline.set(qn("w:val"), "9")
    sty(document, "Caption").paragraph_format.keep_with_next = True
    for number in range(1, 4):
        fmt = sty(document, f"TOC {number}").paragraph_format
        fmt.left_indent = Cm((number - 1) * 0.5)
        fmt.space_after = Pt(4)
    bibliography = document.styles["Kaynakça"]
    bibliography.base_style = normal
    bibliography.paragraph_format.left_indent = Cm(1.25)
    bibliography.paragraph_format.first_line_indent = Cm(-1.25)


def configure_page(section, profile, numbering=None):
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    for side, key in (("top", "ust"), ("bottom", "alt"), ("left", "sol"), ("right", "sag")):
        setattr(section, f"{side}_margin", Cm(profile["kenar_cm"][key]))
    section.footer_distance = Cm(1.25)
    section.footer.is_linked_to_previous = False
    for existing in section._sectPr.findall(qn("w:pgNumType")):
        section._sectPr.remove(existing)
    if numbering:
        page_numbers = OxmlElement("w:pgNumType")
        page_numbers.set(qn("w:fmt"), numbering)
        page_numbers.set(qn("w:start"), "1")
        section._sectPr.insert_element_before(page_numbers, "w:cols", "w:docGrid")
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field(footer, "PAGE", "1")


def cover(document, content, profile):
    def centered(text, style="Normal", gap=8):
        paragraph = document.add_paragraph(text, style)
        fmt = paragraph.paragraph_format
        fmt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt.first_line_indent = Cm(0)
        fmt.space_after = Pt(gap)
        return paragraph

    institution = centered(content["kurum"])
    institution.paragraph_format.space_before = Pt(44)
    centered(content["program"], gap=54)
    centered(content["baslik"], "Title", gap=24)
    centered(content["tez_turu"], gap=36)
    centered(content["yazar"], gap=20)
    if content.get("danisman"):
        centered(f"{profile['etiketler']['danisman']}\n{content['danisman']}", gap=50)
    centered(content["yer_yil"])


class ContentWriter:
    def __init__(self, document, folder, profile):
        self.document = document
        self.folder = folder.resolve()
        self.profile = profile

    def run(self, paragraph, value):
        if isinstance(value, str):
            return paragraph.add_run(value)
        run = paragraph.add_run(value["metin"])
        run.italic = value.get("italik", False)
        run.bold = value.get("kalin", False)
        if url := value.get("url"):
            hyperlink = OxmlElement("w:hyperlink")
            hyperlink.set(qn("r:id"), paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
            run.font.color.rgb = RGBColor.from_string("1F4E79")
            run.underline = True
            hyperlink.append(run._r)
            paragraph._p.append(hyperlink)
        return run

    def caption(self, label, sequence, title):
        paragraph = self.document.add_paragraph(style="Caption")
        paragraph.add_run(self.profile["etiketler"][label] + " ")
        field(paragraph, "SEQ " + sequence)
        paragraph.add_run("  " + title)
        return paragraph

    def table(self, block):
        columns, rows = block["sutunlar"], block["satirlar"]
        if not columns or any(len(row) != len(columns) for row in rows):
            raise ThesisError("Tablo satırları sütun başlıklarıyla aynı sayıda hücre içermelidir.")
        self.caption("tablo", "ThesisTable", block["baslik"])
        table = self.document.add_table(rows=1, cols=len(columns))
        table.style = "Table Grid"
        child(table.rows[0]._tr.get_or_add_trPr(), "tblHeader")
        for index, values in enumerate([columns, *rows]):
            row = table.rows[0] if index == 0 else table.add_row()
            for cell, value in zip(row.cells, values):
                paragraph = cell.paragraphs[0]
                fmt = paragraph.paragraph_format
                fmt.first_line_indent = Cm(0)
                fmt.alignment = WD_ALIGN_PARAGRAPH.LEFT
                fmt.space_before = Pt(3)
                fmt.space_after = Pt(3)
                fmt.line_spacing = 1.15
                if block.get("not") and index == len(rows):
                    fmt.keep_with_next = True
                run = self.run(paragraph, value)
                run.bold = index == 0
                run.font.size = Pt(max(9, self.profile["govde_pt"] - 1))
        self.note(block)

    def note(self, block):
        if fragments := block.get("not"):
            note = self.document.add_paragraph()
            note.paragraph_format.first_line_indent = Cm(0)
            note.paragraph_format.keep_together = True
            for fragment in fragments:
                self.run(note, fragment)

    def figure(self, block):
        if "png" in block:
            image = BytesIO(block["png"])
        else:
            path = (self.folder / block["dosya"]).resolve()
            if not path.is_relative_to(self.folder) or not path.is_file():
                raise ThesisError("Şekil dosyası tez klasöründeki yerel bir dosya olmalıdır.")
            image = str(path)
        available = 21 - self.profile["kenar_cm"]["sol"] - self.profile["kenar_cm"]["sag"]
        width = block.get("genislik_cm", min(15 if "png" in block else 12, available))
        if not 0 < width <= available:
            raise ThesisError("Şekil genişliği sayfanın metin alanına sığmalıdır.")
        alt = block["alternatif_metin"]
        if not isinstance(alt, str) or not alt.strip():
            raise ThesisError("Şekil için alternatif metin yazın.")
        p = self.document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.keep_with_next = True
        if "png" in block:
            p.paragraph_format.space_before = Pt(6)
        picture = p.add_run().add_picture(image, width=Cm(width))
        picture._inline.docPr.set("descr", alt)
        caption = self.caption("sekil", "ThesisFigure", block["baslik"])
        caption.paragraph_format.keep_with_next = bool(block.get("not"))
        self.note(block)

    def section(self, item, new_page):
        heading = self.document.add_heading(item["baslik"], level=1)
        heading.paragraph_format.page_break_before = new_page
        for block in item["bloklar"]:
            kind = block["tur"]
            if kind in {"paragraf", "kaynak"}:
                p = self.document.add_paragraph(style="Kaynakça" if kind == "kaynak" else "Normal")
                if "metin" in block:
                    p.add_run(block["metin"])
                else:
                    for fragment in block["parcalar"]:
                        self.run(p, fragment)
            elif kind == "altbaslik" and block.get("duzey") in {2, 3}:
                heading = self.document.add_heading(block["metin"], block["duzey"])
                if block.get("yeni_sayfa"):
                    heading.paragraph_format.page_break_before = True
            elif kind == "tablo":
                self.table(block)
            elif kind == "sekil":
                self.figure(block)
            else:
                raise ThesisError(f"Desteklenmeyen blok veya başlık düzeyi: {kind}")


def build_document(data, profile, folder):
    try:
        if len(profile["baslik_pt"]) != 3 or not data["bolumler"]:
            raise ThesisError("Üç başlık boyutu ve en az bir ana bölüm tanımlayın.")
        if not all(0.5 <= profile["kenar_cm"][key] <= 8 for key in ("ust", "alt", "sol", "sag")):
            raise ThesisError("Kenar boşluklarını santimetre olarak 0,5 ile 8 arasında girin.")
        document = Document()
        document.core_properties.title = data["kapak"]["baslik"]
        document.core_properties.author = data["kapak"]["yazar"]
        document.core_properties.subject = data["kapak"]["program"]
        apply_styles(document, profile)
        configure_page(document.sections[0], profile)
        cover(document, data["kapak"], profile)
        front = document.add_section()
        configure_page(front, profile, profile["on_sayfa_numarasi"])
        writer = ContentWriter(document, folder, profile)
        for index, item in enumerate(data["on_bolumler"]):
            writer.section(item, new_page=index > 0)
        toc = document.add_paragraph(profile["etiketler"]["icindekiler"], "TOC Heading")
        toc.paragraph_format.page_break_before = bool(data["on_bolumler"])
        field(document.add_paragraph(), r'TOC \o "1-3" \h \z \u', "Word alanlarını güncelleyin.")
        body = document.add_section()
        configure_page(body, profile, "decimal")
        for index, item in enumerate(data["bolumler"]):
            writer.section(item, new_page=index > 0 and profile["ana_bolum_yeni_sayfa"])
        settings = document.settings.element
        update = settings.find(qn("w:updateFields"))
        if update is None:
            update = OxmlElement("w:updateFields")
            settings.insert_element_before(update, "w:compat", "w:rsids", "w:themeFontLang")
        update.set(qn("w:val"), "true")
        return document
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        if isinstance(error, ThesisError):
            raise
        raise ThesisError(f"Word girdisini ve biçim profilini kontrol edin: {error}") from error


def build_word(data, profile, destination, folder):
    document = build_document(data, profile, folder)
    with atomic_target(destination) as temp:
        document.save(temp)
