from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from decimal import Decimal
import re
from urllib.parse import urlsplit

from .archive import TABLE_HEADERS, ThesisError, read_json, validate_evidence_table


SLOTS = ("grup_secimi", "literatur_katkisi", "kanit_bulgulari")
REVIEW_CHECKS = ("donem_tutarliligi", "hesap_izi", "grup_secimi", "literatur_katkisi")
DETAIL_CHECKS = ("soru_ve_gosterge", "tablo_ve_sekil_notlari", "kaynak_kunyeleri_ve_sekil_etiketleri")
NUMBER_CLAIM = re.compile(r"%\s*\d|\byüzde\s+\d|\d+(?:[,.]\d+)?\s*(?:yüzde puan\b|%)", re.I)


@dataclass(frozen=True)
class Rate:
    value: Decimal
    source: str
    location: str


@dataclass(frozen=True)
class NumericalClaim:
    text: str
    calculation: str
    sources: tuple


@dataclass
class Evidence:
    main: list
    separate: dict
    indicators: dict
    rates: dict
    differences: dict
    selection: dict
    contribution: dict
    sources: dict
    numerical_claims: dict = field(default_factory=dict)
    question: str = ""
    definitions: dict = field(default_factory=dict)
    bibliography: list = field(default_factory=list)


def record(value, field):
    if not isinstance(value, dict):
        raise ThesisError(f"{field} bir JSON nesnesi olmalıdır.")
    return value


def required(data, key, field):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ThesisError(f"{field}.{key} alanını doldurun.")
    return value.strip()


def rows(data, key, *, empty=False):
    value = data.get(key)
    if not isinstance(value, list) or (not empty and not value):
        raise ThesisError(f"kanit.json içindeki {key} listesini doldurun.")
    return [record(item, f"kanit.json {key} satır {i}") for i, item in enumerate(value, 1)]


def year(value):
    if type(value) is not int or not 1000 <= value <= 9999:
        raise ThesisError("kanit.json içinde dönem yılı dört basamaklı bir tam sayı olmalıdır.")
    return value


def source_link(sources, key):
    if not isinstance(key, str) or key not in sources:
        raise ThesisError(f"kanit.json içindeki kaynak kimliği kaynaklar.tsv dosyasında bulunamadı ({key}).")
    data = sources[key]
    url = data["doi_veya_url"]
    if re.fullmatch(r"10\.\d{4,}/\S+", url):
        url = "https://doi.org/" + url
    try:
        address = urlsplit(url)
        complete = address.scheme in {"http", "https"} and bool(address.hostname)
    except ValueError:
        complete = False
    if not complete or any(char.isspace() for char in url) or data["durum"] != "tam_metin":
        raise ThesisError(f"{key} kaynağı için geçerli bağlantı ve tam_metin durumu gerekir.")
    return {"metin": key, "url": url}


def read_evidence(path):
    raw = read_json(path / "kanit.json")
    version = raw.get("surum")
    if type(version) is not int or version not in (1, 2):
        raise ThesisError("kanit.json sürümü 1 veya 2 olmalıdır.")
    sources = validate_evidence_table(path / "kaynaklar.tsv", TABLE_HEADERS["kaynaklar.tsv"])
    claims = validate_evidence_table(path / "iddia-kanit.tsv", TABLE_HEADERS["iddia-kanit.tsv"])
    analysis_id = required(raw, "analiz_id", "kanit.json")
    referenced = {row["kaynak_veya_analiz_id"] for row in claims.values()}
    if analysis_id in sources or analysis_id not in referenced:
        raise ThesisError("kanit.json analiz_id ayrı bir kimlik olmalı ve iddia-kanit.tsv içinde bulunmalıdır.")
    missing_sources = referenced - sources.keys() - {analysis_id}
    if missing_sources:
        raise ThesisError(f"iddia-kanit.tsv içinde tanımsız kaynak veya analiz var ({', '.join(sorted(missing_sources))}).")

    main = raw.get("ana_yillar")
    if not isinstance(main, list) or len(main) < 2:
        raise ThesisError("Ana dönem karşılaştırması için en az iki yıl belirtin.")
    main = [year(item) for item in main]
    if main != sorted(set(main)):
        raise ThesisError("Ana dönem yılları benzersiz ve küçükten büyüğe sıralı olmalıdır.")
    separate = {}
    for item in rows(raw, "ayri_bultenler", empty=True):
        key = year(item.get("yil"))
        if key in main or key in separate:
            raise ThesisError(f"{key} yılı birden fazla dönem grubunda veya bültende tanımlanmış.")
        source_link(sources, item.get("kaynak_id"))
        required(item, "konum", "ayri_bultenler")
        required(item, "gerekce", "ayri_bultenler")
        separate[key] = item

    selection = record(raw.get("grup_secimi"), "grup_secimi")
    required(selection, "gerekce", "grup_secimi")
    required(selection, "sinir", "grup_secimi")
    refs = selection.get("kaynak_idleri")
    if not isinstance(refs, list) or not refs:
        raise ThesisError("grup_secimi.kaynak_idleri en az bir kaynak içermelidir.")
    for ref in refs:
        source_link(sources, ref)
    contribution = record(raw.get("literatur_katkisi"), "literatur_katkisi")
    source_link(sources, contribution.get("kaynak_id"))
    required(contribution, "onceki_calisma", "literatur_katkisi")
    required(contribution, "eklenen", "literatur_katkisi")

    indicators = {}
    definitions = {}
    reference_periods = {}
    indicator_names = set()
    for item in rows(raw, "gostergeler"):
        key = required(item, "id", "gostergeler")
        name = required(item, "ad", "gostergeler")
        if key in indicators or name in indicator_names:
            raise ThesisError(f"Yinelenen gösterge ({key}).")
        indicators[key] = name
        indicator_names.add(name)
        if "referans_suresi" in item:
            reference_periods[key] = required(item, "referans_suresi", f"gostergeler.{key}")
        if version == 2:
            definitions[key] = tuple(required(item, field, f"gostergeler.{key}") for field in ("tanim", "payda"))

    expected = {(y, key) for y in [*main, *separate] for key in indicators}
    rates = {}
    used_cells = set()
    for item in rows(raw, "oranlar"):
        y = year(item.get("yil"))
        key = (y, required(item, "gosterge_id", "oranlar"))
        if key not in expected or key in rates:
            raise ThesisError(f"Geçersiz veya yinelenen oran ({key[0]}, {key[1]}).")
        token = required(item, "deger", "oranlar")
        if not re.fullmatch(r"[0-9]{1,3}(?:[,.][0-9]{1,6})?", token):
            raise ThesisError(f"{key[0]} {key[1]} oranını ondalık metin olarak yazın.")
        value = Decimal(token.replace(",", "."))
        if not 0 <= value <= 100:
            raise ThesisError(f"{key[0]} {key[1]} oranı 0–100 aralığında olmalıdır.")
        source = item.get("kaynak_id")
        url = source_link(sources, source)["url"]
        period = reference_periods.get(key[1])
        if period or "kaynak_konumu" in item:
            field = f"oranlar.{y}.{key[1]}.kaynak_konumu"
            cell = record(item.get("kaynak_konumu"), field)
            parts = tuple(required(cell, name, field) for name in ("tablo", "satir", "sutun"))
            source_period = required(cell, "referans_suresi", field)
            if period is None or period.casefold() != source_period.casefold():
                raise ThesisError(f"{y} {key[1]} göstergesinin referans süresi kaynak satırıyla eşleşmiyor.")
            if "yil" in cell and year(cell["yil"]) != y:
                raise ThesisError(f"{y} {key[1]} oranının yılı kaynak hücresindeki yılla eşleşmiyor.")
            if "yayimlanan_deger" in cell:
                published = required(cell, "yayimlanan_deger", field)
                if not re.fullmatch(r"[0-9]{1,3}(?:[,.][0-9]{1,6})?", published):
                    raise ThesisError(f"{field}.yayimlanan_deger ondalık metin olmalıdır.")
                if Decimal(published.replace(",", ".")) != value:
                    raise ThesisError(f"{y} {key[1]} oranı kaynak hücresinde kaydedilen değerle eşleşmiyor.")
            coordinate = (url, *[" ".join(part.casefold().split()) for part in parts])
            if coordinate in used_cells:
                raise ThesisError(f"Aynı kaynak hücresi birden fazla orana bağlanmış ({y}, {key[1]}).")
            used_cells.add(coordinate)
            location = f"{' / '.join(parts)} ({source_period})"
        else:
            location = required(item, "konum", "oranlar")
        rates[key] = Rate(value, source, location)
    if missing := expected - rates.keys():
        labels = ", ".join(f"{y} {key}" for y, key in sorted(missing))
        raise ThesisError(f"kanit.json içinde eksik oran var ({labels}).")

    differences = {}
    for item in rows(raw, "farklar", empty=True):
        name = required(item, "ad", "farklar")
        left = required(item, "eksilen", "farklar")
        right = required(item, "cikan", "farklar")
        if name in indicator_names or name in differences or left == right or {left, right} - indicators.keys():
            raise ThesisError(f"Geçersiz veya yinelenen fark tanımı ({name}).")
        differences[name] = (left, right)
    evidence = Evidence(main, dict(sorted(separate.items())), indicators, rates, differences,
                        selection, contribution, sources)
    if version == 2:
        evidence.question = required(raw, "arastirma_sorusu", "kanit.json")
        evidence.definitions = definitions
        used = (referenced - {analysis_id}) | set(refs) | {contribution["kaynak_id"]}
        used.update(item.source for item in rates.values())
        used.update(item["kaynak_id"] for item in separate.values())
        for key in sorted(used):
            url = source_link(sources, key)["url"]
            author, date, title, publication = (required(sources[key], f, f"kaynaklar.tsv {key}")
                                                 for f in ("yazar", "yil", "baslik", "yayin"))
            evidence.bibliography.append({"tur": "kaynak", "parcalar": [
                {"metin": f"{author} ({date}). {title}. {publication}. "}, {"metin": url, "url": url},
            ]})
    if "sayisal_iddialar" in raw:
        for row in rows(raw, "sayisal_iddialar", empty=True):
            key = required(row, "iddia_id", "sayisal_iddialar")
            if key in evidence.numerical_claims or claims.get(key, {}).get("kaynak_veya_analiz_id") != analysis_id:
                raise ThesisError(f"Sayısal iddia yineleniyor veya onaylanacak analize bağlı değil ({key}).")
            evidence.numerical_claims[key] = numerical_claim(evidence, row, key)
    return evidence


def number(value):
    return format(value, "f").replace("-", "−").replace(".", ",")


def paragraph(text):
    return {"tur": "paragraf", "metin": text}


def table(title, columns, data):
    return {"tur": "tablo", "baslik": title, "sutunlar": columns, "satirlar": data}


def year_label(years):
    if len(years) > 1 and years == list(range(years[0], years[-1] + 1)):
        return f"{years[0]}–{years[-1]}"
    return ", ".join(map(str, years))


def results_for(evidence, y):
    values = {key: evidence.rates[y, key].value for key in evidence.indicators}
    rates = [(name, values[key], "%") for key, name in evidence.indicators.items()]
    gaps = [(name, values[left] - values[right], "yüzde puan")
            for name, (left, right) in evidence.differences.items()]
    return rates + gaps


def numerical_claim(evidence, row, key):
    end = year(row.get("yil"))
    if end not in evidence.main and end not in evidence.separate:
        raise ThesisError(f"{key} sayısal iddiasının yılı onaylanacak dönemlerde bulunmuyor ({end}).")
    if ("gosterge_id" in row) == ("fark_adi" in row):
        raise ThesisError(f"{key} sayısal iddiası için gosterge_id veya fark_adi alanlarından birini seçin.")
    if "gosterge_id" in row:
        indicator = required(row, "gosterge_id", key)
        if indicator not in evidence.indicators:
            raise ThesisError(f"{key} sayısal iddiasının göstergesi bulunamadı ({indicator}).")
        metric = evidence.indicators[indicator]
        inputs = (indicator,)
    else:
        metric = required(row, "fark_adi", key)
        if metric not in evidence.differences:
            raise ThesisError(f"{key} sayısal iddiasının grup farkı bulunamadı ({metric}).")
        inputs = evidence.differences[metric]

    result, unit = {name: (value, unit) for name, value, unit in results_for(evidence, end)}[metric]
    years = (end,)
    if "onceki_yil" in row:
        start = year(row["onceki_yil"])
        if (start, end) not in zip(evidence.main, evidence.main[1:]):
            raise ThesisError(f"{key} sayısal iddiasının dönem farkı yalnız ardışık ana yıllar için hesaplanabilir.")
        before = {name: value for name, value, _ in results_for(evidence, start)}[metric]
        text = f"{start}–{end} döneminde {metric} değişimi {number(result-before)} yüzde puan"
        calculation = f"{number(result)} − ({number(before)}) = {number(result-before)} yüzde puan"
        if len(inputs) == 2:
            later, earlier = (" − ".join(number(evidence.rates[y, item].value) for item in inputs)
                              for y in (end, start))
            calculation = f"({later}) − ({earlier}) = {number(result-before)} yüzde puan"
        years = (start, end)
    else:
        period = f"{end} bülteninde" if end in evidence.separate else f"{end} yılında"
        value = f"%{number(result)}" if unit == "%" else f"{number(result)} {unit}"
        text = f"{period} {metric} {value}"
        if len(inputs) == 1:
            calculation = f"Yayımlanmış oran {value}"
        else:
            left, right = (evidence.rates[end, item].value for item in inputs)
            calculation = f"{number(left)} − {number(right)} = {value}"
    sources = tuple(dict.fromkeys(evidence.rates[y, item].source for y in years for item in inputs))
    return NumericalClaim(text, calculation, sources)


def calculation_rows(evidence):
    for y in [*evidence.main, *evidence.separate]:
        for name, (left, right) in evidence.differences.items():
            a, b = evidence.rates[y, left].value, evidence.rates[y, right].value
            yield [str(y), name, f"{number(a)} − {number(b)} = {number(a-b)}"]
    for first, second in zip(evidence.main, evidence.main[1:]):
        for (name, a, _), (_, b, _) in zip(results_for(evidence, first),
                                          results_for(evidence, second), strict=True):
            yield [f"{second} eksi {first}", name, f"{number(b)} − {number(a)} = {number(b-a)}"]


def bibliography_link(sources, source):
    link = source_link(sources, source)
    src = sources[source]
    link["metin"] = f"{src['yazar']} ({src['yil']})"
    return link


def fill_claims(sections, evidence):
    warnings = []
    for section in sections:
        title = required(section, "baslik", "tez.json bölüm")
        for i, block in enumerate(section["bloklar"], 1):
            if block["tur"] != "paragraf":
                continue
            location = f"{title} / {i}. blok"
            fragments = block.get("parcalar", [])
            if not isinstance(fragments, list):
                raise ThesisError(f"{location} parcalar bir liste olmalıdır.")
            if "metin" in block and any(isinstance(part, dict) and "iddia_id" in part for part in fragments):
                raise ThesisError(f"{location} içinde iddia_id için yalnız parcalar alanını kullanın.")
            manual = [block.get("metin", "")]
            for part in fragments:
                part = record(part, location)
                if "iddia_id" not in part:
                    manual.append(part.get("metin", ""))
                    continue
                key = required(part, "iddia_id", location)
                if key not in evidence.numerical_claims:
                    raise ThesisError(f"{location} içinde tanımsız sayısal iddia ({key}).")
                canonical = f"{evidence.numerical_claims[key].text} [{key}]"
                if part.get("metin", canonical) != canonical:
                    raise ThesisError(f"{location} içinde {key} değeri veya dönemi kanit.json ile uyuşmuyor.")
                part["metin"] = canonical
            if any(NUMBER_CLAIM.search(text) for text in manual if isinstance(text, str)):
                warnings.append(f"{location} | Elle girilen bir yüzdelik veya yüzde puan değerinin kanıtını kontrol edin.")
    return warnings


def compose(data, evidence):
    """Word girdisini kanıttan üretir ve elle yazılmış sayısal iddiaları işaretler."""
    from .charts import chart_blocks

    data = deepcopy(data)
    try:
        cover = record(data["kapak"], "tez.json kapak")
        title = required(cover, "baslik", "tez.json kapak")
        sections = data["bolumler"]
        front = data["on_bolumler"]
        body_blocks = [record(block, "tez.json blok") for section in sections for block in section["bloklar"]]
        front_blocks = [record(block, "tez.json ön bölüm bloğu")
                        for section in front for block in section["bloklar"]]
    except (KeyError, TypeError) as error:
        raise ThesisError("tez.json kapak, ön bölümler ve bölüm bloklarını içermelidir.") from error
    scope = "Ana karşılaştırma " + year_label(evidence.main)
    separate = list(evidence.separate)
    if separate:
        scope += "\nAyrı sunulan bülten" + ("ler " if len(separate) > 1 else " ") + ", ".join(map(str, separate))
    year_tokens = "|".join(map(str, [*evidence.main, *separate]))
    if re.search(rf"(?<!\d)(?:{year_tokens})(?!\d)", title):
        raise ThesisError("Kapak başlığındaki analiz yıllarını kaldırın. Dönem başlığı kanit.json ile üretilir.")
    cover["baslik"] = f"{title}\n{scope}"
    for block in [*body_blocks, *front_blocks]:
        required(block, "tur", "tez.json blok")
    counts = Counter(block["tur"] for block in body_blocks)
    if any(counts[slot] != 1 for slot in SLOTS):
        raise ThesisError("tez.json gövdesinde grup_secimi, literatur_katkisi ve kanit_bulgulari birer kez bulunmalıdır.")
    if any(block["tur"] in SLOTS for block in front_blocks):
        raise ThesisError("Kanıt blokları tez.json ana bölümlerinde kullanılmalıdır.")
    warnings = fill_claims([*front, *sections], evidence)

    selection = evidence.selection
    contribution = evidence.contribution
    findings = []
    for years, label in [(evidence.main, "Ana karşılaştırma " + year_label(evidence.main)),
                         *[([y], f"{y} bülteninin ayrı sonuçları") for y in separate]]:
        findings.append({"tur": "altbaslik", "duzey": 2, "metin": label,
                         "yeni_sayfa": years[0] in evidence.separate})
        if years[0] in evidence.separate:
            bulletin = evidence.separate[years[0]]
            if not evidence.question:
                findings.append({"tur": "paragraf", "parcalar": [
                    {"metin": f"{bulletin['gerekce']} ("},
                    source_link(evidence.sources, bulletin["kaynak_id"]),
                    {"metin": f", {bulletin['konum']})"},
                ]})
        findings.append(table(label, ["Yıl", "Gösterge", "Değer", "Birim"], [
            [str(y), name, number(value), unit] for y in years for name, value, unit in results_for(evidence, y)
        ]))
        plot_results = {y: results_for(evidence, y) for y in years}
        note = evidence.separate.get(years[0], {}).get("gerekce", "")
        visual_note = None
        if evidence.question and note:
            visual_note = [
                {"metin": f"Not. {note} Ana dönem hesabına alınmadı. ("},
                source_link(evidence.sources, bulletin["kaynak_id"]),
                {"metin": f", {bulletin['konum']})"},
            ]
            findings[-1]["not"] = visual_note
        findings.extend(chart_blocks(label, years, plot_results, number, note=note,
                                    visual_note=visual_note, named=bool(evidence.question),
                                    differences=bool(evidence.differences)))

    author = bibliography_link(evidence.sources, contribution["kaynak_id"])
    slots = {
        "grup_secimi": [
            paragraph(selection["gerekce"]), paragraph(selection["sinir"]),
            {"tur": "paragraf", "parcalar": [{"metin": "Grup seçiminin kaynakları "},
             *[part for ref in selection["kaynak_idleri"]
               for part in (source_link(evidence.sources, ref), {"metin": " "})][:-1]]},
        ],
        "literatur_katkisi": [
            {"tur": "paragraf", "parcalar": [author, {"metin": "  " + contribution["onceki_calisma"]}]},
            paragraph(contribution["eklenen"]),
        ],
        "kanit_bulgulari": findings,
    }
    method = next(section for section in sections
                  if any(block["tur"] == "grup_secimi" for block in section["bloklar"]))
    for section in sections:
        blocks = section["bloklar"]
        if any(block["tur"] == "kanit_bulgulari" for block in blocks) and any(
            block["tur"] in {"sekil", "tablo"} for block in blocks
        ):
            raise ThesisError("Bulgular bölümündeki tablolar ve grafikler kanit.json girdisinden üretilir.")
        section["bloklar"] = [item for block in blocks for item in slots.get(block["tur"], (block,))]

    if evidence.question:
        introduction = next((section for section in sections
                             if section["baslik"].strip().lower().replace("\u0307", "") == "giriş"), None)
        if introduction is None:
            introduction = {"baslik": "Giriş", "bloklar": []}
            sections.insert(0, introduction)
        introduction["bloklar"].extend([
            {"tur": "altbaslik", "duzey": 2, "metin": "Araştırma Sorusu"},
            paragraph(evidence.question),
        ])
        for key, (definition, denominator) in evidence.definitions.items():
            method["bloklar"].append(paragraph(f"Gösterge. {evidence.indicators[key]}. {definition}"))
            method["bloklar"].append(paragraph(f"Payda. {denominator}"))
            for y in [*evidence.main, *separate]:
                rate = evidence.rates[y, key]
                method["bloklar"].append({"tur": "paragraf", "parcalar": [
                    {"metin": f"{y} bültenindeki kaynak satırı. "}, source_link(evidence.sources, rate.source),
                    {"metin": f" · {rate.location}"},
                ]})
        bibliography = next((section for section in sections if section["baslik"].casefold() == "kaynakça"), None)
        if bibliography is None:
            bibliography = {"baslik": "Kaynakça", "bloklar": []}
            sections.append(bibliography)
        bibliography["bloklar"].extend(evidence.bibliography)

    appendix = [
        {"baslik": "Ek A Veri kaynakları ve oranlar", "bloklar": [table(
            "Yayımlanmış oranlar ve kaynak konumları", ["Yıl", "Gösterge", "Oran (%)", "Kaynak", "Konum"],
            [[str(y), name, number(item.value), source_link(evidence.sources, item.source), item.location]
             for y in [*evidence.main, *separate] for key, name in evidence.indicators.items()
             for item in (evidence.rates[y, key],)],
        )]},
        {"baslik": "Ek B Hesap formülleri", "bloklar": [
            paragraph("Grup farkı = eksilen oran − çıkan oran. Dönem değişimi = sonraki değer − önceki değer. Sonuçlar yüzde puandır."),
            *[paragraph(f"{name} = {evidence.indicators[left]} − {evidence.indicators[right]}.")
              for name, (left, right) in evidence.differences.items()],
            table("Girdiler, işlemler ve yüzde puan sonuçları", ["Dönem", "Gösterge", "Hesap (yüzde puan)"],
                  list(calculation_rows(evidence))),
        ]},
    ]
    if evidence.numerical_claims:
        columns = ["İddia kimliği", "Onaylı dönem ve değer"]
        rows = [[key, claim.text] for key, claim in evidence.numerical_claims.items()]
        if evidence.question:
            columns.append("Hesap ve kaynak kimlikleri")
            for row, claim in zip(rows, evidence.numerical_claims.values(), strict=True):
                row.append(f"{claim.calculation}\nKaynaklar {' / '.join(claim.sources)}")
        appendix[-1]["bloklar"].append(table(
            "Metindeki sayısal iddialar", columns, rows,
        ))
    sections.extend(appendix)
    return data, warnings


def verify_review(path, candidate_digest):
    report = read_json(path / "inceleme.json")
    if type(report.get("surum")) is not int or report["surum"] != 1:
        raise ThesisError("inceleme.json sürümü 1 olmalıdır.")
    required(report, "hakem", "inceleme.json")
    if required(report, "aday_sha256", "inceleme.json").lower() != candidate_digest:
        raise ThesisError("inceleme.json içindeki aday SHA-256 özeti güncel Word dosyasıyla uyuşmuyor.")
    checks = record(report.get("olcutler"), "inceleme.json olcutler")
    details = DETAIL_CHECKS if read_json(path / "kanit.json").get("surum") == 2 else ()
    for key in (*REVIEW_CHECKS, *details):
        check = record(checks.get(key), f"inceleme.json olcutler.{key}")
        required(check, "konum", key)
        required(check, "kanit", key)
        if check.get("sonuc") != "uygun":
            raise ThesisError(f"{key} ölçütü uygun olarak doğrulanmadan inceleme onaylanamaz.")
    if report.get("acik_ciddi_bulgular") != []:
        raise ThesisError("İnceleme onayı için açık ciddi bulgu kalmamalı ve liste boş olmalıdır.")

    from .candidate import audit_candidate

    inspected_digest, findings, warnings = audit_candidate(path)
    if inspected_digest != candidate_digest:
        raise ThesisError("Word adayı inceleme doğrulanırken değişti.")
    if findings:
        raise ThesisError("Word adayını düzeltin. " + findings[0].message())
    if details and warnings:
        resolutions = record(report.get("sayisal_uyari_kararlari"), "inceleme.json sayisal_uyari_kararlari")
        for warning in warnings:
            location = warning.rsplit(" | ", 1)[0]
            required(resolutions, location, "Sayısal uyarının kaynak veya gerekçesi")
