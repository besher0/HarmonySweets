import io
from decimal import Decimal
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as PDFImage,
)


def money(cents, currency):
    return f"{currency} {Decimal(cents) / 100:.2f}"


def generate_pdf(path, rows, total, ref, currency, logo):
    styles = getSampleStyleSheet()
    styles["Title"].fontName = "Times-Roman"
    styles["Title"].textColor = colors.HexColor("#493e34")
    doc = SimpleDocTemplate(
        path, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm, bottomMargin=18 * mm
    )
    story = []
    if logo:
        story.append(PDFImage(io.BytesIO(logo), width=34 * mm, height=36 * mm))
    story += [
        Paragraph("Harmony Sweets", styles["Title"]),
        Paragraph("Order request &nbsp; | &nbsp; " + ref, styles["Normal"]),
        Spacer(1, 8 * mm),
    ]
    data = [["Item / size", "Qty", "Unit price", "Amount"]]
    for r in rows:
        data.append(
            [
                Paragraph(escape(r["name"]) + "<br/>" + escape(r["variant"]), styles["Normal"]),
                str(r["quantity"]),
                money(r["price_cents"], currency),
                money(r["total_cents"], currency),
            ]
        )
    data.append(["Estimated total", "", "", money(total, currency)])
    table = Table(data, colWidths=[75 * mm, 13 * mm, 38 * mm, 38 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#c3a36f")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8f3eb")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#493e34")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#c3a36f")),
            ]
        )
    )
    story += [
        table,
        Spacer(1, 6 * mm),
        Paragraph(
            "Order request only. Availability, tax and delivery are confirmed by the owner.",
            styles["Normal"],
        ),
    ]

    def frame(canvas, doc):
        w, h = doc.pagesize
        canvas.setStrokeColor(colors.HexColor("#c3a36f"))
        canvas.rect(10 * mm, 10 * mm, w - 20 * mm, h - 20 * mm)
        canvas.setFont("Times-Roman", 10)
        canvas.drawCentredString(w / 2, 12 * mm, "Harmony Sweets  |  " + str(doc.page))

    doc.build(story, onFirstPage=frame, onLaterPages=frame)
