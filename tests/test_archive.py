from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from thesiscreator import archive


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "tezler"

    def register(self, title="Okul aidiyeti", level="lisans", year=2025, **kwargs):
        return archive.create_thesis(level, year, title, "Eğitim Bilimleri", root=self.root, academic=False, **kwargs)

    def approve(self, path, gate):
        archive.approve(path, gate, "Örnek Öğrenci", "2026-11-23", root=self.root)

    def prepare(self, path, gate):
        for name in archive.GATES[gate]:
            target = path / name
            if target.exists():
                continue
            if name.endswith(".json"):
                archive.write_json(target, {"ornek": True})
            elif name.endswith(".docx"):
                with ZipFile(target, "w") as package:
                    package.writestr("[Content_Types].xml", "<Types/>")
                    package.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
            elif name in archive.TABLE_HEADERS:
                columns = archive.TABLE_HEADERS[name]
                target.write_text("\t".join(columns) + "\n" + "\t".join(["örnek"] * len(columns)), encoding="utf-8")
            else:
                target.write_text("Örnek çalışma kaydı", encoding="utf-8")

    def test_creates_findable_thesis_and_year_card(self):
        self.assertEqual(archive.catalogue(self.root), [])
        path = self.register()
        self.assertTrue((path.parent / "KUNYE.md").is_file())
        entry = archive.catalogue(self.root)[0]
        self.assertEqual(entry.key, "lisans/2025/tez-okul-aidiyeti")
        self.assertEqual(archive.thesis_path(path, self.root), path.resolve())
        self.assertEqual(archive.next_gate(archive.state_at(path)), "konu")
        self.assertFalse((path / "tez.json").exists())

    def test_search_across_years_and_levels_with_turkish_title(self):
        original = self.register("İş yerinde güven", year=2024)
        matches = archive.find_matches("is yerinde guven", root=self.root)
        key = matches[0][2].key
        self.assertEqual(matches[0][2].path, original)
        with self.assertRaisesRegex(archive.ThesisError, key):
            self.register("İş yerinde Güven", level="doktora", year=2026)
        with self.assertRaisesRegex(archive.ThesisError, "--gerekce"):
            self.register("İş yerinde Güven", level="doktora", year=2026, accepted=[key])
        new = self.register("İş yerinde Güven", level="doktora", year=2026, accepted=[key],
                            reason="Öğrenci yeni bir örnekleme çerçevesi ile devam etmeyi seçti.")
        self.assertNotEqual(new, original)
        meta = archive.read_json(new / "KUNYE.json")
        self.assertEqual(meta["benzerlik_karari"]["eslesmeler"], [key])

    def test_search_uses_kunyes_and_common_tags(self):
        path = self.register("Lise eşiği", tags=["aidiyet", "öğrenci geçişi"])
        (path / "tez.json").write_bytes(b"\xff")
        entries = archive.find_matches("Geçiş deneyimi", ["aidiyet"], "Eğitim Bilimleri", self.root)
        self.assertEqual(len(entries), 1)
        self.assertIn("Ortak etiketler", entries[0][1])
        self.assertEqual(archive.find_matches("Geçiş deneyimi", ["aidiyet"], "Felsefe", self.root), [])

    def test_malformed_catalogue_blocks_new_registration(self):
        path = self.register()
        (path / "KUNYE.json").write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(archive.ThesisError, "KUNYE.json"):
            self.register("Farklı çalışma", level="doktora")
        self.assertEqual(list((self.root / "doktora").glob("*")), [])

    def test_gate_checks_order_required_files_date_and_candidate(self):
        path = self.register()
        with self.assertRaisesRegex(archive.ThesisError, "Sıradaki aşama: konu"):
            self.approve(path, "protokol")
        with self.assertRaisesRegex(archive.ThesisError, "kapsam.md"):
            self.approve(path, "konu")
        self.prepare(path, "konu")
        with self.assertRaisesRegex(archive.ThesisError, "tarih"):
            archive.approve(path, "konu", "Öğrenci", "2026-02-30", self.root)
        for gate in ("konu", "protokol", "kanit"):
            self.prepare(path, gate)
            self.approve(path, gate)
        self.prepare(path, "inceleme")
        (path / "tez-aday.docx").write_bytes(b"broken")
        with self.assertRaisesRegex(archive.ThesisError, "geçerli bir Word"):
            self.approve(path, "inceleme")

    def test_tampering_requires_reopening_dependent_approvals(self):
        path = self.register()
        for gate in ("konu", "protokol"):
            self.prepare(path, gate)
            self.approve(path, gate)
        (path / "kapsam.md").write_text("Değişen araştırma sorusu", encoding="utf-8")
        self.assertEqual(archive.first_changed(path, archive.state_at(path)), ("konu", "kapsam.md"))
        with self.assertRaisesRegex(archive.ThesisError, "gerial"):
            self.prepare(path, "kanit")
            self.approve(path, "kanit")
        archive.reopen(path, "konu", "Yeni kapsam kararı", self.root)
        state = archive.state_at(path)
        self.assertEqual(archive.next_gate(state), "konu")
        self.assertEqual(len(state["gecmis"][0]["onaylar"]), 2)
        self.assertEqual(state["gecmis"][0]["gerekce"], "Yeni kapsam kararı")

    def test_evidence_gate_rejects_empty_or_duplicate_records(self):
        path = self.register()
        for gate in ("konu", "protokol"):
            self.prepare(path, gate)
            self.approve(path, gate)
        self.prepare(path, "kanit")
        matrix = path / "iddia-kanit.tsv"
        contents = matrix.read_text(encoding="utf-8")
        header, row = contents.splitlines()
        matrix.write_text(header, encoding="utf-8")
        with self.assertRaisesRegex(archive.ThesisError, "en az bir kanıt"):
            self.approve(path, "kanit")
        matrix.write_text("\n".join([header, row, row]), encoding="utf-8")
        with self.assertRaisesRegex(archive.ThesisError, "yinelenen kimlik"):
            self.approve(path, "kanit")

    def test_delivery_reuses_approved_candidate_and_preserves_previous_output(self):
        path = self.register()
        for gate in archive.GATES:
            self.prepare(path, gate)
            if gate != "teslim":
                self.approve(path, gate)
        # Represent a final approval issued by an earlier installed version.
        state = archive.state_at(path)
        state["onaylar"].append({"asama": "teslim", "kisi": "Örnek Öğrenci", "tarih": "2026-11-23",
                                 "dosyalar": archive.snapshot(path, "teslim")})
        archive.write_json(path / "durum.json", state)
        candidate = path / "tez-aday.docx"
        output = archive.deliver(path, self.root)
        approved = output.read_bytes()
        self.assertEqual(approved, candidate.read_bytes())
        candidate.write_bytes(b"unreviewed")
        with self.assertRaisesRegex(archive.ThesisError, "gerial"):
            archive.deliver(path, self.root)
        self.assertEqual(output.read_bytes(), approved)
