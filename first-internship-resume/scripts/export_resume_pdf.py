"""Export the current resume's UTF-8 Markdown body to a local A4 PDF."""
import argparse
import base64
import html
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def browser_path():
    programs = [os.environ.get(key) for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    candidates = [Path(root) / rel for root in programs if root for rel in (
        "Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe")]
    candidates.extend(Path("/Applications") / rel for rel in (
        "Google Chrome.app/Contents/MacOS/Google Chrome", "Microsoft Edge.app/Contents/MacOS/Microsoft Edge"))
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    for name in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome"):
        executable = shutil.which(name)
        if executable:
            return executable
    if sys.platform == "win32":
        # TeleAgent's tool process can omit ProgramFiles(x86) even when Edge is installed.
        import winreg

        for name in ("msedge.exe", "chrome.exe", "chromium.exe"):
            key = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}"
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    registered = winreg.QueryValue(hive, key)
                except OSError:
                    continue
                candidate = Path(os.path.expandvars(registered.strip('"')))
                if candidate.is_file():
                    return str(candidate)
    raise ValueError("需要本机已安装的 Edge、Chrome 或 Chromium。")


def inline(text):
    text = html.escape(text)
    text = re.sub(r"\[([^\]\n]+)\]\(((?:https?://|mailto:)[^\s()]+)\)", r'<a href="\2">\1</a>', text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)


def resume_body(markdown):
    blocks = []
    in_list = False
    for line in markdown.splitlines():
        line = line.strip()
        if not line or line == "---":
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        bullet = line.startswith(("- ", "* ", "• "))
        if bullet != in_list:
            blocks.append("<ul>" if bullet else "</ul>")
            in_list = bullet
        if heading:
            tag = "h" + str(len(heading[1]))
            blocks.append(f"<{tag}>{inline(heading[2])}</{tag}>")
        elif bullet:
            blocks.append(f"<li>{inline(line[2:])}</li>")
        else:
            blocks.append(f"<p>{inline(line)}</p>")
    if not blocks:
        raise ValueError("简历正文为空。")
    if in_list:
        blocks.append("</ul>")
    return "\n".join(blocks)


STYLE = """
@page { size: A4; margin: 14mm 17mm; }
* { box-sizing: border-box; }
body { margin: 0; color: #253241; font: 10.5pt/1.48 "Microsoft YaHei", "PingFang SC",
       "Noto Sans CJK SC", sans-serif; overflow-wrap: anywhere; }
h1, h2, h3 { break-after: avoid; page-break-after: avoid; }
h1 { margin: 0 0 2mm; color: #18364a; font-size: 21pt; letter-spacing: .035em; }
h2 { margin: 4mm 0 1.5mm; padding: 0 0 1mm; color: #244f68;
     font-size: 11.5pt; font-weight: 700; border-bottom: .3mm solid #bcced7; }
body > h2:first-child { margin-top: 0; }
body > h2:first-child + p { font-size: 11.2pt; font-weight: 600; color: #173347; }
h3 { margin: 2.5mm 0 .8mm; color: #1e3443; font-size: 10.7pt; font-weight: 700; }
p, li { margin: 0 0 .9mm; orphans: 2; widows: 2; }
ul { margin: 0; padding-left: 1.2em; }
li::marker { color: #678a9b; }
a { color: #255d79; text-decoration: none; }
.portrait { float: right; width: 24mm; height: 30mm; object-fit: contain;
            object-position: top right; margin: 0 0 2mm 4mm; }
.portrait ~ h2 { clear: both; }
"""
COMPACT = """
@page { margin: 12mm 15mm; }
body { font-size: 10pt; line-height: 1.4; }
h2 { margin-top: 3mm; } h3 { margin-top: 1.7mm; } p, li { margin-bottom: .65mm; }
"""


def render(browser, work, body, extra_css=""):
    source = work / "resume.html"
    pdf = work / ("compact.pdf" if extra_css else "resume.pdf")
    source.write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'">'
        "<title>简历</title><style>" + STYLE + extra_css + "</style><body>" + body + "</body></html>",
        encoding="utf-8")
    subprocess.run([
        browser, "--headless", "--disable-gpu", "--disable-extensions", "--disable-background-networking",
        "--no-first-run", "--no-default-browser-check", "--no-pdf-header-footer",
        f"--user-data-dir={work / 'profile'}", f"--print-to-pdf={pdf}", source.as_uri()
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60)
    data = pdf.read_bytes()
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise ValueError("浏览器未生成完整 PDF。")
    # Chromium emits uncompressed page dictionaries. The count only selects a density.
    pages = len(re.findall(rb"(?:<<|\n)\s*/Type\s*/Page\b", data))
    return data, pages


def save_new(data, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    candidate = target
    suffix = 1
    while True:
        try:
            stream = candidate.open("xb")
        except FileExistsError:
            suffix += 1
            candidate = target.with_name(f"{target.stem}-{suffix}{target.suffix}")
            continue
        try:
            with stream:
                stream.write(data)
        except BaseException:
            candidate.unlink(missing_ok=True)
            raise
        return candidate


def portrait_html(path):
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("含照片导出需要带 Pillow 的 Python 解释器。") from exc

    with Image.open(path, formats=("JPEG", "PNG")) as original:
        photo = ImageOps.exif_transpose(original).convert("RGBA")
    photo.thumbnail((480, 600), Image.Resampling.LANCZOS)
    background = Image.new("RGB", photo.size, "white")
    background.paste(photo, mask=photo.getchannel("A"))
    encoded = io.BytesIO()
    background.save(encoded, format="JPEG", quality=90)
    data = base64.b64encode(encoded.getvalue()).decode("ascii")
    return f'<img class="portrait" alt="" src="data:image/jpeg;base64,{data}">'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="UTF-8 Markdown, resume body only")
    parser.add_argument("output", type=Path, help="Destination .pdf path")
    parser.add_argument("--photo", type=Path, help="Optional local JPEG or PNG portrait")
    parser.add_argument("--standard", choices=("zh", "en"), help="Use the seven standard sections")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".pdf":
        parser.error("输出文件名应以 .pdf 结尾。")
    markdown = args.source.read_text(encoding="utf-8-sig")
    if args.standard:
        from resume_sections import standard_markdown
        markdown = standard_markdown(markdown, args.standard)
    body = resume_body(markdown)
    if args.photo is not None:
        body = portrait_html(args.photo) + body
    browser = browser_path()
    with tempfile.TemporaryDirectory(prefix="resume-pdf-", ignore_cleanup_errors=True) as work:
        data, pages = render(browser, Path(work), body)
        if pages == 2:
            compact, count = render(browser, Path(work), body, COMPACT)
            if count == 1:
                data = compact
    print(save_new(data, args.output.resolve()))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"简历导出失败：{exc}")

