from contextlib import contextmanager
import csv
from dataclasses import dataclass
from datetime import date
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata
from zipfile import BadZipFile, ZipFile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "tezler"
LEVELS = {"lisans": "Lisans", "yuksek-lisans": "Yüksek lisans", "doktora": "Doktora"}
GATES = {
    "konu": ("KUNYE.json", "kapsam.md"),
    "protokol": ("protokol.md", "bicim.json"),
    "kanit": ("arama-gunlugu.md", "kaynaklar.tsv", "analiz.md", "iddia-kanit.tsv"),
    "inceleme": ("tez.json", "tez-aday.docx", "inceleme.md"),
    "teslim": ("dogrulama.md", "tez-aday.docx"),
}
PUBLISHED_FILES = {
    "kanit": ("kanit.json",), "inceleme": ("inceleme.json",), "teslim": ("dogrulama.json",),
}
YEAR = re.compile(r"[1-9][0-9]{3}")
STOP_WORDS = set("ve ile bir için üzerine ilişkin in of and the on".split())
TABLE_HEADERS = {
    "kaynaklar.tsv": "kaynak_id yazar yil baslik yayin doi_veya_url erisim_tarihi durum yontem ana_bulgu sinir".split(),
    "iddia-kanit.tsv": "iddia_id bolum iddia kaynak_veya_analiz_id konum destek_siniri durum".split(),
}


class ThesisError(ValueError):
    pass


def read_json(path):
    try:
        with path.open(encoding="utf-8-sig") as source:
            content = json.load(source)
    except (OSError, ValueError) as error:
        raise ThesisError(f"{path} okunamadı. Dosyanın yolunu ve JSON biçimini kontrol edin.") from error
    if not isinstance(content, dict):
        raise ThesisError(f"{path} bir JSON nesnesi olmalıdır.")
    return content


@contextmanager
def atomic_target(path):
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=path.suffix, delete=False) as temp:
        target = Path(temp.name)
    try:
        yield target
        target.replace(path)
    finally:
        target.unlink(missing_ok=True)


def write_json(path, content):
    with atomic_target(path) as temp:
        temp.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


@contextmanager
def archive_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".tezkatalog-kilit"
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise ThesisError("Katalogda başka bir yazma işlemi var. İşlem bitince yeniden deneyin. "
                          "İşlem kesildiyse etkin yazıcı olmadığını doğrulayıp kilit klasörünü kaldırın.") from error
    try:
        yield
    finally:
        lock.rmdir()


def normalize(text):
    folded = unicodedata.normalize("NFKD", text.casefold().replace("ı", "i"))
    stripped = "".join(char for char in folded if not unicodedata.combining(char))
    return " ".join(re.findall(r"[^\W_]+", stripped))


def tokens(text):
    return set(normalize(text).split()) - STOP_WORDS


@dataclass(frozen=True)
class Entry:
    path: Path
    meta: dict

    @property
    def key(self):
        return f"{self.meta['seviye']}/{self.meta['yil']}/{self.meta['kimlik']}"


def catalogue(root=ARCHIVE):
    entries = []
    for level in LEVELS:
        directory = root / level
        if not directory.exists():
            continue
        for year in sorted(directory.iterdir()):
            if not YEAR.fullmatch(year.name) or not year.is_dir() or year.is_symlink():
                continue
            for thesis in sorted(year.iterdir()):
                if not thesis.is_dir() or thesis.is_symlink() or thesis.name.startswith("."):
                    continue
                path = thesis / "KUNYE.json"
                meta = read_json(path)
                required = ("kimlik", "baslik", "bolum", "seviye")
                if (
                    any(not isinstance(meta.get(key), str) or not meta[key].strip() for key in required)
                    or meta["seviye"] != level
                    or meta.get("yil") != int(year.name)
                    or meta["kimlik"] != thesis.name
                    or not isinstance(meta.get("etiketler"), list)
                    or not all(isinstance(tag, str) for tag in meta["etiketler"])
                ):
                    raise ThesisError(f"Künye alanları dizinle uyuşmuyor veya eksik: {path}")
                entries.append(Entry(thesis, meta))
    return entries


def find_matches(title, tags=(), department="", root=ARCHIVE):
    query = tokens(title)
    tag_query = {normalize(tag) for tag in tags if normalize(tag)}
    results = []
    for entry in catalogue(root):
        meta = entry.meta
        existing = tokens(meta["baslik"])
        overlap = len(existing & query) / max(len(existing | query), 1)
        common_tags = tag_query & {normalize(tag) for tag in meta["etiketler"]}
        same_department = bool(department and normalize(department) == normalize(meta["bolum"]))
        if normalize(title) and normalize(title) == normalize(meta["baslik"]):
            results.append((100, "Başlık eşleşiyor", entry))
        elif len(query & existing) >= 2 and overlap >= 0.45:
            results.append((round(overlap * 90), "Başlık terimleri yakın", entry))
        elif len(common_tags) >= 2 or (common_tags and same_department):
            results.append((45, "Ortak etiketler: " + ", ".join(sorted(common_tags)), entry))
    return sorted(results, key=lambda result: (-result[0], result[2].key))


def create_thesis(level, year, title, department, tags=(), accepted=(), reason="", root=ARCHIVE,
                  *, institution="", language="", summary="", published=False, academic=True):
    title, department = title.strip(), department.strip()
    tags = list(dict.fromkeys(tag.strip() for tag in tags if tag.strip()))
    if level not in LEVELS or not YEAR.fullmatch(str(year)) or not normalize(title) or not department:
        raise ThesisError("Seviye, dört basamaklı yıl, başlık ve bölüm zorunludur.")
    with archive_lock(root):
        matches = find_matches(title, tags, department, root)
        keys = {entry.key for _, _, entry in matches}
        if keys != set(accepted) or (keys and not reason.strip()):
            listing = ", ".join(f"{entry.key} ({entry.meta['baslik']}; {note})" for _, note, entry in matches)
            raise ThesisError("Eşleşme kararını gözden geçirin. Açık onay sonrası her eşleşmeyi "
                              f"--benzer ve kararı --gerekce ile verin. Kayıtlar: {listing or 'yok'}")
        year_dir = root / level / str(year)
        year_dir.mkdir(parents=True, exist_ok=True)
        year_index = year_dir / "KUNYE.md"
        if not year_index.exists():
            year_index.write_text(
                f"# {year} {LEVELS[level]} tezleri\n\n"
                "Bu yılın tezleri alt klasörlerdeki KUNYE.json dosyalarından listelenir.\n",
                encoding="utf-8",
            )
        # An ASCII slug keeps command and Word paths portable across hosts.
        slug = re.sub(r"[^a-z0-9]+", "-", normalize(title)).strip("-")[:64].rstrip("-") or "tez"
        key = f"tez-{slug}"
        target = year_dir / key
        sequence = 2
        while target.exists():
            target = year_dir / f"{key}-{sequence}"
            sequence += 1
        metadata = {
            "kimlik": target.name, "baslik": title, "bolum": department,
            "kurum": institution.strip(), "dil": language.strip(), "ozet": summary.strip(),
            "seviye": level, "yil": year, "etiketler": tags,
            "benzerlik_karari": {"eslesmeler": sorted(keys), "gerekce": reason.strip()} if keys else None,
        }
        if published:
            metadata["yayinlanmis_veri"] = True
            metadata["teslim_dogrulama_surumu"] = 1
        if academic:
            metadata["akademik_guvenilirlik"] = 1
        with tempfile.TemporaryDirectory(dir=year_dir, prefix=".yeni-") as scratch:
            payload = Path(scratch) / "tez"
            payload.mkdir()
            write_json(payload / "KUNYE.json", metadata)
            state = {"onaylar": []} if published else {"onaylar": [], "gecmis": []}
            write_json(payload / "durum.json", state)
            shutil.copyfile(ROOT / "sablonlar" / "bicim.json", payload / "bicim.json")
            if academic:
                from .ethics import FILES

                for name in (FILES[0], FILES[2]):
                    shutil.copyfile(ROOT / "sablonlar" / name, payload / name)
                write_json(payload / FILES[1], {"olaylar": []})
            if published:
                for filenames in PUBLISHED_FILES.values():
                    for filename in filenames:
                        shutil.copyfile(ROOT / "sablonlar" / filename, payload / filename)
            payload.rename(target)
        return target


def thesis_path(raw, root=ARCHIVE):
    path = Path(raw).resolve()
    try:
        level, year, _ = path.relative_to(root.resolve()).parts
    except ValueError as error:
        raise ThesisError("Katalogdaki tez yolunu kullanın.") from error
    if level not in LEVELS or not YEAR.fullmatch(year) or not (path / "KUNYE.json").is_file():
        raise ThesisError(f"Tez künyesi bulunamadı: {path}")
    return path


def uses_published_evidence(path):
    return read_json(path / "KUNYE.json").get("yayinlanmis_veri") is True


def gate_files(gate, published, academic=False):
    files = GATES[gate] + (PUBLISHED_FILES.get(gate, ()) if published else ())
    if academic and gate == "teslim":
        from .ethics import FILES

        files += FILES
    return files


def state_at(path):
    from .ethics import enabled

    state = read_json(path / "durum.json")
    approvals = state.get("onaylar")
    meta = read_json(path / "KUNYE.json")
    published = meta.get("yayinlanmis_veri") is True
    academic = enabled(path)
    history = state.get("gecmis", [] if published else None)
    if not isinstance(approvals, list) or not isinstance(history, list):
        raise ThesisError("durum.json onaylar ve geçmiş listelerini içermelidir.")
    if any(not isinstance(item, dict) for item in approvals):
        raise ThesisError("durum.json içindeki onay kayıtları okunamadı.")
    if [item.get("asama") for item in approvals] != list(GATES)[:len(approvals)]:
        raise ThesisError("durum.json içindeki onay sırası geçersiz.")
    for item in approvals:
        stage = item["asama"]
        expected = set(gate_files(stage, published, academic))
        # Completed records from before structured delivery retain their approval.
        previous_delivery = stage == "teslim" and published and "teslim_dogrulama_surumu" not in meta
        if (
            not isinstance(item.get("kisi"), str) or not item["kisi"].strip()
            or not isinstance(item.get("tarih"), str)
            or not isinstance(item.get("dosyalar"), dict)
            or (set(item["dosyalar"]) != expected
                and not (previous_delivery and set(item["dosyalar"]) == set(GATES[stage])))
        ):
            raise ThesisError(f"Onay kaydı eksik: {item['asama']}")
    return state


def next_gate(state):
    remaining = list(GATES)[len(state["onaylar"]):]
    return remaining[0] if remaining else None


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def first_changed(path, state):
    for approval in state["onaylar"]:
        for name, checksum in approval["dosyalar"].items():
            artifact = path / name
            if not artifact.is_file() or digest(artifact) != checksum:
                return approval["asama"], name
    return None


def require_unchanged(path, state):
    changed = first_changed(path, state)
    if changed:
        gate, name = changed
        raise ThesisError(f"Onaylı {name} değişmiş veya yerinde yok. '{gate}' aşamasını gerial ile açın.")


def snapshot(path, gate):
    from . import ethics

    result = {}
    published = uses_published_evidence(path)
    academic = ethics.enabled(path)
    for name in gate_files(gate, published, academic):
        artifact = path / name
        if not artifact.is_file() or artifact.stat().st_size == 0:
            raise ThesisError(f"{gate} aşamasının dosyası eksik veya boş: {name}")
        if artifact.suffix in {".md", ".tsv"} and not artifact.read_text(encoding="utf-8-sig").strip():
            raise ThesisError(f"{gate} aşamasının dosyası boş: {name}")
        if artifact.suffix == ".json":
            read_json(artifact)
        if name in TABLE_HEADERS:
            validate_evidence_table(artifact, TABLE_HEADERS[name])
        result[name] = digest(artifact)
    if gate == "inceleme":
        try:
            with ZipFile(path / "tez-aday.docx") as package:
                names = set(package.namelist())
                if not {"word/document.xml", "[Content_Types].xml"} <= names or package.testzip():
                    raise BadZipFile
                root = ET.fromstring(package.read("word/document.xml"))
                if root.tag != "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document":
                    raise BadZipFile
        except (BadZipFile, ET.ParseError) as error:
            raise ThesisError("tez-aday.docx geçerli bir Word dosyası olmalıdır.") from error
    if published and gate == "kanit":
        from .published import read_evidence

        read_evidence(path)
    if published and gate == "inceleme":
        from .published import verify_review

        verify_review(path, result["tez-aday.docx"])
    if published and gate == "teslim":
        from .delivery import verify_delivery

        verify_delivery(path, result["tez-aday.docx"])
    if academic and gate == "teslim":
        ethics.require_ready(path)
    return result


def validate_evidence_table(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.reader(source, delimiter="\t")
        if next(rows, None) != columns:
            raise ThesisError(f"{path.name} sütunları tez dosyaları şablonuyla uyuşmuyor.")
        records = {}
        for index, row in enumerate(rows, start=2):
            if not row or not any(value.strip() for value in row):
                continue
            if len(row) != len(columns) or not row[0].strip() or not row[3 if columns[0] == "kaynak_id" else 2].strip():
                raise ThesisError(f"{path.name} satır {index}: kimlik, başlık/iddia ve sütun sayısını kontrol edin.")
            identifier = row[0].strip()
            if identifier in records:
                raise ThesisError(f"{path.name} satır {index}: yinelenen kimlik {identifier}.")
            records[identifier] = dict(zip(columns, (value.strip() for value in row), strict=True))
        if not records:
            raise ThesisError(f"{path.name} en az bir kanıt kaydı içermelidir.")
        return records


def approve(path, gate, person, on_date, root=ARCHIVE):
    try:
        approved_date = date.fromisoformat(on_date).isoformat()
    except ValueError as error:
        raise ThesisError("Onay tarihini YYYY-AA-GG biçiminde girin.") from error
    if approved_date != on_date or not person.strip():
        raise ThesisError("Onaylayan adını ve tarihi YYYY-AA-GG biçiminde girin.")
    with archive_lock(root):
        state = state_at(path)
        require_unchanged(path, state)
        expected = next_gate(state)
        if gate != expected:
            raise ThesisError(f"Sıradaki aşama: {expected or 'onaylar tamamlandı'}.")
        files = snapshot(path, gate)
        if gate == "teslim":
            from .ethics import enabled

            if not enabled(path):
                raise ThesisError("Yeni teslim onayı için önce etik-baslat komutunu çalıştırın.")
        state["onaylar"].append({
            "asama": gate, "kisi": person.strip(), "tarih": approved_date,
            "dosyalar": files,
        })
        write_json(path / "durum.json", state)


def reopen(path, gate, reason, root=ARCHIVE):
    if not reason.strip():
        raise ThesisError("Aşamayı açma gerekçesi zorunludur.")
    with archive_lock(root):
        state = state_at(path)
        start = list(GATES).index(gate)
        if start >= len(state["onaylar"]):
            raise ThesisError(f"{gate} aşaması zaten onaylanmamış.")
        if not uses_published_evidence(path):
            state["gecmis"].append({"gerekce": reason.strip(), "onaylar": state["onaylar"][start:]})
        state["onaylar"] = state["onaylar"][:start]
        write_json(path / "durum.json", state)


def deliver(path, root=ARCHIVE):
    from . import ethics

    with archive_lock(root):
        state = state_at(path)
        require_unchanged(path, state)
        if next_gate(state):
            raise ThesisError(f"Teslim için kalan ilk onay: {next_gate(state)}.")
        if ethics.enabled(path):
            ethics.require_ready(path)
        approved = state["onaylar"][-1]["dosyalar"]["tez-aday.docx"]
        output = path / "cikti" / "tez.docx"
        output.parent.mkdir(exist_ok=True)
        with atomic_target(output) as temp:
            shutil.copyfile(path / "tez-aday.docx", temp)
            if digest(temp) != approved:
                raise ThesisError("Word adayı kopyalanırken değişti. Adayı ve onayları kontrol edin.")
        return output
