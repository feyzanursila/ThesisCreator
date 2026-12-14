from copy import deepcopy
import csv
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from docx import Document
from docx.oxml.ns import qn

from thesiscreator import archive
from thesiscreator.__main__ import build_candidate, main, parser
from thesiscreator.candidate import audit_candidate


class PublishedWorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "tezler"
        self.path = archive.create_thesis(
            "lisans", 2026, "Örnek kullanım farkları", "Örnek bölüm",
            root=self.root, published=True, academic=False,
        )
        for name in ("kapsam.md", "protokol.md", "analiz.md", "arama-gunlugu.md"):
            (self.path / name).write_text("Sentetik test kaydı", encoding="utf-8")
        profile_path = self.path / "bicim.json"
        profile = archive.read_json(profile_path)
        profile.update(durum="teyit-edildi", kilavuz="https://example.org/kurum-kilavuzu", kilavuz_surumu="2026")
        archive.write_json(profile_path, profile)
        self.approve("konu")
        self.approve("protokol")
        with (self.path / "kaynaklar.tsv").open("w", encoding="utf-8", newline="") as target:
            writer = csv.writer(target, delimiter="\t")
            writer.writerow(archive.TABLE_HEADERS["kaynaklar.tsv"])
            for key in ("B24", "B25", "B26", "L01"):
                writer.writerow([
                    key, "Örnek kurum", "2026", f"Örnek kaynak {key}", "Örnek yayın",
                    f"https://example.org/{key}", "2026-11-23", "tam_metin", "", "", "",
                ])
        (self.path / "iddia-kanit.tsv").write_text(
            "\t".join(archive.TABLE_HEADERS["iddia-kanit.tsv"])
            + "\nI01\tBulgular\tSentetik iddia\tA01\tHesap eki\tBetimsel\tdoğrulandı\n",
            encoding="utf-8",
        )
        columns = ("toplam", "kadin", "erkek", "genc", "ileri")
        self.evidence = {
            "surum": 1,
            "analiz_id": "A01",
            "ana_yillar": [2024, 2025],
            "ayri_bultenler": [{
                "yil": 2026, "gerekce": "Sentetik bültende kitle yılı belirsiz.",
                "kaynak_id": "B26", "konum": "Metaveri, kitle",
            }],
            "grup_secimi": {
                "gerekce": "Her bültende görülebilen aynı iki yaş aralığı seçildi.",
                "sinir": "Sonuç seçili iki yaş grubuyla sınırlıdır.",
                "kaynak_idleri": ["B24", "B25", "B26"],
            },
            "literatur_katkisi": {
                "kaynak_id": "L01", "onceki_calisma": "Önceki çalışma cinsiyet oranlarını izlemiştir.",
                "eklenen": "Aynı döneme iki yaş aralığının farkı eklenmiştir.",
            },
            "gostergeler": [
                {"id": key, "ad": name} for key, name in zip(
                    columns, ("Toplam", "Kadın", "Erkek", "25–34 yaş", "65–74 yaş"), strict=True,
                )
            ],
            "oranlar": [
                {"yil": year, "gosterge_id": key, "deger": value, "kaynak_id": source,
                 "konum": f"Örnek bülten, cümle {position}"}
                for year, source, values in (
                    (2024, "B24", ("60,0", "50,0", "70,0", "85,0", "30,0")),
                    (2025, "B25", ("65,0", "55,0", "75,0", "87,0", "40,0")),
                    (2026, "B26", ("66,0", "56,0", "76,0", "90,0", "43,0")),
                )
                for position, (key, value) in enumerate(zip(columns, values, strict=True), 1)
            ],
            "farklar": [
                {"ad": "Yaş farkı", "eksilen": "genc", "cikan": "ileri"},
                {"ad": "Cinsiyet farkı", "eksilen": "erkek", "cikan": "kadin"},
            ],
        }
        self.content = {
            "kapak": {
                "kurum": "Örnek kurum", "program": "Örnek bölüm",
                "baslik": "Örnek kullanım farkları", "tez_turu": "Test metni",
                "yazar": "Sentetik kayıt", "yer_yil": "2026",
            },
            "on_bolumler": [],
            "bolumler": [
                {"baslik": label, "bloklar": [{"tur": block}]}
                for label, block in (
                    ("Literatür", "literatur_katkisi"), ("Yöntem", "grup_secimi"),
                    ("Bulgular", "kanit_bulgulari"),
                )
            ],
        }

    def approve(self, gate):
        archive.approve(self.path, gate, "Sentetik öğrenci", "2026-11-23", root=self.root)

    def restore_legacy_delivery_record(self):
        state = archive.state_at(self.path)
        state["onaylar"].append({"asama": "teslim", "kisi": "Sentetik öğrenci", "tarih": "2026-11-23",
                                 "dosyalar": archive.snapshot(self.path, "teslim")})
        archive.write_json(self.path / "durum.json", state)

    def prepare_candidate(self):
        archive.write_json(self.path / "kanit.json", self.evidence)
        self.approve("kanit")
        archive.write_json(self.path / "tez.json", self.content)
        return self.path / "tez-aday.docx"

    def review_candidate(self, candidate):
        (self.path / "inceleme.md").write_text("Sentetik rapor", encoding="utf-8")
        return {
            "surum": 1, "hakem": "Sentetik hakem",
            "aday_sha256": archive.digest(candidate),
            "olcutler": {
                key: {"sonuc": "uygun", "konum": location, "kanit": "Sentetik kontrol."}
                for key, location in (
                    ("donem_tutarliligi", "Kapak, Bulgular"),
                    ("hesap_izi", "Ek A ve Ek B"), ("grup_secimi", "Yöntem"),
                    ("literatur_katkisi", "Literatür"),
                )
            },
            "acik_ciddi_bulgular": [],
        }

    def delivery_report(self, candidate):
        (self.path / "dogrulama.md").write_text("Sentetik teslim doğrulaması", encoding="utf-8")
        return {
            "surum": 1, "dogrulayici": "Sentetik doğrulayıcı",
            "aday_sha256": archive.digest(candidate),
            "kilavuz": {"kaynak": "https://example.org/kurum-kilavuzu",
                        "surum": "2026", "konum": "Kılavuz bölüm 1"},
            "sayfa_sayisi": 3, "incelenen_sayfalar": [1, 2, 3],
            "olcutler": {
                key: {"sonuc": "uygun", "dayanak": "Kılavuz bölüm 1",
                      "konum": "s. 1–3", "kanit": "Sentetik doğrulama."}
                for key in ("kurum_bicimi", "word_alanlari", "sayfa_duzeni", "kaynaklar_ve_ekler")
            },
            "acik_bulgular": [],
        }

    def test_flag_and_templates_are_available_for_new_published_work(self):
        args = parser().parse_args([
            "yeni", "--seviye", "lisans", "--yil", "2026", "--baslik", "Test",
            "--bolum", "Örnek", "--yayinlanmis-veri",
        ])
        self.assertTrue(args.yayinlanmis_veri)
        self.assertTrue((self.path / "kanit.json").is_file())
        self.assertTrue((self.path / "inceleme.json").is_file())
        self.assertTrue((self.path / "dogrulama.json").is_file())

    def test_v2_requires_method_details_and_reviews_generated_notes_and_references(self):
        self.evidence.update(surum=2, arastirma_sorusu="Toplam oran kaç puan değişti?")
        self.evidence["sayisal_iddialar"] = [{"iddia_id": "I01", "gosterge_id": "toplam", "yil": 2025, "onceki_yil": 2024}]
        for indicator in self.evidence["gostergeler"]:
            indicator["tanim"] = "Son üç ayda kullanım"
        archive.write_json(self.path / "kanit.json", self.evidence)
        with self.assertRaisesRegex(archive.ThesisError, "payda"):
            self.approve("kanit")
        for indicator in self.evidence["gostergeler"]:
            indicator["payda"] = "Araştırma kapsamındaki tüm bireyler"
        self.content["bolumler"].insert(0, {"baslik": "GİRİŞ", "bloklar": [
            {"tur": "paragraf", "metin": "Araştırmanın kapsamı."},
        ]})
        self.content["bolumler"].append({"baslik": "Sonuç", "bloklar": [{"tur": "paragraf", "metin": "Başka bir kayıtta %40 verilmiştir."}]})
        archive.write_json(self.path / "kanit.json", self.evidence)
        state_path = self.path / "durum.json"
        old_state = state_path.read_bytes()
        out = StringIO()
        with patch("sys.argv", ["thesiscreator", "kanit-kontrol", str(self.path)]), patch(
            "thesiscreator.archive.thesis_path", return_value=self.path
        ), redirect_stdout(out):
            self.assertEqual(main(), 0)
        self.assertIn("15 oran, 1 sayısal iddia", out.getvalue())
        self.assertEqual(state_path.read_bytes(), old_state)
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        texts = [p.text for p in document.paragraphs]
        self.assertEqual(texts.count("GİRİŞ") + texts.count("Giriş"), 1)
        self.assertEqual(texts[texts.index("Araştırmanın kapsamı.") + 1], "Araştırma Sorusu")
        self.assertIn("Toplam oran kaç puan değişti?", texts)
        self.assertTrue(any(text.startswith("Payda.") for text in texts))
        self.assertEqual(sum(text.startswith("Not. Sentetik bültende") for text in texts), 2)
        self.assertEqual(sum(p.style.name == "Kaynakça" for p in document.paragraphs), 4)
        self.assertTrue(any("65,0 − (60,0) = 5,0 yüzde puan\nKaynaklar B24 / B25" == cell.text
                            for table in document.tables for row in table.rows for cell in row.cells))
        report = self.review_candidate(candidate)
        archive.write_json(self.path / "inceleme.json", report)
        with self.assertRaisesRegex(archive.ThesisError, "soru_ve_gosterge"):
            self.approve("inceleme")
        for key in ("soru_ve_gosterge", "tablo_ve_sekil_notlari", "kaynak_kunyeleri_ve_sekil_etiketleri"):
            report["olcutler"][key] = {"sonuc": "uygun", "konum": "Pilot", "kanit": "Sentetik kontrol"}
        archive.write_json(self.path / "inceleme.json", report)
        with self.assertRaisesRegex(archive.ThesisError, "sayisal_uyari_kararlari"):
            self.approve("inceleme")
        report["sayisal_uyari_kararlari"] = {"Sonuç / 1. blok": "Sentetik dış kaynak değeri kontrol edildi."}
        archive.write_json(self.path / "inceleme.json", report)
        self.approve("inceleme")

    def test_evidence_rejects_unresolved_sources_overlapping_periods_and_missing_rates(self):
        for label, change in (
            ("kaynak", lambda item: item["oranlar"][0].update(kaynak_id="YOK")),
            ("dönem", lambda item: item["ana_yillar"].append(2026)),
            ("eksik", lambda item: item["oranlar"].pop()),
            ("grup_secimi", lambda item: item["grup_secimi"].update(gerekce="")),
            ("literatur_katkisi", lambda item: item["literatur_katkisi"].update(eklenen="")),
        ):
            with self.subTest(label=label):
                broken = deepcopy(self.evidence)
                change(broken)
                archive.write_json(self.path / "kanit.json", broken)
                with self.assertRaisesRegex(archive.ThesisError, label):
                    self.approve("kanit")
                self.assertEqual(archive.next_gate(archive.state_at(self.path)), "kanit")

    def test_structured_source_rejects_period_mismatch_and_reused_cell(self):
        for indicator in self.evidence["gostergeler"][:2]:
            indicator["referans_suresi"] = "Son üç ay"
        for rate in self.evidence["oranlar"]:
            if rate["gosterge_id"] in {"toplam", "kadin"}:
                rate.pop("konum")
                rate["kaynak_konumu"] = {"tablo": "Tablo 18.1", "satir": "Son üç ay içinde",
                                         "sutun": f"{rate['yil']} {rate['gosterge_id']}",
                                         "referans_suresi": "Son üç ay"}
        first, second = (rate["kaynak_konumu"] for rate in self.evidence["oranlar"][:2])
        first["referans_suresi"] = "Genel kullanım"
        archive.write_json(self.path / "kanit.json", self.evidence)
        with self.assertRaisesRegex(archive.ThesisError, "referans süresi"):
            self.approve("kanit")
        first["referans_suresi"] = "Son üç ay"
        distinct_column = second["sutun"]
        second["sutun"] = first["sutun"]
        archive.write_json(self.path / "kanit.json", self.evidence)
        with self.assertRaisesRegex(archive.ThesisError, "Aynı kaynak hücresi"):
            self.approve("kanit")
        second["sutun"] = distinct_column
        first.update(yil=2025, yayimlanan_deger="60.00")
        archive.write_json(self.path / "kanit.json", self.evidence)
        with self.assertRaisesRegex(archive.ThesisError, "hücresindeki yılla"):
            self.approve("kanit")
        first.update(yil=2024, yayimlanan_deger="61,0")
        archive.write_json(self.path / "kanit.json", self.evidence)
        with self.assertRaisesRegex(archive.ThesisError, "kaydedilen değerle"):
            self.approve("kanit")
        first["yayimlanan_deger"] = "60.00"
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        self.assertTrue(any("Tablo 18.1 / Son üç ay içinde / 2024 toplam (Son üç ay)" == cell.text
                            for table in Document(candidate).tables for row in table.rows for cell in row.cells))

    def test_candidate_separates_years_and_contains_all_inputs_and_calculations(self):
        candidate = self.prepare_candidate()
        self.assertIn("kanit.json", archive.state_at(self.path)["onaylar"][2]["dosyalar"])
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        title = next(p.text for p in document.paragraphs if p.style.name == "Title")
        self.assertIn("Ana karşılaştırma 2024–2025", title)
        self.assertIn("Ayrı sunulan bülten 2026", title)
        alts = [shape._inline.docPr.get("descr") for shape in document.inline_shapes]
        self.assertEqual(len(alts), 2)
        self.assertIn("2024", alts[0])
        self.assertIn("2025", alts[0])
        self.assertNotIn("2026", alts[0])
        self.assertIn("2026", alts[1])
        self.assertNotIn("2025", alts[1])
        data = document.tables[-2]
        calculations = document.tables[-1]
        self.assertEqual(len(data.rows) - 1, 15)
        self.assertEqual(len(calculations.rows) - 1, 13)
        self.assertIn("47,0 − 55,0 = −8,0", [cell.text for row in calculations.rows for cell in row.cells])
        links = [r.target_ref for r in document.part.rels.values() if r.is_external]
        self.assertTrue({f"https://example.org/{year}" for year in ("B24", "B25", "B26")} <= set(links))

    def test_candidate_rejects_manual_results_and_preserves_existing_output(self):
        candidate = self.prepare_candidate()
        candidate.write_bytes(b"previous")
        self.content["bolumler"][-1]["bloklar"].append({
            "tur": "sekil", "dosya": "karisik.png", "baslik": "2024–2026", "alternatif_metin": "Örnek",
        })
        archive.write_json(self.path / "tez.json", self.content)
        with self.assertRaisesRegex(archive.ThesisError, "Bulgular"):
            build_candidate(self.path, True, root=self.root)
        self.assertEqual(candidate.read_bytes(), b"previous")

    def test_review_rejects_stale_report_and_unresolved_checks(self):
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        report = self.review_candidate(candidate)
        report["aday_sha256"] = "0" * 64
        archive.write_json(self.path / "inceleme.json", report)
        with self.assertRaisesRegex(archive.ThesisError, "SHA-256"):
            self.approve("inceleme")
        report["aday_sha256"] = archive.digest(candidate)
        report["olcutler"]["hesap_izi"]["sonuc"] = "düzelt"
        archive.write_json(self.path / "inceleme.json", report)
        with self.assertRaisesRegex(archive.ThesisError, "hesap_izi"):
            self.approve("inceleme")
        report["olcutler"]["hesap_izi"]["sonuc"] = "uygun"
        archive.write_json(self.path / "inceleme.json", report)
        self.approve("inceleme")
        archive.write_json(self.path / "dogrulama.json", self.delivery_report(candidate))
        self.restore_legacy_delivery_record()
        output = archive.deliver(self.path, self.root)
        self.assertEqual(output.read_bytes(), candidate.read_bytes())

    def test_review_rejects_missing_appendix_even_if_report_matches(self):
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        table = document.tables[-1]._element
        table.getparent().remove(table)
        document.save(candidate)
        archive.write_json(self.path / "inceleme.json", self.review_candidate(candidate))
        with self.assertRaisesRegex(archive.ThesisError, "tablo"):
            self.approve("inceleme")

    def test_review_rejects_separate_bulletin_graph_in_the_main_comparison(self):
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        main, separate = [shape._inline.xpath(".//a:blip")[0] for shape in document.inline_shapes]
        key = qn("r:embed")
        main.set(key, separate.get(key))
        document.save(candidate)
        archive.write_json(self.path / "inceleme.json", self.review_candidate(candidate))
        with self.assertRaisesRegex(archive.ThesisError, "grafik"):
            self.approve("inceleme")

    def test_approved_evidence_changes_require_reapproval_without_history(self):
        candidate = self.prepare_candidate()
        self.evidence["oranlar"][0]["deger"] = "61,0"
        archive.write_json(self.path / "kanit.json", self.evidence)
        with self.assertRaisesRegex(archive.ThesisError, r"Onaylı kanit\.json"):
            build_candidate(self.path, False, root=self.root)
        self.assertFalse(candidate.exists())
        archive.reopen(self.path, "kanit", "Sentetik değişiklik", self.root)
        state = archive.state_at(self.path)
        self.assertEqual(archive.next_gate(state), "kanit")
        self.assertNotIn("gecmis", state)
        self.approve("kanit")
        build_candidate(self.path, False, root=self.root)
        self.assertTrue(candidate.is_file())

    def test_review_rejects_body_text_formatted_as_contents(self):
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        document.add_paragraph("Ayrı dönemin oranı ana karşılaştırmaya eklendi.", style="TOC 1")
        document.save(candidate)
        archive.write_json(self.path / "inceleme.json", self.review_candidate(candidate))
        with self.assertRaisesRegex(archive.ThesisError, "Ayrı dönemin oranı"):
            self.approve("inceleme")

    def test_audit_accepts_lowercase_word_contents_style_in_front_matter(self):
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        main = next(p for p in document.paragraphs if p.style.name == "Heading 1"
                    and p.text == archive.read_json(self.path / "tez.json")["bolumler"][0]["baslik"])
        cached = main.insert_paragraph_before("Giriş\t1", style="TOC 1")
        cached.style.name = "toc 1"
        document.save(candidate)
        self.assertEqual([], audit_candidate(self.path)[1])

    def test_review_rejects_extra_period_text_in_split_cover_title(self):
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        title = next(p for p in document.paragraphs if p.style.name == "Title")
        lines = title.text.splitlines()
        for line in lines[:-1]:
            title.insert_paragraph_before(line, style="Title")
        title.text = lines[-1]
        document.save(candidate)
        self.assertEqual(audit_candidate(self.path)[1], [])

        title.text += " Ana karşılaştırmaya 2026 dahildir"
        document.save(candidate)
        archive.write_json(self.path / "inceleme.json", self.review_candidate(candidate))
        with self.assertRaisesRegex(archive.ThesisError, "Kapak.*başlık"):
            self.approve("inceleme")
        self.assertEqual(archive.next_gate(archive.state_at(self.path)), "inceleme")

    def test_read_only_audit_reports_extra_graph_missing_link_and_changed_prose(self):
        self.content["bolumler"].append({
            "baslik": "Sonuç", "bloklar": [{"tur": "paragraf", "metin": "Sonuç seçilen dönemle sınırlıdır."}],
        })
        candidate = self.prepare_candidate()
        approval_bytes = (self.path / "durum.json").read_bytes()
        build_candidate(self.path, False, root=self.root)
        self.assertEqual(audit_candidate(self.path)[1], [])
        document = Document(candidate)
        main_plot, separate_plot = [p for p in document.paragraphs if p._p.xpath(".//wp:inline")]
        main_plot._p.addprevious(deepcopy(separate_plot._p))
        source_cell = document.tables[-2].rows[1].cells[3]
        source_cell.text = source_cell.text
        next(p for p in document.paragraphs if p.text.startswith("Sonuç seçilen")).text = "Sonuç metni değiştirildi."
        document.save(candidate)
        checksum = archive.digest(candidate)
        stdout, stderr = StringIO(), StringIO()
        with patch("sys.argv", ["thesiscreator", "aday-kontrol", str(self.path)]), patch(
            "thesiscreator.archive.thesis_path", return_value=self.path
        ), redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(main(), 1, stderr.getvalue())
        report = stdout.getvalue()
        self.assertIn("fazladan grafik", report)
        self.assertIn("Ek A Veri kaynakları ve oranlar", report)
        self.assertIn("2. satır, 4. sütun", report)
        self.assertIn("Sonuç metni değiştirildi", report)
        self.assertEqual(archive.digest(candidate), checksum)
        self.assertEqual((self.path / "durum.json").read_bytes(), approval_bytes)

    def test_numerical_claims_render_with_approved_period_value_and_visible_id(self):
        self.evidence["sayisal_iddialar"] = [
            {"iddia_id": "I01", "fark_adi": "Yaş farkı", "yil": 2025, "onceki_yil": 2024},
        ]
        self.content["bolumler"].append({"baslik": "Sonuç", "bloklar": [
            {"tur": "paragraf", "parcalar": [{"iddia_id": "I01"}, {"metin": " olarak hesaplandı."}]},
            {"tur": "paragraf", "metin": "Elle girilen oran %15,2."},
        ]})
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        document = Document(candidate)
        self.assertIn("2024–2025 döneminde Yaş farkı değişimi −8,0 yüzde puan [I01] olarak hesaplandı.",
                      [p.text for p in document.paragraphs])
        self.assertEqual(document.tables[-1].rows[1].cells[0].text, "I01")
        _, findings, warnings = audit_candidate(self.path)
        self.assertEqual(findings, [])
        self.assertIn("Sonuç / 2. blok", warnings[0])
        self.content["bolumler"][-1]["bloklar"][0]["parcalar"][0]["metin"] = "Yanlış değer %99"
        archive.write_json(self.path / "tez.json", self.content)
        with self.assertRaisesRegex(archive.ThesisError, "I01 değeri veya dönemi"):
            build_candidate(self.path, True, root=self.root)

    def test_numerical_claim_definition_cannot_compare_a_separate_bulletin(self):
        self.evidence["sayisal_iddialar"] = [
            {"iddia_id": "I01", "gosterge_id": "toplam", "yil": 2026, "onceki_yil": 2025},
        ]
        archive.write_json(self.path / "kanit.json", self.evidence)
        with self.assertRaisesRegex(archive.ThesisError, "ardışık ana yıllar"):
            self.approve("kanit")

    def test_delivery_report_checks_hash_guide_page_coverage_and_open_findings(self):
        candidate = self.prepare_candidate()
        build_candidate(self.path, False, root=self.root)
        archive.write_json(self.path / "inceleme.json", self.review_candidate(candidate))
        self.approve("inceleme")
        report = self.delivery_report(candidate)
        for key, value, message in (
            ("aday_sha256", "0" * 64, "SHA-256"),
            ("kilavuz", {"kaynak": "https://example.org/baska", "surum": "2026", "konum": "s. 1"}, "kılavuz"),
            ("kilavuz", {"kaynak": "https://example.org/kurum-kilavuzu", "surum": "2025", "konum": "s. 1"}, "sürümü"),
            ("incelenen_sayfalar", [1, 3], "sayfa sayısı"),
            ("acik_bulgular", ["Sentetik açık bulgu"], "açık bulgu"),
        ):
            with self.subTest(field=key):
                archive.write_json(self.path / "dogrulama.json", {**report, key: value})
                with self.assertRaisesRegex(archive.ThesisError, message):
                    self.approve("teslim")
        archive.write_json(self.path / "dogrulama.json", report)
        self.assertIn("dogrulama.json", archive.snapshot(self.path, "teslim"))
        with self.assertRaisesRegex(archive.ThesisError, "etik-baslat"):
            self.approve("teslim")
        self.restore_legacy_delivery_record()
        self.assertEqual(archive.deliver(self.path, self.root).read_bytes(), candidate.read_bytes())
