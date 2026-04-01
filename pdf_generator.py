import io
import json
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

def make_pdf(sections, extracted_at: datetime):
    """
    sections: [(target_name, [(filename, kind, obj), ...]), ...]
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=2*cm, leftMargin=2*cm, topMargin=1.5*cm, bottomMargin=1.5*cm)

    title = ParagraphStyle(name="Title", fontSize=16, leading=20, spaceAfter=8)
    h1 = ParagraphStyle(name="H1", fontSize=13, leading=16, spaceAfter=6, spaceBefore=12)
    mono = ParagraphStyle(name="Mono", fontName="Courier", fontSize=9, leading=11)

    story = []
    story.append(Paragraph("Relatório de Extração – Soluções Inteligentes", title))
    story.append(Paragraph(f"Data/hora da extração: {extracted_at.strftime('%d/%m/%Y %H:%M:%S')}", ParagraphStyle(name="meta", fontSize=10)))
    story.append(Spacer(1, 8))

    for target_name, files in sections:
        story.append(Paragraph(target_name, h1))
        for fname, kind, obj in files:
            story.append(Paragraph(f"Arquivo: {fname}", ParagraphStyle(name="h2", fontSize=11)))
            if kind in ("text", "html"):
                text = obj if isinstance(obj, str) else str(obj)
                story.append(Paragraph(text[:6000].replace("\n", "<br/>"), mono))
            elif kind == "json":
                pretty = json.dumps(obj, ensure_ascii=False, indent=2)
                story.append(Paragraph(pretty[:6000].replace("\n", "<br/>"), mono))
            elif kind in ("table", "table_html"):
                # Renderiza um recorte da tabela
                df = obj
                df_small = df.iloc[:25, :8].copy()
                data = [list(map(str, df_small.columns))] + df_small.astype(str).values.tolist()
                tbl = Table(data, repeatRows=1)
                tbl.setStyle(TableStyle([
                    ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
                    ("GRID", (0,0), (-1,-1), 0.25, colors.grey),
                    ("FONTSIZE", (0,0), (-1,-1), 8),
                    ("ALIGN", (0,0), (-1,-1), "LEFT"),
                ]))
                story.append(tbl)
            # mídias binárias não são inseridas; ficam no ZIP original

            story.append(Spacer(1, 6))
        story.append(Spacer(1, 6))

    doc.build(story)
    buf.seek(0)
    return buf.read()
