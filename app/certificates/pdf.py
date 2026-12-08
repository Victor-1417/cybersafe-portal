"""Certificate PDF (A4 landscape) drawn with ReportLab, with a QR code to the verify page."""
from io import BytesIO

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

YELLOW, INK, MUTE, GREEN = HexColor("#ffcf2e"), HexColor("#15161b"), HexColor("#5d6068"), HexColor("#15a35f")


def _shield(c, x, y, s):
    p = c.beginPath()
    p.moveTo(x + 15 * s, y + 28 * s)
    p.lineTo(x + 27 * s, y + 23 * s)
    p.lineTo(x + 27 * s, y + 15 * s)
    p.curveTo(x + 27 * s, y + 8 * s, x + 22 * s, y + 4 * s, x + 15 * s, y + 2 * s)
    p.curveTo(x + 8 * s, y + 4 * s, x + 3 * s, y + 8 * s, x + 3 * s, y + 15 * s)
    p.lineTo(x + 3 * s, y + 23 * s)
    p.close()
    c.setFillColor(YELLOW)
    c.setStrokeColor(INK)
    c.setLineWidth(2.2)
    c.drawPath(p, fill=1, stroke=1)
    c.setLineWidth(3)
    c.setLineCap(1)
    c.line(x + 10 * s, y + 15 * s, x + 14 * s, y + 11 * s)
    c.line(x + 14 * s, y + 11 * s, x + 21 * s, y + 19 * s)


def render(cert, verify_url):
    buf = BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setTitle(f"CyberSafe certificate {cert.code}")
    c.setAuthor("CyberSafe Portal")

    # frame: yellow band on the left, thin ink border
    c.setFillColor(YELLOW)
    c.rect(0, 0, 70, h, stroke=0, fill=1)
    c.setStrokeColor(INK)
    c.setLineWidth(1.5)
    c.rect(90, 24, w - 114, h - 48, stroke=1, fill=0)

    x0 = 130
    _shield(c, x0, h - 110, 1.7)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(x0 + 60, h - 84, "CyberSafe Portal")
    c.setFont("Helvetica", 11)
    c.setFillColor(MUTE)
    c.drawString(x0 + 60, h - 100, "Intelligent Cyber Safety Awareness and Learning Portal")

    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 36)
    title = "Certificate of Renewal" if cert.kind == "renewal" else "Certificate of Achievement"
    c.drawString(x0, h - 175, title)
    c.setFont("Helvetica", 14)
    c.setFillColor(MUTE)
    c.drawString(x0, h - 205, "This certifies that")
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 30)
    c.drawString(x0, h - 245, cert.user.name)
    c.setStrokeColor(YELLOW)
    c.setLineWidth(5)
    c.line(x0, h - 258, x0 + min(420, c.stringWidth(cert.user.name, "Helvetica-Bold", 30) + 20), h - 258)

    c.setFillColor(INK)
    c.setFont("Helvetica", 14)
    if cert.kind == "renewal":
        lines = ["has renewed their Cyber Safety Awareness certification by completing the",
                 "latest-threats modules and a new real-world scam simulation."]
    else:
        lines = ["has completed the Cyber Safety Awareness programme: basic and advanced topics,",
                 "topic videos and quizzes, and a real-world scam simulation."]
    for i, line in enumerate(lines):
        c.drawString(x0, h - 290 - i * 20, line)

    # score boxes
    boxes = [("Final score", f"{cert.final_score:.0f}%"), ("Topic quizzes", f"{(cert.quiz_score or 0):.0f}%"),
             ("Simulation", f"{(cert.simulation_score or 0):.0f}%")]
    for i, (label, value) in enumerate(boxes):
        bx = x0 + i * 150
        c.setFillColor(HexColor("#f6f6f8"))
        c.roundRect(bx, 120, 134, 70, 8, stroke=0, fill=1)
        c.setFillColor(GREEN if i == 0 else INK)
        c.setFont("Helvetica-Bold", 24)
        c.drawString(bx + 14, 152, value)
        c.setFillColor(MUTE)
        c.setFont("Helvetica", 10.5)
        c.drawString(bx + 14, 133, label)

    c.setFillColor(INK)
    c.setFont("Helvetica", 11)
    c.drawString(x0, 88, f"Issued {cert.issue_date:%d %B %Y}   ·   Valid until {cert.expiry_date:%d %B %Y}")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(x0, 70, f"Certificate number {cert.code}")
    if cert.previous is not None:
        c.setFont("Helvetica", 9.5)
        c.setFillColor(MUTE)
        c.drawString(x0, 54, f"Renews certificate {cert.previous.code}")

    # QR code
    qr = QrCodeWidget(verify_url)
    b = qr.getBounds()
    size = 120
    d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    d.add(qr)
    renderPDF.draw(d, c, w - 190, 70)
    c.setFont("Helvetica", 9)
    c.setFillColor(MUTE)
    c.drawCentredString(w - 130, 58, "Scan to verify")

    # signature
    c.setStrokeColor(INK)
    c.setLineWidth(1)
    c.line(w - 330, 225, w - 130, 225)
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(INK)
    c.drawCentredString(w - 230, 210, "Programme Coordinator")
    c.setFont("Helvetica", 9.5)
    c.setFillColor(MUTE)
    c.drawCentredString(w - 230, 196, "CyberSafe Portal")

    c.showPage()
    c.save()
    return buf.getvalue()
