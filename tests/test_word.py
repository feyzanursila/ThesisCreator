from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from docx import Document

from thesiscreator import archive
from thesiscreator.word import build_word


class WordTests(unittest.TestCase):
    def test_generated_package_styles_numbering_fields_and_table(self):
        source = archive.ROOT / "sablonlar"
        profile = archive.read_json(source / "bicim.json")
        profile["yazi_tipi"] = "Cambria"
        content = archive.read_json(source / "tez.json")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "thesis.docx"
            build_word(content, profile, output, source)
            document = Document(output)
            self.assertEqual(document.styles["Normal"].font.name, "Cambria")
            self.assertEqual(document.styles["Normal"].font.size.pt, 12)
            self.assertEqual(document.paragraphs[2].style.name, "Title")
            self.assertEqual(document.paragraphs[2].text, "Tez Yazım Şablonu")
            self.assertEqual(len(document.sections), 3)
            self.assertAlmostEqual(document.sections[0].left_margin.cm, 3.5, places=2)
            self.assertEqual(document.tables[0].rows[0].cells[1].text, "Açıklama")
            with ZipFile(output) as package:
                self.assertIsNone(package.testzip())
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                root = ET.fromstring(package.read("word/document.xml"))
                numbering = root.findall(".//w:sectPr/w:pgNumType", ns)
                key = "{" + ns["w"] + "}"
                self.assertEqual([item.get(key + "fmt") for item in numbering], ["lowerRoman", "decimal"])
                self.assertEqual([item.get(key + "start") for item in numbering], ["1", "1"])
                fields = [item.text.strip() for item in root.findall(".//w:instrText", ns)]
                self.assertTrue(any(value.startswith("TOC ") for value in fields))
                self.assertIn("SEQ ThesisTable", fields)
                self.assertIsNotNone(root.find(".//w:tblHeader", ns))
                footers = [package.read(name) for name in package.namelist() if name.startswith("word/footer")]
                self.assertEqual(sum(b" PAGE " in data for data in footers), 2)

    def test_invalid_word_input_does_not_replace_existing_file(self):
        source = archive.ROOT / "sablonlar"
        profile = archive.read_json(source / "bicim.json")
        content = archive.read_json(source / "tez.json")
        content["bolumler"][0]["bloklar"][0] = {"tur": "sekil", "dosya": "../disarida.png"}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "thesis.docx"
            output.write_bytes(b"existing")
            with self.assertRaisesRegex(archive.ThesisError, "yerel bir dosya"):
                build_word(content, profile, output, Path(directory))
            self.assertEqual(output.read_bytes(), b"existing")
