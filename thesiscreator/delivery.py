from .archive import ThesisError, read_json
from .published import record, required


DELIVERY_CHECKS = ("kurum_bicimi", "word_alanlari", "sayfa_duzeni", "kaynaklar_ve_ekler")


def verify_delivery(path, candidate_digest):
    report = read_json(path / "dogrulama.json")
    if type(report.get("surum")) is not int or report["surum"] != 1:
        raise ThesisError("dogrulama.json sürümü 1 olmalıdır.")
    required(report, "dogrulayici", "dogrulama.json")
    if required(report, "aday_sha256", "dogrulama.json").lower() != candidate_digest:
        raise ThesisError("dogrulama.json içindeki aday SHA-256 özeti güncel Word dosyasıyla uyuşmuyor.")
    guide = record(report.get("kilavuz"), "dogrulama.json kilavuz")
    source = required(guide, "kaynak", "dogrulama.json kilavuz")
    version = required(guide, "surum", "dogrulama.json kilavuz")
    required(guide, "konum", "dogrulama.json kilavuz")
    profile = read_json(path / "bicim.json")
    if (required(profile, "durum", "bicim.json").casefold() == "taslak"
        or source != required(profile, "kilavuz", "bicim.json")):
        raise ThesisError("Teslim doğrulamasındaki kılavuz, teyit edilmiş bicim.json kaynağıyla eşleşmelidir.")
    if version != required(profile, "kilavuz_surumu", "bicim.json"):
        raise ThesisError("Teslim doğrulamasındaki kılavuz sürümü, onaylı bicim.json sürümüyle eşleşmelidir.")

    total = report.get("sayfa_sayisi")
    pages = report.get("incelenen_sayfalar")
    if (
        type(total) is not int or total < 1 or not isinstance(pages, list) or len(pages) != total
        or any(type(page) is not int or page != number for number, page in enumerate(pages, 1))
    ):
        raise ThesisError("dogrulama.json içine sayfa sayısını ve 1’den son sayfaya kadar incelenen sayfaları yazın.")
    checks = record(report.get("olcutler"), "dogrulama.json olcutler")
    for key in DELIVERY_CHECKS:
        check = record(checks.get(key), f"dogrulama.json olcutler.{key}")
        for field in ("dayanak", "konum", "kanit"):
            required(check, field, key)
        if check.get("sonuc") != "uygun":
            raise ThesisError(f"{key} ölçütü uygun olarak doğrulanmadan teslim onaylanamaz.")
    if report.get("acik_bulgular") != []:
        raise ThesisError("Teslim onayı için açık bulgu listesi boş olmalıdır.")
