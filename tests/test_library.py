from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlencode
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator
from docx import Document

from thesiscreator import archive, ethics
from thesiscreator.library import Conflict, Library, inventory, pack, unpack
from thesiscreator.library_cli import migrate, plan
from thesiscreator.web import Web


class LibraryTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.database = self.root / "web.db"
        self.library = Library(self.database)
        self.library.add_user("ayse", "örnek-ayşe-parolası")
        self.library.add_user("deniz", "örnek-deniz-parolası")
        self.legacy = self.root / "legacy"
        self.folder = archive.create_thesis("lisans", 2025, "Arşivdeki tez", "Eğitim", ["göç"],
                                            root=self.legacy)
        (self.folder / "kapsam.md").write_text("Özgün kapsam", encoding="utf-8")
        (self.folder / "boş").mkdir()
        (self.folder / "ekler").mkdir()
        (self.folder / "ekler" / "veri.bin").write_bytes(bytes(range(256)))
        (self.folder / "tez-aday.docx").write_bytes(b"migration-test-draft")
        archive.approve(self.folder, "konu", "Öğrenci", "2025-03-03", root=self.legacy)
        self.manifest = plan(self.legacy, "ayse")
        self.result = migrate(self.library, self.manifest)
        self.key = next(iter(self.result["aktarım"].values()))
        self.url = "/tez/" + self.key
        self.origin = "https://tez.example"
        self.app = validator(Web(self.library, self.origin))

    def request(self, path, *, query="", cookie="", data=None, origin=None, content_type=None):
        env = {}
        setup_testing_defaults(env)
        body = data if isinstance(data, bytes) else urlencode(data or {}).encode()
        env.update(PATH_INFO=path, QUERY_STRING=query, HTTP_COOKIE=cookie,
                   REQUEST_METHOD="POST" if data is not None else "GET", CONTENT_LENGTH=str(len(body)),
                   CONTENT_TYPE=content_type or "application/x-www-form-urlencoded", HTTP_ORIGIN=origin or self.origin)
        env["wsgi.input"] = BytesIO(body)
        meta = []
        response = self.app(env, lambda status, headers: meta.extend((status, dict(headers))))
        try:
            return *meta, b"".join(response)
        finally:
            response.close()

    def login(self, name, password):
        status, headers, _ = self.request("/giris", data={"name": name, "password": password})
        self.assertEqual(status, "303 See Other")
        self.assertIn("; Secure", headers["Set-Cookie"])
        return headers["Set-Cookie"].split(";", 1)[0]

    def test_migration_is_byte_exact_repeatable_and_recoverable(self):
        original = inventory(self.folder)
        self.assertEqual(self.result, migrate(self.library, self.manifest))
        self.assertEqual(1, len(self.library.list("ayse")))
        row, data = self.library.read("ayse", self.key)
        self.assertIsNone(row["created"])
        self.assertIsNone(row["updated"])
        with unpack(data) as extracted:
            self.assertEqual(original, inventory(extracted))
            self.assertEqual("protokol", archive.next_gate(archive.state_at(extracted)))
        self.assertEqual(original, inventory(self.folder))
        reassignment = migrate(self.library, plan(self.legacy, "deniz"))
        self.assertIn("hata", next(iter(reassignment["aktarım"].values())))
        self.assertEqual([], self.library.list("deniz"))
        target = self.root / "backup.db"
        with self.library.connect() as source, closing(sqlite3.connect(target)) as destination:
            source.backup(destination)
        restored = Library(target)
        self.assertEqual(data, restored.read("ayse", self.key)[1])
        (self.folder / "kapsam.md").write_text("sonraki düzenleme", encoding="utf-8")
        with self.assertRaises(Conflict):
            migrate(self.library, self.manifest)
        self.assertEqual(data, self.library.read("ayse", self.key)[1])

    def test_web_cannot_list_read_modify_restore_or_download_another_users_thesis(self):
        owner = self.login("ayse", "örnek-ayşe-parolası")
        other = self.login("deniz", "örnek-deniz-parolası")
        self.assertIn("Arşivdeki tez".encode(), self.request("/", cookie=owner)[2])
        self.assertNotIn("Arşivdeki tez".encode(), self.request("/", cookie=other)[2])
        self.assertEqual(b"migration-test-draft", self.request(self.url + "/indir", cookie=owner)[2])
        for suffix in ("", "/indir", "/metin"):
            self.assertEqual("404 Not Found", self.request(self.url + suffix, cookie=other,
                                                          query="dosya=kapsam.md")[0])
        for suffix in ("kaydet", "surum", "durum", "baslik", "aday", "gerial"):
            self.assertEqual("404 Not Found", self.request(self.url + "/" + suffix, cookie=other,
                                                          data={"base": 1, "action": "trash"})[0])
        self.assertEqual("403 Forbidden", self.request(self.url + "/durum", cookie=owner,
                         data={"action": "trash"}, origin="https://external.example")[0])

    def test_two_sessions_autosave_conflict_and_restore(self):
        first = self.login("ayse", "örnek-ayşe-parolası")
        second = self.login("ayse", "örnek-ayşe-parolası")
        fields = {"base": 1, "file": "kapsam.md", "content": "yeni metin", "autosave": 1}
        status, _, body = self.request(self.url + "/kaydet", cookie=first, data=fields)
        self.assertEqual("200 OK", status)
        self.assertEqual(2, json.loads(body)["revision"])
        fields["content"] = "cihazdaki düzenleme"
        self.assertEqual("409 Conflict", self.request(self.url + "/kaydet", cookie=second, data=fields)[0])
        self.assertEqual("yeni metin", json.loads(self.request(
            self.url + "/metin", cookie=second, query="dosya=kapsam.md")[2])["text"])
        self.assertIn("Yeniden değerlendirme".encode(), self.request("/", cookie=second)[2])
        self.assertEqual("303 See Other", self.request(self.url + "/surum", cookie=second,
                                                      data={"base": 2, "revision": 1})[0])
        self.assertEqual([3, 2, 1], [r["number"] for r in self.library.history("ayse", self.key)])
        self.assertNotIn("Yeniden değerlendirme".encode(), self.request("/", cookie=first)[2])

    def test_search_and_lifecycle_with_explicit_purge(self):
        cookie = self.login("ayse", "örnek-ayşe-parolası")
        self.assertIn(self.key.encode(), self.request("/", cookie=cookie, query="q=goc")[2])
        self.assertNotIn(self.key.encode(), self.request("/", cookie=cookie, query="asama=complete")[2])
        for action in ("archive", "trash"):
            self.assertEqual("303 See Other", self.request(self.url + "/durum", cookie=cookie,
                                                          data={"action": action})[0])
            self.assertNotIn(self.key.encode(), self.request("/", cookie=cookie)[2])
        self.assertEqual("404 Not Found", self.request(self.url + "/indir", cookie=cookie)[0])
        self.assertEqual("400 Bad Request", self.request(self.url + "/durum", cookie=cookie,
                                                        data={"action": "purge"})[0])
        self.assertEqual("303 See Other", self.request(self.url + "/durum", cookie=cookie,
                         data={"action": "purge", "confirm": 1})[0])
        self.assertEqual("404 Not Found", self.request(self.url, cookie=cookie)[0])

    def test_new_published_thesis_uses_existing_workflow(self):
        cookie = self.login("deniz", "örnek-deniz-parolası")
        status, headers, _ = self.request("/yeni", cookie=cookie, data={
            "title": "Yayımlanmış araştırma", "department": "Sosyoloji", "year": 2026,
            "level": "doktora", "institution": "Örnek", "language": "Türkçe", "published": 1})
        self.assertEqual("303 See Other", status)
        key = headers["Location"].rsplit("/", 1)[1]
        row, data = self.library.read("deniz", key)
        self.assertIsNotNone(row["created"])
        with unpack(data) as folder:
            self.assertTrue(archive.uses_published_evidence(folder))
            self.assertTrue((folder / "kanit.json").is_file())
            self.assertEqual("konu", archive.next_gate(archive.state_at(folder)))

    def test_pdf_export_passes_the_selected_word_bytes_to_converter(self):
        self.app = validator(Web(self.library, self.origin, converter="test-soffice"))
        cookie = self.login("ayse", "örnek-ayşe-parolası")
        row, data = self.library.read("ayse", self.key)
        with unpack(data) as folder:
            candidate = folder / "tez-aday.docx"
            document = Document()
            document.add_paragraph("Örnek Word adayı")
            document.save(candidate)
            expected = candidate.read_bytes()
            self.library.save("ayse", self.key, row["head"], pack(folder)[0])

        def convert(arguments, **options):
            self.assertTrue(options["check"])
            source = Path(arguments[-1])
            self.assertEqual(expected, source.read_bytes())
            source.with_suffix(".pdf").write_bytes(b"%PDF-1.7\n%%EOF\n")

        with patch("thesiscreator.web.subprocess.run", side_effect=convert):
            status, headers, data = self.request(self.url + "/indir", cookie=cookie, query="format=pdf")
        self.assertEqual(("200 OK", "application/pdf", b"%PDF-1.7\n%%EOF\n"),
                         (status, headers["Content-Type"], data))

        def convert_incomplete(arguments, **options):
            Path(arguments[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.7\n")

        with patch("thesiscreator.web.subprocess.run", side_effect=convert_incomplete):
            status, headers, _ = self.request(self.url + "/indir", cookie=cookie, query="format=pdf")
        self.assertEqual("400 Bad Request", status)
        self.assertNotIn("Content-Disposition", headers)

    def test_historical_preview_and_download_do_not_change_head(self):
        owner = self.login("ayse", "örnek-ayşe-parolası")
        other = self.login("deniz", "örnek-deniz-parolası")
        _, original = self.library.read("ayse", self.key)
        with unpack(original) as folder:
            (folder / "kapsam.md").write_text("<script>Yeni kapsam</script>", encoding="utf-8")
            (folder / "tez-aday.docx").write_bytes(b"new-version-draft")
            self.library.save("ayse", self.key, 1, pack(folder)[0])
        preview = self.url + "/surum"
        download = self.url + "/indir"
        status, _, body = self.request(preview, cookie=owner, query="surum=1&dosya=kapsam.md")
        self.assertEqual("200 OK", status)
        self.assertIn("Özgün kapsam".encode(), body)
        self.assertIn(b"&lt;script&gt;Yeni kapsam&lt;/script&gt;", body)
        self.assertNotIn(b'id="editor"', body)
        self.assertEqual(b"migration-test-draft", self.request(download, cookie=owner, query="surum=1")[2])
        self.assertEqual(b"new-version-draft", self.request(download, cookie=owner)[2])
        self.assertEqual([2, 1], [r["number"] for r in self.library.history("ayse", self.key)])
        for endpoint in (preview, download):
            self.assertEqual("404 Not Found", self.request(endpoint, cookie=other, query="surum=1")[0])
            self.assertEqual("404 Not Found", self.request(endpoint, cookie=owner, query="surum=99")[0])
        self.library.lifecycle("ayse", self.key, "trash")
        self.assertEqual("404 Not Found", self.request(preview, cookie=owner, query="surum=1")[0])

    def test_advisor_requires_grant_cannot_download_raw_and_cannot_approve_stale_revision(self):
        owner = self.login("ayse", "örnek-ayşe-parolası")
        advisor = self.login("deniz", "örnek-deniz-parolası")
        route = "/danisman/" + self.key
        self.assertEqual("404 Not Found", self.request(route, cookie=advisor)[0])
        self.assertEqual("303 See Other", self.request(self.url + "/paylas", cookie=owner,
                         data={"izin": "ver", "danisman": "deniz"})[0])
        self.assertEqual("200 OK", self.request(route, cookie=advisor)[0])
        self.assertEqual("404 Not Found", self.request(self.url + "/arsiv", cookie=advisor)[0])
        self.assertEqual("303 See Other", self.request(route, cookie=advisor,
                         data={"revision": 1, "decision": "onay", "note": "<script>Test</script>"})[0])
        self.assertIn(b"&lt;script&gt;Test&lt;/script&gt;", self.request(self.url, cookie=owner)[2])
        self.request(self.url + "/kaydet", cookie=owner, data={"base": 1, "file": "kapsam.md", "content": "Değişti"})
        self.assertEqual("409 Conflict", self.request(route, cookie=advisor,
                         data={"revision": 1, "decision": "onay", "note": "Güncel değil"})[0])
        self.request(self.url + "/paylas", cookie=owner, data={"izin": "kaldir", "danisman": "deniz"})
        self.assertEqual("404 Not Found", self.request(route, cookie=advisor)[0])
        self.assertEqual(1, len(self.library.advisor_feedback("ayse", self.key)[1]))

    def test_academic_panel_prioritizes_open_blockers_and_separates_closed_findings(self):
        owner = self.login("ayse", "örnek-ayşe-parolası")
        path = self.url + "/etik"
        with patch("thesiscreator.web.ethics.enabled", return_value=False):
            original = self.request(path, cookie=owner)[2]
        self.assertIn("Akademik kayıt etkinleştirilmemiş".encode(), original)
        result = ethics.evaluate(self.folder)
        result["bulgular"] = [
            ethics.Finding("dusuk", "Düşük örnek", "Diğer bulgu", "Kaydı gözden geçir."),
            ethics.Finding("kritik", "Kapalı örnek", "Giderilmiş bulgu", "Çözüm belgelendi.", "giderildi"),
            ethics.Finding("kritik", "<Kritik örnek>", "Engelleyici bulgu", "Kanıt sun."),
        ]
        result["hazir"] = False
        with patch("thesiscreator.web.ethics.evaluate", return_value=result), patch(
            "thesiscreator.web.ethics.enabled", return_value=True
        ):
            status, _, body = self.request(path, cookie=owner)
        self.assertEqual("200 OK", status)
        text = body.decode()
        self.assertIn("<dt>Açık kritik bulgu</dt><dd>1</dd>", text)
        self.assertIn("<dt>Diğer açık bulgular</dt><dd>1</dd>", text)
        self.assertLess(text.index("&lt;Kritik örnek&gt;"), text.index("Düşük örnek"))
        self.assertLess(text.index("Düşük örnek"), text.index("Kapalı örnek"))
        self.assertIn("Akademik kayıt dosyasını aç", text)

    def test_private_document_upload_and_safe_report_exports(self):
        owner = self.login("ayse", "örnek-ayşe-parolası")
        other = self.login("deniz", "örnek-deniz-parolası")
        document = Document()
        document.add_paragraph("<script>Yapay zekâ politika girdisi</script>")
        output = BytesIO()
        document.save(output)
        boundary = b"--thesis-boundary"
        rows = [
            b'Content-Disposition: form-data; name="base"\r\n\r\n1',
            b'Content-Disposition: form-data; name="tur"\r\n\r\nkilavuz',
            b'Content-Disposition: form-data; name="belge"; filename="rule.docx"\r\n\r\n' + output.getvalue(),
        ]
        data = b"".join(boundary + b"\r\n" + item + b"\r\n" for item in rows) + boundary + b"--\r\n"
        url = self.url + "/belge"
        headers = "multipart/form-data; boundary=thesis-boundary"
        self.assertEqual("404 Not Found", self.request(url, cookie=other, data=data, content_type=headers)[0])
        self.assertEqual("303 See Other", self.request(url, cookie=owner, data=data, content_type=headers)[0])
        _, content = self.library.read("ayse", self.key)
        with unpack(content) as folder:
            filename = next((folder / "belgeler").glob("*.txt")).name
        self.assertIn(b"&lt;script&gt;", self.request(url, cookie=owner, query="dosya=" + filename)[2])
        for path in (url, self.url + "/rapor", self.url + "/etik", self.url + "/arsiv"):
            self.assertEqual("404 Not Found", self.request(path, cookie=other, query="dosya=" + filename)[0])
        status, _, report = self.request(self.url + "/rapor", cookie=owner, query="format=pdf")
        self.assertEqual("200 OK", status)
        self.assertTrue(report.startswith(b"%PDF-"))
