"""A common academic report representation for Word, PDF and the workspace."""
from datetime import date
from io import BytesIO
from pathlib import Path

from . import ethics

LABELS = {
    "ogrenci": "Öğrenci", "yapay_zeka": "Yapay zekâ", "birlikte": "Birlikte",
    "yetkili_muafiyet": "Yetkili muafiyet", "yapilmadi": "Yapılmadı", "yapildi": "Yapıldı",
    "kullanilmadi": "Kullanılmadı", "kullanildi": "Kullanıldı",
    "acik": "Açık", "giderildi": "Giderildi", "kritik": "Kritik", "yuksek": "Yüksek",
    "orta": "Orta", "dusuk": "Düşük", "yapilamadi": "Yapılamadı", "onayli": "Onaylı",
    "sinirli": "Sınırlı", "son_okuma": "Son okuma", "yontem": "Yöntem",
    "tartisma": "Tartışma", "sonuc": "Sonuç", "uygulanmaz": "Uygulanmaz",
}


def label(key):
    return LABELS.get(key, key) if isinstance(key, str) else "İnceleme gerekli"


def event_summary(item):
    parts = [item.get("tarih", ""), label(item.get("tur")), label(item.get("asama")), item.get("bolum", "")]
    location = ", ".join(str(part) for part in parts if part)
    detail = " ".join(str(item.get(key, "")) for key in ("amac", "icerik", "degisiklik")).strip()
    model = ", ".join(str(item.get(key)) for key in ("model", "ajan") if item.get(key))
    if item.get("tur") == "ogrenci":
        model = ""
    file = str(item.get("dosya", ""))
    revision = str(item.get("sha256", ""))[:12]
    return f"{location}. {detail}" + (f" {model}." if model else "") + f" Eser {file}, sürüm {revision}."


def declaration_draft(result):
    ai = [item for item in result["katkilar"] if item.get("tur") in ("yapay_zeka", "birlikte")]
    if not ai:
        return "Bu çalışmanın mevcut işlem geçmişinde yapay zekâ katkısı kayıtlı değildir. Öğrenci beyanı henüz ayrıca doğrulanmalıdır."
    lines = ["Yapay zekâ kullanımı aşağıdaki kayıtlı işlemlerle sınırlıdır. Öğrenci metni ve kayıtların kapsamını kontrol eder."]
    for event in ai:
        lines.append(" / ".join(str(event.get(key, "")) for key in ("model", "ajan", "tarih", "bolum", "amac", "degisiklik")))
    return "\n".join(dict.fromkeys(lines))


def report_sections(result, on_date=None):
    title = result["tez"].get("baslik", "Tez")
    profile, research = result["kurum"], result["arastirma"]
    issues = sorted(result["bulgular"], key=lambda item: ethics.SEVERITIES.index(item.risk))
    return [
        ("Tez ve inceleme kapsamı", [
            title, f"Rapor tarihi {on_date or date.today().isoformat()}",
            f"Aday SHA-256 {result['aday'] or 'Henüz yok'}",
            "Kritik açık bulgu var veya teslim kanıtı eksik." if not result["hazir"]
            else "Bu denetimde açık kritik bulgu yok. Teslim kararı ayrıca kayda alınır.",
            "Resmî onaylar yetkili kurumlarca ayrıca verilir. İntihal ve bilimsel destek insan incelemesi gerektirir.",
        ]),
        ("Kaynak, iddia ve atıf", [
            f"Kanıt matrisinde {result['iddia_sayisi']} iddia ve adayda bağlı {result['atif_sayisi']} farklı atıf ibaresi.",
            *[f"{key} — {status}" for key, status in result["kaynaklar"].items()],
            f"Benzerlik taraması {label(result['benzerlik'].get('durum', 'bilinmiyor'))}",
            *([result["benzerlik"]["sonuc"]] if result["benzerlik"].get("durum") == "yapildi" else []),
        ]),
        ("Öğrenci katkısı ve yapay zekâ", [
            *[event_summary(item) for item in result["katkilar"]],
            f"Beyan durumu {label(result['beyan'].get('durum', 'bekliyor'))}",
            result["beyan"].get("metin") if result["beyan"].get("metin") else declaration_draft(result),
            f"Öğrenci son okuması {'kayıtlı' if result['son_okuma'].get('aday_sha256') == result['aday'] and result['aday'] else 'bekliyor'}",
            *[f"{label(row['asama']).capitalize()} onayı {row['tarih']}" for row in result["onaylar"]],
        ]),
        ("Araştırma, izinler ve kurum", [
            f'Veri durumu {research.get("veri_durumu", "bekliyor")}. Kaynak {research.get("kaynak") or "belirtilmedi"}. '
            f'Sürüm {research.get("surum") or "belirtilmedi"}.',
            f'Etik karar {label(research.get("etik_karar", "bekliyor"))}. Yetkili {research.get("yetkili") or "belirtilmedi"}.',
            f'Kurum {profile.get("universite") or "belirtilmedi"}. Kılavuz sürümü {profile.get("surum") or "belirtilmedi"}. '
            f'Yapay zekâ politikası {label(profile.get("yz_modu", "bilinmiyor"))}.',
            f'Danışman kararı {label(result["danisman"].get("durum", "bekliyor"))}.',
        ]),
        ("Bağımsız insan incelemesi", [
            result["inceleyen"] or "Kayıt bekleniyor. Bilimsel destek ve yetkili kararların gerçekliği insan incelemesi gerektirir.",
            *[f"{key} — {label(value['durum'])}. {value['kanit']}" for key, value in result["incelenenler"].items()],
            *[f"{key} — {value}" for key, value in result["bolum_incelemeleri"].items()],
            *[f"Gerçekleştirilemeyen kontrol — {key}" for key in result["yapilamayan"]],
        ]),
        ("Bulgular ve yapılacak işler", [
            *[f"{label(item.risk)}, {label(item.durum).lower()}, {item.alan}. {item.sorun} {item.onerilen}" for item in issues],
            *([] if issues else ["Bu sürümde kayıtlı bulgu yok."]),
        ]),
    ]


def export(result, format, *, declaration=False, on_date=None):
    title = "Yapay Zekâ Kullanım Beyanı Taslağı" if declaration else "Akademik Şeffaflık ve Etik Raporu"
    sections = ([("Öğrenci incelemesi", declaration_draft(result).splitlines())] if declaration
                else report_sections(result, on_date))
    stream = BytesIO()
    if format == "docx":
        from docx import Document
        from docx.shared import Cm, Pt, RGBColor
        from docx.oxml.ns import qn

        document = Document()
        document.core_properties.title = title
        document.core_properties.author = "ThesisCreator"
        section = document.sections[0]
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        for name, size in (("Normal", 12), ("Title", 19), ("Heading 1", 15)):
            style = document.styles[name]
            style.font.name, style.font.size = "Times New Roman", Pt(size)
            style.font.color.rgb = RGBColor(0, 0, 0)
            style.paragraph_format.space_after = Pt(6)
            for child in style.element.xpath("./w:pPr/w:pBdr"):
                child.getparent().remove(child)
            fonts = style.element.get_or_add_rPr().rFonts
            for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                fonts.attrib.pop(qn(f"w:{key}"), None)
        document.add_paragraph(title, "Title")
        for heading, rows in sections:
            document.add_heading(heading, 1)
            for row in rows:
                document.add_paragraph(clean(row))
        document.save(stream)
    elif format == "pdf":
        from html import escape
        import reportlab
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Paragraph, SimpleDocTemplate

        font_dir = Path(reportlab.__file__).parent / "fonts"
        for name, file in (("ThesisVera", "Vera.ttf"), ("ThesisVeraBold", "VeraBd.ttf")):
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, str(font_dir / file)))
        body = ParagraphStyle("Body", fontName="ThesisVera", fontSize=10, leading=15, spaceAfter=7)
        header = ParagraphStyle("Heading", parent=body, fontName="ThesisVeraBold", fontSize=13,
                                leading=18, spaceBefore=10, keepWithNext=True)
        main = ParagraphStyle("Title", parent=header, fontSize=18, leading=21)
        story = [Paragraph(escape(title), main)]
        for heading, rows in sections:
            story.append(Paragraph(escape(heading), header))
            story.extend(Paragraph(escape(clean(row)).replace("\n", "<br/>"), body) for row in rows)
        SimpleDocTemplate(stream, pagesize=A4, title=title, author="ThesisCreator").build(story)
    else:
        raise ValueError("Rapor biçimi Word veya PDF olmalıdır.")
    return stream.getvalue()


def clean(value):
    return "".join(c for c in str(value) if ord(c) >= 32 or c in "\n\t")
