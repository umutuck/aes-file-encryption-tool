"""
build_report.py - Converts docs/report_draft.md into docs/report.pdf.

Run from the aes_file_tool folder:
    python docs/build_report.py                       # report_draft.md -> report.pdf
    python docs/build_report.py notes.md              # any other .md -> .pdf next to it

How it works (no extra packages needed):
  1. A small Markdown-to-HTML converter (below) handles the Markdown used in
     the report: headings, paragraphs, lists, tables, code blocks, images,
     block quotes, **bold**, *italic*, `code` and [links](url).
  2. Microsoft Edge (or Google Chrome) in headless mode prints the HTML to PDF.

Everything before the first '---' line in the report becomes the cover page.
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DOCS = Path(__file__).resolve().parent
SOURCE = DOCS / "report_draft.md"
TARGET = DOCS / "report.pdf"

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]

CSS = """
@page { size: A4; margin: 20mm 18mm 20mm 18mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.5pt;
       line-height: 1.5; color: #1e293b; }
h1, h2, h3 { color: #0f172a; line-height: 1.25; }
h2 { font-size: 15pt; margin: 22px 0 8px; padding-bottom: 4px;
     border-bottom: 2px solid #6366f1; break-after: avoid; }
h3 { font-size: 12pt; margin: 16px 0 6px; color: #3730a3; break-after: avoid; }
h2.newpage { break-before: page; margin-top: 0; }
p { margin: 6px 0; }
ul, ol { margin: 6px 0 6px 0; padding-left: 22px; }
li { margin: 2px 0; }
code { font-family: Consolas, "Courier New", monospace; font-size: 9pt;
       background: #f1f5f9; padding: 1px 4px; border-radius: 3px; }
pre { background: #0f172a; color: #e2e8f0; padding: 10px 12px; border-radius: 6px;
      font-size: 8.5pt; line-height: 1.35; white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; color: inherit; padding: 0; font-size: inherit; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 10px; font-size: 9.5pt;
        break-inside: avoid; }
th { background: #e0e7ff; color: #1e1b4b; text-align: left; }
th, td { border: 1px solid #cbd5e1; padding: 5px 8px; vertical-align: top; }
tr:nth-child(even) td { background: #f8fafc; }
blockquote { margin: 8px 0; padding: 6px 12px; border-left: 4px solid #6366f1;
             background: #eef2ff; color: #334155; }
figure { margin: 10px 0 14px; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; max-height: 168mm; border: 1px solid #e2e8f0; }
figcaption { font-size: 9pt; color: #64748b; margin-top: 4px; font-style: italic; }
td img { max-width: 100%; border: 1px solid #e2e8f0; }
hr { border: none; border-top: 1px solid #cbd5e1; margin: 14px 0; }

/* cover page */
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center;
         break-after: page; }
.cover .band { height: 10px; width: 90px; background: #6366f1; margin-bottom: 26px; }
.cover .kicker { font-size: 12pt; color: #6366f1; font-weight: 600; letter-spacing: 1px;
                 text-transform: uppercase; }
.cover h1 { font-size: 30pt; margin: 8px 0 34px; }
.cover table { width: auto; font-size: 11pt; break-inside: avoid; }
.cover td { border: none; padding: 5px 18px 5px 0; background: none !important; }
.cover td.k { color: #64748b; white-space: nowrap; }

/* table of contents */
.toc { break-after: page; }
.toc h2 { border-bottom: 2px solid #6366f1; }
.toc ol { list-style: none; padding-left: 0; font-size: 11pt; }
.toc li { padding: 5px 0; border-bottom: 1px dotted #cbd5e1; }
.toc li.sub { padding-left: 22px; font-size: 10pt; color: #475569; border-bottom: none; }
"""


# ---------------------------------------------------------------------------
# Minimal Markdown -> HTML
# ---------------------------------------------------------------------------
def inline(text: str, base: Path) -> str:
    """Convert inline Markdown (code, images, links, bold, italic)."""
    codes: list[str] = []

    def keep_code(m):
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = html.escape(text, quote=False)

    def image(m):
        src = (base / m.group(2)).resolve()
        return f'<img src="{src.as_uri()}" alt="{m.group(1)}">'

    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", image, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    if "<a " not in text:  # turn bare URLs into links
        text = re.sub(r"(https?://[^\s<]+)", r'<a href="\1">\1</a>', text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def md_to_html(md: str, base: Path) -> tuple[str, list[tuple[int, str]]]:
    lines = md.splitlines()
    out: list[str] = []
    headings: list[tuple[int, str]] = []
    i = 0
    first_h2 = True
    while i < len(lines):
        line = lines[i]
        s = line.strip()

        if not s:
            i += 1
            continue
        if s.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(buf))}</code></pre>")
            continue
        m = re.match(r"^(#{2,4})\s+(.*)$", s)
        if m:
            level = len(m.group(1))
            title = m.group(2)
            anchor = f"s{len(headings)}"
            headings.append((level, title))
            cls = ' class="newpage"' if level == 2 and not first_h2 and title.startswith("4.") else ""
            if level == 2:
                first_h2 = False
            out.append(f'<h{level} id="{anchor}"{cls}>{inline(title, base)}</h{level}>')
            i += 1
            continue
        if s == "---":
            out.append("<hr>")
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            head = split_row(rows[0])
            body = [split_row(r) for r in rows[2:]]
            t = ["<table><thead><tr>"]
            t += [f"<th>{inline(c, base)}</th>" for c in head]
            t.append("</tr></thead><tbody>")
            for r in body:
                t.append("<tr>" + "".join(f"<td>{inline(c, base)}</td>" for c in r) + "</tr>")
            t.append("</tbody></table>")
            out.append("".join(t))
            continue
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip())
                i += 1
            out.append(f"<blockquote>{inline(' '.join(buf), base)}</blockquote>")
            continue
        if re.match(r"^(- |\d+\. )", s):
            ordered = bool(re.match(r"^\d+\. ", s))
            tag = "ol" if ordered else "ul"
            items = []
            while i < len(lines) and re.match(r"^(- |\d+\. )", lines[i].strip()):
                items.append(re.sub(r"^(- |\d+\. )", "", lines[i].strip()))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x, base)}</li>" for x in items)
                       + f"</{tag}>")
            continue
        img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s)
        if img:
            out.append(f"<figure>{inline(s, base)}<figcaption>Figure: "
                       f"{html.escape(img.group(1))}</figcaption></figure>")
            i += 1
            continue
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#|```|\||>|- |\d+\. |---$|!\[)", lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline(' '.join(buf), base)}</p>")
    return "\n".join(out), headings


def build_cover(block: str, base: Path) -> str:
    title = ""
    rows = []
    for line in block.splitlines():
        s = line.strip()
        if s.startswith("# "):
            title = s[2:]
        m = re.match(r"^\*\*(.+?):\*\*\s*(.*)$", s)
        if m:
            rows.append((m.group(1), m.group(2)))
    kicker = next((v for k, v in rows if k == "Document"), "Project Report")
    table = "".join(f'<tr><td class="k">{html.escape(k)}</td><td>{inline(v, base)}</td></tr>'
                    for k, v in rows if k != "Document")
    return (f'<section class="cover"><div class="band"></div>'
            f'<div class="kicker">{html.escape(kicker)}</div><h1>{html.escape(title)}</h1>'
            f"<table>{table}</table></section>")


def build_toc(headings: list[tuple[int, str]]) -> str:
    items = []
    for n, (level, title) in enumerate(headings):
        title = title.replace("`", "")
        if level == 2:
            items.append(f'<li><a href="#s{n}">{html.escape(title)}</a></li>')
        elif level == 3:
            items.append(f'<li class="sub">{html.escape(title)}</li>')
    return f'<section class="toc"><h2>Contents</h2><ol>{"".join(items)}</ol></section>'


def find_browser() -> str:
    for b in BROWSERS:
        if Path(b).exists():
            return b
    for name in ("msedge", "chrome", "google-chrome", "chromium"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("Microsoft Edge or Google Chrome is required to print the PDF.")


def main() -> None:
    # Optional arguments: python docs/build_report.py <source.md> <output.pdf>
    source = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else SOURCE
    target = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else source.with_suffix(".pdf")
    if len(sys.argv) == 1:
        target = TARGET
    md = source.read_text(encoding="utf-8")
    cover_md, _, body_md = md.partition("\n---\n")
    body_html, headings = md_to_html(body_md, source.parent)
    page = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head>"
            f"<body>{build_cover(cover_md, source.parent)}{build_toc(headings)}{body_html}</body></html>")

    with tempfile.TemporaryDirectory() as tmp:
        html_file = Path(tmp) / "report.html"
        html_file.write_text(page, encoding="utf-8")
        out_file = Path(tmp) / "report.pdf"
        subprocess.run([find_browser(), "--headless=new", "--disable-gpu",
                        "--no-pdf-header-footer", f"--user-data-dir={Path(tmp) / 'profile'}",
                        f"--print-to-pdf={out_file}", html_file.as_uri()],
                       check=True, capture_output=True, timeout=120)
        shutil.copyfile(out_file, target)
    print("wrote", target)


if __name__ == "__main__":
    main()
