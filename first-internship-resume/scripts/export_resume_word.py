"""Export one or more approved resume drafts as editable Word sections."""
import argparse
import io
import sys
from pathlib import Path

from export_resume_pdf import save_new
from resume_sections import standard_sections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", nargs=2, action="append", required=True,
                        metavar=("LANG", "MARKDOWN"), help="zh or en, followed by UTF-8 source")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".docx":
        parser.error("输出应是 .docx 文件")
    from docx import Document
    from docx.shared import Mm, Pt
    from docx.oxml.ns import qn

    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.top_margin = page.bottom_margin = Mm(15)
    page.left_margin = page.right_margin = Mm(18)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    for index, (language, source) in enumerate(args.version):
        if language not in ("zh", "en"):
            parser.error("版本语言需为 zh 或 en")
        draft = Path(source).read_text(encoding="utf-8-sig")
        if index:
            doc.add_page_break()
        for heading, lines in standard_sections(draft, language).items():
            doc.add_heading(heading, level=2)
            if not lines:
                doc.add_paragraph()
            for line in lines:
                if line.startswith("### "):
                    doc.add_heading(line[4:], level=3)
                elif line.startswith(("- ", "* ", "• ")):
                    doc.add_paragraph(line[2:], style="List Bullet")
                else:
                    doc.add_paragraph(line)
    stream = io.BytesIO()
    doc.save(stream)
    print(save_new(stream.getvalue(), args.output.resolve()))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError) as exc:
        sys.exit(f"Word 导出失败：{exc}")
