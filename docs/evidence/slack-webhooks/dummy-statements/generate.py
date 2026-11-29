import random, datetime as dt, sys
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

OUT = sys.argv[1]
random.seed(29112026)
st = getSampleStyleSheet()
H = ParagraphStyle('h', parent=st['Heading1'], fontName='Helvetica-Bold', fontSize=15, textColor=colors.HexColor('#003a70'))
N = ParagraphStyle('n', parent=st['Normal'], fontName='Helvetica', fontSize=8.5, leading=11)
B = ParagraphStyle('b', parent=N, fontName='Helvetica-Bold')

def clp(v): return "$" + f"{v:,.0f}".replace(",", ".")

RECURRING = [  # day, desc, place, amount, jitter
    (3, "ENEL DISTRIBUCION CHILE PAC", "SANTIAGO", 48230, 0.18),
    (5, "AGUAS ANDINAS PAC", "SANTIAGO", 21480, 0.15),
    (6, "METROGAS PAC", "SANTIAGO", 32990, 0.30),
    (8, "ENTEL PCS PLAN 5G", "SANTIAGO", 25990, 0.0),
    (9, "VTR BANDA ANCHA 600 MEGAS", "SANTIAGO", 27990, 0.0),
    (12, "NETFLIX.COM", "LOS GATOS", 10990, 0.0),
    (12, "SPOTIFY P3B8C1D2E4", "STOCKHOLM", 6490, 0.0),
    (14, "SMARTFIT LAS CONDES", "LAS CONDES", 24990, 0.0),
    (15, "SEGURO AUTOMOTRIZ HDI", "SANTIAGO", 38750, 0.0),
    (18, "ISAPRE COLMENA COMPLEMENTO", "SANTIAGO", 19870, 0.0),
]
VARIABLE = [
    ("JUMBO KENNEDY", "LAS CONDES", 35000, 98000),
    ("LIDER EXPRESS PROVIDENCIA", "PROVIDENCIA", 9000, 32000),
    ("UNIMARC MANUEL MONTT", "PROVIDENCIA", 7000, 26000),
    ("COPEC AV APOQUINDO", "LAS CONDES", 28000, 52000),
    ("SHELL COSTANERA NORTE", "SANTIAGO", 25000, 48000),
    ("UBER TRIP", "SANTIAGO", 3800, 14500),
    ("RAPPI CHILE", "SANTIAGO", 9900, 28900),
    ("PEDIDOSYA", "SANTIAGO", 8900, 24900),
    ("STARBUCKS COSTANERA CENTER", "PROVIDENCIA", 4200, 8900),
    ("FARMACIAS CRUZ VERDE", "PROVIDENCIA", 5900, 34000),
    ("FALABELLA COSTANERA", "PROVIDENCIA", 19990, 89990),
    ("PARIS.CL", "SANTIAGO", 14990, 59990),
    ("MERCADOPAGO*MERCADOLIBRE", "SANTIAGO", 12990, 74990),
    ("CINEPLANET COSTANERA", "PROVIDENCIA", 11800, 21600),
    ("SODIMAC HOMECENTER", "LA REINA", 8990, 64990),
]
INSTALLMENTS = [  # desc, total, n, start_month_index
    ("FALABELLA.COM NOTEBOOK LENOVO", 719940, 12, -3),
    ("LATAM AIRLINES SCL-PMC", 389700, 6, 1),
]
MONTHS = [(2026,6,25),(2026,7,29),(2026,8,27),(2026,9,24),(2026,10,28),(2026,11,26)]
LIMIT = 3_200_000

prev_total = 0
for mi,(y,m,d) in enumerate(MONTHS):
    close = dt.date(y,m,d)
    start = (dt.date(*MONTHS[mi-1]) + dt.timedelta(days=1)) if mi else dt.date(2026,5,28)
    due = close + dt.timedelta(days=15)
    rows = []
    for day, desc, place, amt, j in RECURRING:
        date = start + dt.timedelta(days=(day + (close-start).days) % (close-start).days)
        a = round(amt * (1 + random.uniform(-j, j)) / 10) * 10
        rows.append((date, desc, place, a, "01/01"))
    for _ in range(random.randint(16, 22)):
        desc, place, lo, hi = random.choice(VARIABLE)
        date = start + dt.timedelta(days=random.randint(0, (close-start).days))
        rows.append((date, desc, place, round(random.uniform(lo, hi)/10)*10, "01/01"))
    for desc, total, n, s in INSTALLMENTS:
        k = mi - s + 1
        if 1 <= k <= n:
            rows.append((start + dt.timedelta(days=2), desc, "SANTIAGO", round(total/n), f"{k:02d}/{n:02d}"))
    rows.sort()
    payments = [(start + dt.timedelta(days=12), "PAGO TARJETA - GRACIAS", "", -prev_total, "")] if prev_total else []
    total = sum(r[3] for r in rows)
    minimum = max(round(total * 0.05 / 10) * 10, 25000)
    story = [
        Paragraph("Bci", ParagraphStyle('logo', parent=H, fontSize=26)),
        Paragraph("ESTADO DE CUENTA NACIONAL DE TARJETA DE CRÉDITO", H),
        Spacer(1, 4),
        Table([
            ["Nombre del titular", "CAMILA ANDREA ROJAS MUÑOZ"],
            ["Número de tarjeta", "VISA SIGNATURE XXXX XXXX XXXX 4821"],
            ["Dirección", "AV. MANUEL MONTT 1245 DEPTO 803, PROVIDENCIA, SANTIAGO"],
            ["Fecha estado de cuenta", close.strftime("%d/%m/%Y")],
            ["Período facturado", f"{start.strftime('%d/%m/%Y')} al {close.strftime('%d/%m/%Y')}"],
            ["Pagar hasta", due.strftime("%d/%m/%Y")],
        ], colWidths=[55*mm, 120*mm], style=TableStyle([('FONT',(0,0),(-1,-1),'Helvetica',8.5),('FONT',(0,0),(0,-1),'Helvetica-Bold',8.5),('BOTTOMPADDING',(0,0),(-1,-1),2)])),
        Spacer(1, 6),
        Table([
            ["Cupo total", "Cupo utilizado", "Cupo disponible", "Monto total facturado a pagar", "Monto mínimo a pagar"],
            [clp(LIMIT), clp(total + 359970), clp(LIMIT - total - 359970), clp(total), clp(minimum)],
        ], colWidths=[33*mm]*3+[45*mm,33*mm], style=TableStyle([
            ('FONT',(0,0),(-1,0),'Helvetica-Bold',7.5),('FONT',(0,1),(-1,1),'Helvetica',9),
            ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eef5')),('GRID',(0,0),(-1,-1),0.4,colors.HexColor('#9fb3c8')),
            ('ALIGN',(0,0),(-1,-1),'CENTER')])),
        Spacer(1, 6),
        Paragraph("Tasa de interés vigente: rotativo 2,89% mensual · CAE 41,2% · Moneda: pesos chilenos (CLP)", N),
        Spacer(1, 8),
        Paragraph("DETALLE DE MOVIMIENTOS DEL PERÍODO", B),
        Spacer(1, 3),
    ]
    data = [["Fecha", "Descripción", "Lugar de operación", "Monto operación", "Cuota", "Valor cuota"]]
    for date, desc, place, a, q in payments + rows:
        data.append([date.strftime("%d/%m/%Y"), desc, place, clp(a) if a >= 0 else "-" + clp(-a), q, clp(a) if a >= 0 else "-" + clp(-a)])
    data.append(["", "TOTAL OPERACIONES DEL PERÍODO", "", "", "", clp(total)])
    t = Table(data, colWidths=[20*mm, 62*mm, 32*mm, 25*mm, 14*mm, 25*mm], repeatRows=1)
    t.setStyle(TableStyle([
        ('FONT',(0,0),(-1,0),'Helvetica-Bold',7.5),('FONT',(0,1),(-1,-1),'Helvetica',7.5),
        ('FONT',(0,-1),(-1,-1),'Helvetica-Bold',7.5),
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#003a70')),('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('ROWBACKGROUNDS',(0,1),(-1,-2),[colors.white, colors.HexColor('#f4f6f9')]),
        ('ALIGN',(3,0),(-1,-1),'RIGHT'),('BOTTOMPADDING',(0,0),(-1,-1),2),('TOPPADDING',(0,0),(-1,-1),2)]))
    story += [t, Spacer(1, 8), Paragraph("Infórmese sobre la garantía estatal de los depósitos en su banco o en www.cmfchile.cl. Banco de Crédito e Inversiones.", N)]
    name = f"{OUT}/Bci_EECC_{close.isoformat()}.pdf"
    SimpleDocTemplate(name, pagesize=letter, leftMargin=14*mm, rightMargin=14*mm, topMargin=12*mm, bottomMargin=12*mm, title="Estado de cuenta Bci").build(story)
    print(name, len(rows), clp(total))
    prev_total = total
