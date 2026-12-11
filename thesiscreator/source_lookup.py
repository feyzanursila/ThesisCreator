"""Opt-in Crossref public DOI metadata. No thesis content leaves the workspace."""
from datetime import datetime, timezone
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import archive, ethics


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def query(doi, opener=None):
    if not isinstance(doi, str) or not ethics.DOI.fullmatch(doi) or len(doi) > 512:
        raise ValueError("Yalnız geçerli biçimdeki açık DOI gönderilebilir.")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    url = "https://api.crossref.org/works/" + quote(doi, safe="")
    result = {"doi": doi, "kontrol": stamp, "saglayici": "Crossref", "url": url}
    opener = opener or build_opener(NoRedirect())
    try:
        request = Request(url, headers={"Accept": "application/json", "User-Agent": "ThesisCreator/1.0"})
        with opener.open(request, timeout=8) as response:
            data = response.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError("Metadata yanıtı çok büyük.")
        item = json.loads(data)["message"]
        if not isinstance(item, dict) or str(item.get("DOI", "")).casefold() != doi.casefold():
            raise ValueError("Metadata DOI eşleşmedi.")
        authors = [" ".join(str(row.get(key, "")) for key in ("given", "family")).strip()
                   or str(row.get("name", "")) for row in item.get("author", []) if isinstance(row, dict)]
        dates = item.get("issued", {}).get("date-parts", [[]])
        changes = [row for row in item.get("updated-by", []) if isinstance(row, dict)]
        statuses = [str(row.get("type", "")).casefold() for row in changes]
        result.update({
            "durum": "geri_cekildi" if "retraction" in statuses else "metadata_bulundu",
            "baslik": next(iter(item.get("title", [])), ""),
            "yazarlar": authors, "yil": str(dates[0][0]) if dates and dates[0] else "",
            "yayin": next(iter(item.get("container-title", [])), "") or item.get("publisher", ""),
            "isbn": item.get("ISBN", []), "yayin_turu": item.get("type", ""),
            "guncellemeler": [{"tur": row.get("type", ""), "doi": row.get("DOI", "")} for row in changes],
            "not": "Metadata tam metin desteğini veya geri çekilmediğini tek başına doğrulamaz.",
        })
    except HTTPError as error:
        result.update(durum="bulunamadi" if error.code == 404 else "servis_kullanilamiyor", http=error.code)
    except (OSError, URLError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        result.update(durum="servis_kullanilamiyor")
    return result


def verify_doi(folder, source_key, root):
    sources = archive.validate_evidence_table(folder / "kaynaklar.tsv", archive.TABLE_HEADERS["kaynaklar.tsv"])
    if source_key not in sources:
        raise ValueError("Kaynak kimliği mevcut tabloda bulunamadı.")
    path = folder / ethics.FILES[0]
    dossier = archive.read_json(path)
    reviews = ethics.object_at(dossier, "kaynaklar")
    source = ethics.object_at(reviews, source_key)
    doi = source.get("doi") or sources[source_key]["doi_veya_url"].removeprefix("https://doi.org/")
    result = query(doi)
    with archive.archive_lock(root):
        if archive.read_json(path) != dossier:
            raise ValueError("Kayıt sorgu sırasında değişti. Yeniden deneyin.")
        # A transient network failure cannot erase a known retraction.
        previous = ethics.object_at(source, "otomatik")
        if previous.get("durum") == "geri_cekildi" and result["durum"] != "geri_cekildi":
            source["son_sorgu"] = result
        else:
            source["otomatik"] = result
        reviews[source_key] = source
        dossier["kaynaklar"] = reviews
        archive.write_json(path, dossier)
    return result
