"""Evidence-backed academic checks shared by the CLI, web view and delivery."""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from urllib.parse import urlsplit

from . import archive

FILES = ("guvenilirlik.json", "katki-gecmisi.json", "etik-inceleme.json")
MARKER = "guvenilirlik-zorunlu.json"
STYLES = {"APA 7", "IEEE", "MLA", "Chicago", "Harvard", "Kurum"}
CHECKS = ("icerik", "atif", "veri", "katki", "beyan", "kurum", "izinler", "telif", "benzerlik", "gizlilik")
MILESTONES = ("konu", "problem", "soru", "hipotez", "yontem", "veri", "yorum", "tartisma", "sonuc", "son_okuma")
EVENT_FILES = ("kapsam.md", "protokol.md", "arama-gunlugu.md", "kaynaklar.tsv", "analiz.md", "tez.json", "tez-aday.docx")
SEVERITIES = ("kritik", "yuksek", "orta", "dusuk")
CANDIDATE = "tez-aday.docx"
HEX = re.compile(r"[a-f0-9]{64}")
DOI = re.compile(r"10\.\d{4,9}/[^\s?#]+", re.I)
POSSIBLE_CITATION = re.compile(r"\[\d+(?:\s*[,–-]\s*\d+)*\]|\([^()]{1,80},\s*(?:19|20)\d\d[a-z]?[^()]*\)")


@dataclass(frozen=True)
class Finding:
    risk: str
    alan: str
    sorun: str
    onerilen: str
    durum: str = "acik"
    kanit: str = ""


def enabled(path):
    return (archive.read_json(path / "KUNYE.json").get("akademik_guvenilirlik") == 1
            or (path / MARKER).is_file())


def object_at(data, key):
    value = data.get(key)
    return value if isinstance(value, dict) else {}


def present(data, *keys):
    return all(isinstance(data.get(key), str) and data[key].strip() for key in keys)


def dated(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (ValueError, TypeError):
        return False


def secure_path(folder, name):
    if not isinstance(name, str) or not name or any(c in name for c in "\\:\0"):
        raise ValueError("Tez içindeki göreli dosya yolunu kullanın.")
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Dosya yolu tez klasörünün dışına çıkamaz.")
    target = folder
    for part in relative.parts:
        target = target / part
        try:
            info = target.lstat()
        except FileNotFoundError as error:
            raise ValueError("Kanıt dosyası bulunamadı.") from error
        if target.is_symlink() or getattr(info, "st_file_attributes", 0) & 1024:
            raise ValueError("Kanıt yolu bağlantı içeremez.")
    if not target.is_file():
        raise ValueError("Kanıt dosyası bulunamadı.")
    return target


def reference(folder, item):
    if not isinstance(item, dict) or not present(item, "dosya", "sha256", "konum"):
        return False
    try:
        return bool(HEX.fullmatch(item["sha256"])) and archive.digest(
            secure_path(folder, item["dosya"])
        ) == item["sha256"]
    except (OSError, ValueError):
        return False


def http_link(value):
    try:
        link = urlsplit(value)
        return link.scheme in {"https", "http"} and bool(link.hostname) and not link.username
    except (ValueError, TypeError, AttributeError):
        return False


def source_status(source, review):
    if review.get("yayin_durumu") == "geri_cekildi" or object_at(review, "otomatik").get("durum") == "geri_cekildi":
        return "geri çekilmiş"
    doi = review.get("doi", "")
    isbn = review.get("isbn", "")
    ids_valid = isinstance(doi, str) and (not doi or DOI.fullmatch(doi)) and isinstance(isbn, str) and (
        not isbn or valid_isbn(isbn)
    )
    if not ids_valid:
        return "doğrulanamamış"
    metadata = object_at(review, "otomatik")
    changes = metadata.get("guncellemeler", [])
    if (isinstance(changes, list) and any(
        isinstance(change, dict) and change.get("tur") in ("correction", "erratum", "corrigendum", "expression-of-concern")
        for change in changes
    ) and review.get("yayin_durumu") != "duzeltme_incelendi"):
        return "doğrulanamamış"
    if metadata.get("durum") == "metadata_bulundu" and any(
        archive.normalize(str(metadata[key])) != archive.normalize(source.get(column, ""))
        for key, column in (("baslik", "baslik"), ("yil", "yil"), ("yayin", "yayin"))
        if metadata.get(key)
    ):
        return "doğrulanamamış"
    if (present(source, "yazar", "yil", "baslik", "yayin", "doi_veya_url")
            and re.fullmatch(r"\d{4}", source["yil"])
            and (DOI.fullmatch(source["doi_veya_url"]) or http_link(source["doi_veya_url"]))
            and present(review, "inceleyen", "akademik_nitelik")
            and http_link(review.get("kayit_url")) and dated(review.get("tarih"))
            and review.get("kimlik") == "eslesiyor" and review.get("erisim") in ("tam_metin", "ozet")
            and review.get("yayin_durumu") in ("guncel", "duzeltme_incelendi")):
        return "doğrulanmış" if review["erisim"] == "tam_metin" else "kısmen doğrulanmış"
    return "doğrulanamamış"


def valid_isbn(value):
    digits = value.replace("-", "").replace(" ", "").upper()
    if re.fullmatch(r"\d{9}[\dX]", digits):
        return sum((10 - i) * (10 if digit == "X" else int(digit))
                   for i, digit in enumerate(digits)) % 11 == 0
    if re.fullmatch(r"\d{13}", digits):
        return sum(int(digit) * (1 if i % 2 == 0 else 3)
                   for i, digit in enumerate(digits)) % 10 == 0
    return False


def dossier_binding(folder):
    names = [CANDIDATE, *FILES[:2], "kaynaklar.tsv", "iddia-kanit.tsv", "tez.json", "bicim.json",
             "protokol.md", "kapsam.md", "analiz.md", "KUNYE.json", "arama-gunlugu.md",
             "kanit.json", "inceleme.md", "inceleme.json", "dogrulama.md", "dogrulama.json"]
    return sha256(json.dumps({name: archive.digest(folder / name) if (folder / name).is_file() else None
                              for name in names}, sort_keys=True).encode()).hexdigest()


def load_history(folder):
    file = folder / FILES[1]
    return archive.read_json(file).get("olaylar", []) if file.exists() else []


def activate(folder, root):
    with archive.archive_lock(root):
        state = archive.state_at(folder)
        if enabled(folder):
            return
        if archive.next_gate(state) is None:
            raise ValueError("Önce teslim aşamasını gerekçesiyle yeniden açın.")
        for name in (FILES[0], FILES[2]):
            if not (folder / name).exists():
                shutil.copyfile(archive.ROOT / "sablonlar" / name, folder / name)
        if not (folder / FILES[1]).exists():
            archive.write_json(folder / FILES[1], {"olaylar": []})
        archive.write_json(folder / MARKER, {"surum": 1})


def append_event(folder, event, root):
    if (event.get("tur") not in ("ogrenci", "yapay_zeka", "birlikte")
            or event.get("asama") not in MILESTONES
            or not present(event, "kisi", "bolum", "amac", "icerik", "degisiklik")
            or not dated(event.get("tarih"))):
        raise ValueError("Katkı için tür, aşama, bölüm, amaç, içerik, değişiklik, kişi ve tarih gerekir.")
    if event["tur"] != "ogrenci" and not present(event, "model", "ajan"):
        raise ValueError("Yapay zekâ katkısında model ve ajan kaydı gerekir.")
    if event.get("dosya") not in EVENT_FILES:
        raise ValueError("Katkıyı bir çalışma dosyasına bağlayın.")
    with archive.archive_lock(root):
        saved = dict(event, sha256=archive.digest(secure_path(folder, event["dosya"])))
        history = load_history(folder)
        if not isinstance(history, list):
            raise ValueError("Katkı geçmişi bir olay listesi olmalı.")
        previous = next((item for item in reversed(history)
                         if isinstance(item, dict) and item.get("dosya") == saved["dosya"]), {})
        if any(isinstance(item, dict) and all(item.get(key) == value for key, value in saved.items())
               for item in history):
            return
        saved["onceki_sha256"] = previous.get("sha256", "")
        archive.write_json(folder / FILES[1], {"olaylar": [*history, saved]})


def policy_findings(profile, ai_events):
    mode = profile.get("yz_modu")
    allowed = profile.get("izinli_amaclar", [])
    allowed = allowed if isinstance(allowed, list) else []
    if mode not in ("izinli", "sinirli", "yasak"):
        return "Kurumun yapay zekâ politikası doğrulanmadı."
    if mode == "yasak" and ai_events:
        return "Kurum politikasıyla bağdaşmayan yapay zekâ katkısı kaydedilmiş."
    if mode == "sinirli" and any(event.get("amac") not in allowed for event in ai_events):
        return "Kayıtlı yapay zekâ amacı kurumun izin listesinde yok."
    return ""


def candidate_content(folder):
    from docx import Document
    from docx.opc.exceptions import PackageNotFoundError
    from docx.text.paragraph import Paragraph
    from zipfile import BadZipFile

    from .intake import check_docx

    candidate = folder / CANDIDATE
    check_docx(candidate, allow_web_links=True)
    try:
        doc = Document(candidate)
    except (BadZipFile, PackageNotFoundError, KeyError) as error:
        raise ValueError("Word adayı okunamadı.") from error
    headings, paragraphs = {}, []
    for element in doc.element.body.xpath(".//w:p"):
        paragraph = Paragraph(element, doc)
        style = paragraph.style.name.casefold()
        if re.fullmatch(r"toc \d+|toc heading", style):
            continue
        text = " ".join("".join(element.xpath(".//w:t/text()")).split())
        if style == "heading 1":
            headings[len(paragraphs)] = text
        paragraphs.append(text)
    return headings, paragraphs


def evaluate_research(folder, profile, research, meta, ai, issue):
    if (not present(profile, "universite", "fakulte", "bolum", "duzey", "tez_turu", "surum", "konum",
                    "etik_kural", "yz_politikasi", "bicim", "danisman_kosullari")
            or not (http_link(profile.get("kilavuz")) or reference(folder, profile.get("kilavuz")))
            or profile.get("atif_stili") not in tuple(STYLES) or type(profile.get("danisman_gerekli")) is not bool
            or profile.get("duzey") != meta.get("seviye") or profile.get("bolum") != meta.get("bolum")
            or (meta.get("kurum") and profile.get("universite") != meta.get("kurum"))):
        issue("Kurum", "Kurum profili veya sürüme bağlı kılavuz kanıtı eksik/uyumsuz.",
              "Kurum kuralını, birimi, kılavuz sürümünü ve ilgili sayfayı doğrula.")
    policy = policy_findings(profile, ai)
    if policy:
        issue("Kurum", policy, "Yetkili kurum politikasını doğrula ve ilgili içeriği uygun hâle getir.")

    flags = ("insan_katilimci", "kisisel_veri", "saglik_verisi")
    decision = research.get("etik_karar")
    if (any(type(research.get(key)) is not bool for key in flags)
            or decision not in ("onayli", "yetkili_muafiyet")
            or not present(research, "yetkili")
            or not reference(folder, research.get("karar_kaniti"))):
        issue("İzin", "Yetkili etik kararının ve kapsamının kanıtı eksik.",
              "Yetkili merci kararını yerel izin belgesi ve konumuyla bağla.")
    if research.get("insan_katilimci") and not present(research, "onam"):
        issue("İzin", "Katılımcı onam yöntemi kaydedilmemiş.", "Yetkili onam koşulunu ve uygulamasını açıkla.")
    if (research.get("kisisel_veri") or research.get("saglik_verisi")) and not present(
        research, "anonimlestirme", "isleme_amaci", "hukuki_dayanak", "saklama", "paylasim", "yurt_disi"
    ):
        issue("Gizlilik", "Kişisel veri işleme ve aktarım kaydı eksik.",
              "Anonimleştirme ve yetkili veri işleme kararını kayda al.")
    if (research.get("veri_durumu") not in ("gercek", "ikincil", "korpus", "uygulanmaz")
            or not present(research, "tur", "kaynak", "surum", "yeniden_uretim")):
        issue("Veri", "Gerçek, izlenebilir araştırma girdisi veya uygulanmama gerekçesi yok.",
              "Gerçek veri/korpus, sürüm ve tekrar adımlarını ekle. Sentetik örneği taslakta tut.")
    if research.get("veri_durumu") in ("gercek", "ikincil", "korpus") and not reference(
        folder, research.get("veri_kaniti")
    ):
        issue("Veri", "Veri sürümüne bağlı güvenli kanıt yok.", "Ham veri yerine gerekli en küçük kanıtı ilişkilendir.")
    if research.get("veri_durumu") == "gercek":
        activities = research.get("faaliyetler")
        if (not isinstance(activities, list) or not activities or any(
            not isinstance(item, dict) or not present(item, "tur", "yontem") or not dated(item.get("tarih"))
            or not reference(folder, item.get("kanit")) for item in activities
        )):
            issue("Veri", "Birincil araştırmanın gerçekleştirildiğine dair faaliyet izi eksik.",
                  "Yapılmış anket, deney, görüşme veya gözlemin izinli ve anonim kanıtını bağla.")


def evaluate_sources(folder, profile, source_reviews, claims, bib, headings, paragraphs, issue):
    sources, matrix = {}, {}
    for filename, target in (("kaynaklar.tsv", sources), ("iddia-kanit.tsv", matrix)):
        try:
            target.update(archive.validate_evidence_table(folder / filename, archive.TABLE_HEADERS[filename]))
        except (OSError, ValueError):
            issue(filename, "Kanıt tablosu eksik veya geçersiz.", "Tezin mevcut TSV şablonunu doldur.")
    statuses = {}
    for key, source in sources.items():
        review = object_at(source_reviews, key)
        status = statuses[key] = source_status(source, review)
        if status in {"geri çekilmiş", "doğrulanamamış"}:
            issue("Kaynak", f"{key} {status}.", "Kaynağı doğrula, çıkar veya doğrulanmış kaynakla değiştir.")
    used, literal_citations = set(), set()
    for key, claim in matrix.items():
        proof = object_at(claims, key)
        source_id = claim["kaynak_veya_analiz_id"]
        literal = proof.get("metin_ibaresi", "")
        if (proof.get("destek") != "destekliyor" or not present(proof, "inceleyen", "konum", "gerekce", "metin_ibaresi")
                or not dated(proof.get("tarih")) or not any(literal in p for p in paragraphs)):
            issue("İddia", f"{key} için destek veya aday metnindeki bağ kanıtlanmamış.",
                  "Asıl kaynaktaki ilgili konumu karşılaştır ve iddia kapsamını düzelt.")
        if source_id in statuses:
            used.add(source_id)
            if statuses[source_id] != "doğrulanmış" and not (
                statuses[source_id] == "kısmen doğrulanmış" and proof.get("yalniz_ozetle_desteklenir") is True
                and object_at(source_reviews, source_id).get("erisim") == "ozet"
                and object_at(source_reviews, source_id).get("yayin_durumu") in ("guncel", "duzeltme_incelendi")
                and proof.get("tur") != "alinti"
            ):
                issue("İddia", f"{key} kaynağının doğrulama/erişim düzeyi yetersiz.",
                      "İddia için tam metin veya özette açıkça gösterilen sınırlı destek kullan.")
            citation = proof.get("atif", "")
            if not isinstance(citation, str) or not citation.strip() or not isinstance(literal, str) or not literal.strip():
                issue("Atıf", f"{key} için iddia metni ve atıf ibaresi denetim kaydında eksik.",
                      "Adaydaki ilgili paragrafı incele ve iddia ile atıf ibarelerini kayıtla eşleştir.")
            elif not any(literal in p and citation in p for p in paragraphs):
                issue("Atıf", f"{key} için kayıtlı iddia ve metin içi atıf ibareleri adayın aynı paragrafında eşleşmedi.",
                      "İbareleri kaynağa ve aday metnine göre karşılaştır, gerekirse aynı paragrafta düzenle.")
            else:
                literal_citations.add(citation)
        elif proof.get("analiz_id") != source_id or not reference(folder, proof.get("analiz_kaniti")):
            issue("İddia", f"{key} için kanıt matrisindeki {source_id} bağlantısı denetim kaydında doğrulanmadı.",
                  "Analiz kimliğini, dosya özetini ve ilgili tablo veya satır konumunu karşılaştır.")
        if proof.get("tur") == "alinti" and (source_id not in sources or not present(proof, "sayfa")
                or not any(isinstance(literal, str) and literal and literal in p and proof["sayfa"] in p
                           for p in paragraphs)):
            issue("Atıf", f"{key} doğrudan alıntısı için kaynak ve sayfa/konum eksik.",
                  "Asıl konumu ve geçerli atfı ekle.")
    bibliography_heading = profile.get("kaynakca_basligi", "Kaynakça")
    bibliography_start = next((index for index, heading in headings.items() if heading == bibliography_heading),
                              len(paragraphs))
    bibliography_end = next((index for index in headings if index > bibliography_start), len(paragraphs))
    references = paragraphs[bibliography_start + 1:bibliography_end]
    body = paragraphs[:bibliography_start] + paragraphs[bibliography_end:]
    for key in sorted(used | set(bib)):
        entry = bib.get(key)
        if key not in used:
            issue("Atıf", f"{key} kaynakça kaydı bir iddiaya bağlanmamış.", "Kullanılmayan kaydı çıkar veya atıf ekle.", "orta")
        if not isinstance(entry, str) or not entry.strip():
            issue("Atıf", f"{key} için kaynakça ibaresi denetim kaydında eksik.",
                  "Aday kaynakçasındaki tam satırı kaynak kimliğiyle eşleştir.")
        elif not any(entry in p for p in references):
            issue("Atıf", f"{key} için kayıtlı künye ibaresi adayın kaynakçasında eşleşmedi.",
                  "Kayıtlı ibareyi, aday kaynakçasını ve asıl yayın künyesini karşılaştır.")
    if any(p and not any(isinstance(entry, str) and entry and entry in p for entry in bib.values())
           for p in references):
        issue("Atıf", "Kaynakça bölümünde eşlenmemiş satırlar var.",
              "Her künye satırını bir kaynak kimliğiyle eşleştir.", "orta")
    quote_count = sum(len(re.findall(r'“[^”\n]+”|«[^»\n]+»|"[^"\n]+"', p)) for p in body)
    recorded_quotes = sum(isinstance(value, dict) and value.get("tur") == "alinti" for value in claims.values())
    if quote_count > recorded_quotes:
        issue("Atıf", "Adayda inceleme kaydıyla eşleşmeyebilecek tırnaklı bölümler var.",
              "Terimleri ve gerçek alıntıları ayırıp sayfa ve atıfları tek tek doğrula.", "orta")
    if quote_count >= 5 or recorded_quotes >= 5:
        issue("Atıf", "Çok sayıda doğrudan alıntı var.", "Özgün sentez ve alıntı yoğunluğunu hakemle değerlendir.", "dusuk")
    extras = {match for p in body for match in POSSIBLE_CITATION.findall(p)
              if not any(match in citation or citation in match for citation in literal_citations)}
    if extras:
        issue("Atıf", f"{len(extras)} olası atıf için kayıt eşleşmesi bulunamadı.",
              "İbarelerin kaynakça ve kanıt tablosundaki karşılığını incele.", "orta")
    return statuses, len(matrix), len(literal_citations)


def evaluate(folder):
    """Return reproducible checks and explicitly identified human attestations."""
    findings = []

    def issue(area, problem, remedy, risk="kritik"):
        findings.append(Finding(risk, area, problem, remedy))

    def read(name, fallback):
        try:
            return archive.read_json(folder / name) if (folder / name).exists() else fallback
        except ValueError:
            issue(name, "Kayıt okunamadı.", "JSON biçimini düzelt.")
            return fallback

    dossier = read(FILES[0], {})
    profile, research = object_at(dossier, "kurum"), object_at(dossier, "arastirma")
    source_reviews, claims, bib = (object_at(dossier, key) for key in ("kaynaklar", "iddialar", "kaynakca"))
    declaration = object_at(dossier, "beyan")
    advisor = object_at(dossier, "danisman")
    similarity = object_at(dossier, "benzerlik")
    events = read(FILES[1], {}).get("olaylar", [])
    if not isinstance(events, list) or any(not isinstance(row, dict) for row in events):
        issue("Katkı", "Katkı geçmişi biçimi geçersiz.", "Olayları geçerli geçmiş kaydından geri getir.")
        events = []
    report = read(FILES[2], {})
    meta = read("KUNYE.json", {})
    try:
        approvals = archive.state_at(folder)["onaylar"]
    except (ValueError, OSError):
        approvals = []
        issue("Aşama kayıtları", "Öğrenci onay geçmişi okunamadı.", "Geçerli aşama kayıtlarını geri yükle.")
    candidate_hash = archive.digest(folder / CANDIDATE) if (folder / CANDIDATE).is_file() else ""
    binding = dossier_binding(folder)
    headings, paragraphs = {}, []
    if candidate_hash:
        try:
            headings, paragraphs = candidate_content(folder)
        except (OSError, ValueError) as error:
            issue("Word", str(error), "Güvenli bir Word adayı hazırla ve yeniden denetle.")
    else:
        issue("Word", "İncelenecek Word adayı yok.", "Taslağını tamamla ve Word adayını hazırla.")

    ai = [row for row in events if row.get("tur") in ("yapay_zeka", "birlikte")]
    evaluate_research(folder, profile, research, meta, ai, issue)

    completed = set()
    for index, row in enumerate(events, 1):
        contributions = present(row, "kisi", "bolum", "amac", "icerik", "degisiklik", "dosya", "sha256")
        if (not contributions or not dated(row.get("tarih")) or row.get("asama") not in MILESTONES
                or not HEX.fullmatch(row["sha256"]) or row.get("tur") not in ("ogrenci", "yapay_zeka", "birlikte")
                or (row in ai and not present(row, "model", "ajan"))):
            issue("Katkı", f"{index}. katkı olayı geçersiz.", "Olayı aktör, tarih, değişiklik ve sürüm kanıtıyla düzelt.")
        elif row["tur"] in {"ogrenci", "birlikte"} and row["icerik"].strip() != row["degisiklik"].strip():
            completed.add(row["asama"])
    necessary = {"konu", "problem", "soru", "yontem", "yorum", "tartisma", "sonuc", "son_okuma"}
    if research.get("veri_durumu") in ("gercek", "ikincil", "korpus"):
        necessary.add("veri")
    if research.get("hipotez") is True:
        necessary.add("hipotez")
    if necessary - completed:
        issue("Katkı", "Öğrenci katkısı eksik: " + ", ".join(sorted(necessary - completed)),
              "Öğrencinin kararını veya yaptığı değişikliği ilgili eser sürümüyle kaydet.")
    expected = "kullanildi" if ai else "kullanilmadi"
    if (declaration.get("durum") != expected or not present(declaration, "ogrenci", "metin")
            or not dated(declaration.get("tarih"))
            or (ai and any(str(row.get("model", "")) not in declaration["metin"]
                           or str(row.get("amac", "")) not in declaration["metin"] for row in ai))):
        issue("Beyan", "Yapay zekâ beyanı eksik veya katkı geçmişiyle çelişiyor.",
              "Kayıtlı amaçları ve modelleri içeren beyan taslağını öğrenciyle doğrula.")
    final_read = object_at(dossier, "son_okuma")
    if (not candidate_hash or final_read.get("aday_sha256") != candidate_hash
            or not present(final_read, "ogrenci", "not") or not dated(final_read.get("tarih"))
            or final_read.get("ogrenci") != declaration.get("ogrenci")):
        issue("Son okuma", "Bu Word adayı için öğrencinin nihai değerlendirmesi eksik.",
              "Öğrenci adayın son sürümünü okusun ve gerekçeli değerlendirmesini kaydetsin.")
    if profile.get("danisman_gerekli") or advisor.get("durum") == "onayli":
        if (advisor.get("durum") != "onayli" or advisor.get("aday_sha256") != candidate_hash
                or not present(advisor, "kisi") or advisor.get("kisi") == declaration.get("ogrenci")
                or not dated(advisor.get("tarih")) or not reference(folder, advisor.get("kanit"))):
            issue("Danışman", "Bu adaya ait gerçek danışman onayı belgelenmemiş.",
                  "Danışmanın ilgili sürüme verdiği kararı ve kanıtını kaydet.")
    if similarity.get("durum") == "yapildi":
        if (not present(similarity, "saglayici", "sonuc") or not reference(folder, similarity.get("kanit"))
                or not dated(similarity.get("tarih"))):
            issue("Benzerlik", "Bildirilen tarama sonucu yetkili rapora bağlanmamış.",
                  "Mevcut lisanslı raporu ilişkilendir veya taramayı yapılmamış olarak kaydet.")
            similarity = {"durum": "inceleme gerekli"}
    elif any(key in similarity for key in ("oran", "sonuc")):
        issue("Benzerlik", "Doğrulanmış rapor olmadan benzerlik sonucu bildirilemez.",
              "Sonucu kaldır ve tarama durumunu açıkça kaydet.")
        similarity = {"durum": "inceleme gerekli"}
    elif similarity.get("durum") != "yapilmadi":
        issue("Benzerlik", "Taramanın yapılıp yapılmadığı kayıtlı değil.",
              "Gerçek tarama durumunu kaydet. Tarama yapıldıysa yetkili raporu ilişkilendir.")
        similarity = {"durum": "inceleme gerekli"}

    statuses, claim_count, citation_count = evaluate_sources(
        folder, profile, source_reviews, claims, bib, headings, paragraphs, issue,
    )

    required_sections = set(headings.values())
    section_notes = object_at(report, "bolumler")
    attestations = object_at(report, "kontroller")
    producers = report.get("uretenler")
    has_review = (
        report.get("bag") == binding and present(report, "inceleyen", "oturum") and dated(report.get("tarih"))
        and isinstance(producers, list) and any(isinstance(value, str) and value.strip() for value in producers)
        and report["inceleyen"].casefold().strip() not in
        {str(name).casefold().strip() for name in [*producers, declaration.get("ogrenci"), *[row.get("kisi") for row in ai]]}
        and all(present(object_at(attestations, key), "kanit") and
                object_at(attestations, key).get("durum") in ("incelendi", "uygulanmaz", "yapilamadi")
                for key in CHECKS)
        and bool(required_sections) and present(section_notes, *required_sections)
    )
    if not has_review:
        issue("Bağımsız inceleme", "Aday ve kayıtlarla eşleşen bağımsız etik inceleme eksik.",
              "Etik denetçisine güncel bağı, insan kontrol maddelerini ve bölüm listesini ver.")
    unfinished = []
    if has_review:
        for key in CHECKS:
            row = attestations[key]
            if row["durum"] == "yapilamadi":
                unfinished.append(key)
                issue("İnsan kontrolü", f"{key} tamamlanamadı.", row["kanit"],
                      "orta" if key == "benzerlik" else "kritik")
    human_findings = report.get("bulgular", [])
    if not isinstance(human_findings, list):
        issue("Bağımsız inceleme", "Bulgu listesi geçersiz.", "Etik rapor şablonunu kullan.")
    else:
        for item in human_findings:
            if (not isinstance(item, dict) or item.get("risk") not in SEVERITIES
                    or item.get("durum") not in ("acik", "giderildi")
                    or not present(item, "alan", "sorun", "onerilen", "kanit")
                    or (item["durum"] == "giderildi" and not present(item, "cozum_kaniti"))):
                issue("Bağımsız inceleme", "Bulgu veya çözüm kaydı eksik.", "Bulgu kanıtını ve çözümü doğrula.")
            else:
                evidence = item["kanit"]
                if item["durum"] == "giderildi":
                    evidence += f" Çözüm kanıtı — {item['cozum_kaniti']}"
                findings.append(Finding(item["risk"], item["alan"], item["sorun"],
                                        item["onerilen"], item["durum"], evidence))
    return {
        "bag": binding, "aday": candidate_hash, "tez": meta, "bulgular": findings,
        "etkin": meta.get("akademik_guvenilirlik") == 1 or (folder / MARKER).is_file(),
        "kaynaklar": statuses, "iddia_sayisi": claim_count, "atif_sayisi": citation_count,
        "bolumler": list(headings.values()), "katkilar": events, "beyan": declaration, "arastirma": research,
        "kurum": profile, "danisman": advisor, "benzerlik": similarity, "son_okuma": final_read,
        "onaylar": [{"asama": row["asama"], "tarih": row["tarih"]} for row in approvals],
        "inceleyen": report.get("inceleyen", "") if has_review else "",
        "incelenenler": attestations if has_review else {}, "bolum_incelemeleri": section_notes if has_review else {},
        "yapilamayan": unfinished,
        "hazir": not any(f.risk == "kritik" and f.durum == "acik" for f in findings),
    }


def require_ready(folder):
    result = evaluate(folder)
    blockers = [f"{f.alan}: {f.sorun} {f.onerilen}" for f in result["bulgular"]
                if f.risk == "kritik" and f.durum == "acik"]
    if blockers:
        raise archive.ThesisError("Akademik teslim durdu.\n" + "\n".join(blockers))
