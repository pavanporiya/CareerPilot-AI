"""Isolated PDF/DOCX reader and document renderer. No network or model calls."""

import base64, io, json, os, re, sys, zipfile, subprocess
from pathlib import Path


def document(action, data):
    # Native PDF libraries run out of process so damaged or slow files can time out.
    cmd = [os.getenv("DOCUMENT_PYTHON", sys.executable), "-I", str(Path(__file__).resolve()), action]
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in ("SYSTEMROOT", "PATH", "TEMP", "TMP", "LANG", "TESSDATA_PREFIX", "WINDIR", "USERPROFILE", "HOME")
    }
    out = subprocess.run(cmd, input=json.dumps(data).encode(), capture_output=True, timeout=50, env=env)
    if out.returncode:
        raise ValueError("Document processing failed. Check file type, encryption and OCR installation.")
    return out.stdout


def extract(data):
    b = base64.b64decode(data["content"])
    if data["name"].lower().endswith(".docx"):
        from docx import Document

        with zipfile.ZipFile(io.BytesIO(b)) as z:
            if (
                len(z.infolist()) > 500
                or sum(i.file_size for i in z.infolist()) > 20_000_000
                or any("vbaProject" in i for i in z.namelist())
            ):
                raise ValueError()
        d = Document(io.BytesIO(b))
        lines = [p.text for p in d.paragraphs] + [
            c.text for t in d.tables for row in t.rows for c in row.cells
        ]
        lines.extend(
            r.target_ref
            for r in d.part.rels.values()
            if r.is_external and r.target_ref.startswith("https://")
        )
    else:
        if not b.startswith(b"%PDF-"):
            raise ValueError()
        try:
            import pymupdf
        except ImportError:
            from pypdf import PdfReader

            d = PdfReader(io.BytesIO(b))
            if len(d.pages) > 12:
                raise ValueError()
            lines = [p.extract_text() for p in d.pages]
        else:
            d = pymupdf.open(stream=b, filetype="pdf")
            if len(d) > 12 or d.needs_pass:
                raise ValueError()
            lines = []
            for page in d:
                text = page.get_text(sort=True)
                if len(text.strip()) < 30:
                    if page.rect.width * page.rect.height > 1500000:
                        raise ValueError()
                    text = page.get_text(textpage=page.get_textpage_ocr(language="eng", dpi=180, full=True))
                lines.append(text)
                lines.extend(i["uri"] for i in page.get_links() if i.get("uri", "").startswith("https://"))
    text = "\n".join(lines).strip()
    if len(text) < 12:
        raise ValueError()
    return text[:50000].encode()


def pdf(rows):
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import simpleSplit
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    fonts = ["Helvetica", "Helvetica-Bold"]
    for base, a, b in [
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
    ]:
        if (Path(base) / a).exists():
            fonts = ["Regular", "Bold"]
            for n, path in zip(fonts, [a, b]):
                pdfmetrics.registerFont(TTFont(n, str(Path(base) / path)))
            break
    y = 794
    for typ, text in rows:
        bold = typ in ("title", "heading")
        size = {"title": 21, "heading": 11, "link": 9}.get(typ, 10)
        face = fonts[int(bold)]
        if typ == "heading":
            y -= 9
        for line in simpleSplit(text, face, size, 504):
            if y < 52:
                c.showPage()
                y = 794
            c.setFont(face, size)
            c.setFillColor("#104b85" if bold or typ == "link" else "#182538")
            c.drawString(45, y, line)
            if typ == "link":
                c.linkURL(text, (45, y - 2, 45 + pdfmetrics.stringWidth(line, face, size), y + size))
            y -= size * 1.36
        y -= 4
    c.save()
    return buf.getvalue()


def docx(rows):
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    d = Document()
    buf = io.BytesIO()
    sec = d.sections[0]
    sec.top_margin = sec.bottom_margin = Inches(0.6)
    sec.left_margin = sec.right_margin = Inches(0.7)
    for typ, text in rows:
        p = d.add_paragraph()
        p.paragraph_format.space_after = Pt(5)
        if typ == "heading":
            p.paragraph_format.space_before = Pt(8)
        r = p.add_run(text)
        r.font.name = "Calibri"
        r.font.size = Pt(dict(title=21, heading=12).get(typ, 10))
        r.bold = typ in ("heading", "title")
        if r.bold or typ == "link":
            r.font.color.rgb = RGBColor.from_string("104B85")
        if typ == "link":
            a = OxmlElement("w:hyperlink")
            a.set(qn("r:id"), p.part.relate_to(text, RT.HYPERLINK, is_external=True))
            a.append(r._r)
            p._p.append(a)
    d.save(buf)
    return buf.getvalue()


def xlsx(rows):
    from openpyxl import Workbook

    d = Workbook()
    s = d.active
    s.title = "Applications"
    for row in rows:
        s.append(row)
    s.freeze_panes = "B2"
    s.auto_filter.ref = s.dimensions
    for col in s.columns:
        s.column_dimensions[col[0].column_letter].width = min(60, max(len(str(c.value)) for c in col) + 3)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


if __name__ == "__main__":
    sys.stdout.buffer.write(
        dict(extract=extract, pdf=pdf, docx=docx, xlsx=xlsx)[sys.argv[1]](json.load(sys.stdin.buffer))
    )
