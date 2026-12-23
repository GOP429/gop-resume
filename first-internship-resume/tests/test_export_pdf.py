"""Regression test for visually correct PDFs whose extracted headings appear too early."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_resume_pdf.py"


@unittest.skipUnless(PdfReader, "pypdf is needed to verify the actual exported text order")
class ExportPdfTest(unittest.TestCase):
    def test_default_extraction_preserves_experience_order(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "测试稿.md"
            output = folder / "测试稿.pdf"
            source.write_text(
                "# 示例\n## 项目经历\n- 核对登记结果\n- 比较异常记录\n"
                "## 校园经历\n- 整理交接材料\n", encoding="utf-8-sig")
            run = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(SCRIPT), str(source), str(output)],
                capture_output=True, encoding="utf-8")
            if run.returncode and "需要本机已安装的" in run.stderr:
                self.skipTest("Chromium is required for the export integration test")
            self.assertEqual(run.returncode, 0, run.stderr)
            pages = PdfReader(output).pages
            self.assertEqual(len(pages), 1)
            text = "".join(pages[0].extract_text().split())
            expected = ["项目经历", "核对登记结果", "比较异常记录", "校园经历", "整理交接材料"]
            offsets = [text.index(part) for part in expected]
            self.assertEqual(offsets, sorted(offsets))
            self.assertFalse(list(pages[0].images))

    def test_optional_portrait_and_invalid_replacement(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "正文.md"
            photo = folder / "测试图.png"
            output = folder / "带图.pdf"
            source.write_text("# 示例\n\n## 项目经历\n- 核对登记结果", encoding="utf-8")
            Image.new("RGB", (90, 120), "#346a8c").save(photo)
            command = [sys.executable, "-B", "-X", "utf8", str(SCRIPT),
                       str(source), str(output), "--photo", str(photo)]
            run = subprocess.run(command, capture_output=True, encoding="utf-8")
            if run.returncode and "需要本机已安装的" in run.stderr:
                self.skipTest("Chromium is required for the export integration test")
            self.assertEqual(run.returncode, 0, run.stderr)
            pages = PdfReader(output).pages
            self.assertEqual(len(pages), 1)
            self.assertEqual(len(pages[0].images), 1)
            self.assertIn("核对登记结果", "".join(pages[0].extract_text().split()))
            original = output.read_bytes()
            photo.write_bytes(b"invalid")
            failed = subprocess.run(command, capture_output=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(output.read_bytes(), original)
            self.assertEqual(list(folder.glob("*.pdf")), [output])
