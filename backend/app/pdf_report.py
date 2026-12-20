"""Konversi laporan Markdown (hasil AI / template lokal) menjadi PDF siap unduh."""
import io
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

WARNA_UTAMA = colors.HexColor("#1D4ED8")
WARNA_MUTED = colors.HexColor("#5B6B84")
WARNA_LINE = colors.HexColor("#DBE4F3")
WARNA_AKSEN = colors.HexColor("#F5B301")


def _inline(teks):
    s = str(teks or "")
    s = (s.replace("≤", "<=").replace("≥", ">=").replace("×", "x")
          .replace("–", "-").replace("—", "-"))
    s = escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return s


def _gaya():
    ss = getSampleStyleSheet()
    return {
        "judul": ParagraphStyle("JudulLaporan", parent=ss["Normal"], fontName="Helvetica-Bold",
                                fontSize=16, leading=20, textColor=WARNA_UTAMA, spaceAfter=8),
        "h2": ParagraphStyle("H2Laporan", parent=ss["Normal"], fontName="Helvetica-Bold",
                             fontSize=13, leading=16, textColor=WARNA_UTAMA,
                             spaceBefore=12, spaceAfter=5),
        "h3": ParagraphStyle("H3Laporan", parent=ss["Normal"], fontName="Helvetica-Bold",
                             fontSize=11, leading=14, textColor=WARNA_UTAMA,
                             spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("BodyLaporan", parent=ss["Normal"], fontName="Helvetica",
                               fontSize=9.5, leading=13.5, spaceAfter=4),
        "bullet": ParagraphStyle("BulletLaporan", parent=ss["Normal"], fontName="Helvetica",
                                 fontSize=9.5, leading=13.5, leftIndent=14, bulletIndent=3,
                                 spaceAfter=3),
        "quote": ParagraphStyle("QuoteLaporan", parent=ss["Normal"], fontName="Helvetica-Oblique",
                                fontSize=9, leading=12.5, leftIndent=12, textColor=WARNA_MUTED,
                                backColor=colors.HexColor("#FFF8E6"), borderPadding=5,
                                spaceBefore=4, spaceAfter=8),
        "cell": ParagraphStyle("CellLaporan", parent=ss["Normal"], fontName="Helvetica",
                               fontSize=7.5, leading=10),
        "cell_head": ParagraphStyle("CellHeadLaporan", parent=ss["Normal"], fontName="Helvetica-Bold",
                                    fontSize=7.5, leading=10, textColor=colors.white),
    }


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(WARNA_LINE)
    canvas.line(2 * cm, 1.45 * cm, A4[0] - 2 * cm, 1.45 * cm)
    canvas.setStrokeColor(WARNA_AKSEN)
    canvas.setLineWidth(1.2)
    canvas.line(2 * cm, 1.42 * cm, A4[0] - 2 * cm, 1.42 * cm)
    canvas.setLineWidth(1)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(WARNA_MUTED)
    canvas.drawString(2 * cm, 1.05 * cm, "Laporan EDOM / Monev Pembelajaran")
    canvas.drawRightString(A4[0] - 2 * cm, 1.05 * cm, f"Halaman {doc.page}")
    canvas.restoreState()


def _tabel(blok, gaya, lebar_tersedia):
    baris = []
    for b in blok:
        cells = [c.strip() for c in b.strip().strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells):
            continue
        baris.append(cells)
    if not baris:
        return []
    n_kol = max(len(r) for r in baris)
    baris = [r + [""] * (n_kol - len(r)) for r in baris]
    data = []
    for i, r in enumerate(baris):
        style = gaya["cell_head"] if i == 0 else gaya["cell"]
        data.append([Paragraph(_inline(c), style) for c in r])
    lebar = lebar_tersedia / max(n_kol, 1)
    t = Table(data, colWidths=[lebar] * n_kol, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), WARNA_UTAMA),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, WARNA_LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFF")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return [Spacer(1, 4), t, Spacer(1, 8)]


def markdown_ke_pdf(teks, judul="Laporan EDOM / Monev"):
    """Kembalikan bytes PDF dari laporan Markdown."""
    gaya = _gaya()
    story = []
    lines = re.split(r"\r?\n", str(teks or ""))
    lebar = A4[0] - 4 * cm
    i = 0
    while i < len(lines):
        line = lines[i]
        trim = line.strip()
        if not trim:
            i += 1
            continue

        if trim.startswith("|"):
            blok = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                blok.append(lines[i].strip())
                i += 1
            story.extend(_tabel(blok, gaya, lebar))
            continue

        if trim.startswith("- "):
            while i < len(lines) and lines[i].strip().startswith("- "):
                story.append(Paragraph(_inline(lines[i].strip()[2:]), gaya["bullet"], bulletText="•"))
                i += 1
            story.append(Spacer(1, 3))
            continue

        if re.match(r"^\d+\.\s+", trim):
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                m = re.match(r"^(\d+)\.\s+(.*)$", lines[i].strip())
                story.append(Paragraph(_inline(m.group(2)), gaya["bullet"], bulletText=f"{m.group(1)}."))
                i += 1
            story.append(Spacer(1, 3))
            continue

        if trim.startswith("### "):
            story.append(Paragraph(_inline(trim[4:]), gaya["h3"]))
        elif trim.startswith("## "):
            story.append(Paragraph(_inline(trim[3:]), gaya["h2"]))
        elif trim.startswith("# "):
            story.append(Paragraph(_inline(trim[2:]), gaya["judul"]))
        elif trim.startswith("> "):
            story.append(Paragraph(_inline(trim[2:]), gaya["quote"]))
        elif re.fullmatch(r"-{3,}|\*{3,}", trim):
            story.append(HRFlowable(width="100%", thickness=0.6, color=WARNA_LINE,
                                    spaceBefore=4, spaceAfter=6))
        else:
            story.append(Paragraph(_inline(trim), gaya["body"]))
        i += 1

    if not story:
        story.append(Paragraph(_inline(judul), gaya["body"]))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title=judul, author="EDOM Monev Dashboard",
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
