"""Generează prezentarea tehnică BlindKick în format PDF, cu text în română."""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


OUT = Path("output/pdf/blindkick-full-technical-presentation.pdf")
FONT_PAIRS = [
    (Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
     Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")),
    (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
     Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
]
regular_font, bold_font = next(
    ((regular, bold) for regular, bold in FONT_PAIRS if regular.exists() and bold.exists()),
    (None, None),
)
if regular_font is None:
    raise FileNotFoundError("Instalați Arial sau DejaVu Sans pentru caracterele românești.")
pdfmetrics.registerFont(TTFont("ArialRO", str(regular_font)))
pdfmetrics.registerFont(TTFont("ArialRO-Bold", str(bold_font)))
W, H = 960, 540
BG = colors.HexColor("#07100c")
INK = colors.HexColor("#f1f7f1")
MUTED = colors.HexColor("#b4c7b9")
LIME = colors.HexColor("#c9fa66")
PANEL = colors.HexColor("#14241a")
LINE = colors.HexColor("#3a5943")
RED = colors.HexColor("#f2a6a8")
STYLE = ParagraphStyle("body", fontName="ArialRO", fontSize=16, leading=23, textColor=INK)
SMALL = ParagraphStyle("small", parent=STYLE, fontSize=13.5, leading=19)
TINY = ParagraphStyle("tiny", parent=STYLE, fontSize=10.5, leading=15)
PAGE = 0


def para(c, text, x, top, width, style=STYLE, max_height=None):
    obj = Paragraph(text, style)
    _, height = obj.wrap(width, 1000)
    if max_height is not None and height > max_height:
        raise ValueError(f"Text exceeds box ({height:.1f} > {max_height}): {text[:55]}")
    obj.drawOn(c, x, top - height)
    return top - height


def start(c, title, kind="PREZENTARE", time=None, source=None):
    global PAGE
    PAGE += 1
    c.setFillColor(BG)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(LIME)
    c.setFont("ArialRO-Bold", 11)
    c.drawString(50, H - 35, f"BLINDKICK AI  /  {kind}")
    if time:
        c.drawRightString(W - 50, H - 35, time)
    c.setFillColor(INK)
    c.setFont("ArialRO-Bold", 31)
    c.drawString(50, H - 78, title)
    c.setStrokeColor(LINE)
    c.setLineWidth(1)
    c.line(50, H - 92, W - 50, H - 92)
    c.setFillColor(MUTED)
    c.setFont("ArialRO", 9.5)
    if source:
        c.drawString(50, 24, source[:130])
    else:
        c.drawString(50, 24, "Arhitectură și rezultate măsurate | Stadiul prototipului")
    c.drawRightString(W - 50, 24, f"{PAGE:02d}")


def finish(c):
    c.showPage()


def label(c, text, x, y, color=LIME, size=15):
    c.setFillColor(color)
    c.setFont("ArialRO-Bold", size)
    c.drawString(x, y, text)


def box(c, x, y, width, height, title, body="", fill=PANEL, title_size=17, body_style=SMALL):
    c.setFillColor(fill)
    c.roundRect(x, y, width, height, 12, fill=1, stroke=0)
    label(c, title, x + 17, y + height - 31, LIME, title_size)
    if body:
        para(c, body, x + 17, y + height - 46, width - 34, body_style, height - 60)


def arrow(c, x1, y1, x2, y2, color=LIME):
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(2)
    c.line(x1, y1, x2, y2)
    if abs(x2 - x1) >= abs(y2 - y1):
        dx = 1 if x2 > x1 else -1
        p = c.beginPath()
        p.moveTo(x2, y2)
        p.lineTo(x2 - 9 * dx, y2 + 5)
        p.lineTo(x2 - 9 * dx, y2 - 5)
    else:
        dy = 1 if y2 > y1 else -1
        p = c.beginPath()
        p.moveTo(x2, y2)
        p.lineTo(x2 - 5, y2 - 9 * dy)
        p.lineTo(x2 + 5, y2 - 9 * dy)
    p.close()
    c.drawPath(p, fill=1, stroke=0)


def bullets(c, items, x, top, width, style=STYLE, gap=13):
    y = top
    for item in items:
        c.setFillColor(LIME)
        c.circle(x + 5, y - 10, 3, fill=1, stroke=0)
        y = para(c, item, x + 20, y, width - 20, style) - gap
    return y


def note(c, text, y=64, color=MUTED):
    c.setFillColor(color)
    c.setFont("ArialRO", 12)
    c.drawString(50, y, text)


def slide_1(c):
    global PAGE
    PAGE += 1
    c.setFillColor(BG)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    label(c, "BLINDKICK AI", 54, 468, LIME, 17)
    c.setFillColor(INK)
    c.setFont("ArialRO-Bold", 49)
    c.drawString(54, 356, "Ascultă direcția.")
    c.setFillColor(LIME)
    c.drawString(54, 295, "Controlează momentul.")
    para(c, "Arhitectură, rezultate măsurate, greșeli și limite", 54, 235, 810, STYLE)
    c.setStrokeColor(LINE)
    c.line(54, 96, 905, 96)
    label(c, "Diapozitivele 2-7: prezentarea de 3 minute", 54, 69, MUTED, 13)
    label(c, "Diapozitivele 8-16: detalii și întrebări", 460, 69, MUTED, 13)
    c.showPage()


def slide_2(c):
    start(c, "Ce face prototipul", time="0:00-0:25", source="Sursă: app/static/index.html; app/vision/processor.py; ROADMAP.md")
    box(c, 50, 245, 255, 170, "Detectarea mingii", "YOLO11 detectează mingea în imaginea camerei. Urmărirea selectează o țintă recentă și stabilește direcția ei orizontală în imagine.")
    box(c, 352, 245, 255, 170, "Detectarea porții", "OpenCV citește doi markeri ArUco tipăriți. Mijlocul dintre ei indică stânga, centru sau dreapta.")
    box(c, 654, 245, 255, 170, "Asistență la țintire", "Mingea și poarta sunt urmărite în aceeași imagine. Sunetele alternează, fiecare cu propria poziție stereo.")
    label(c, "Utilizare", 50, 199)
    bullets(c, ["Destinat antrenamentului supravegheat, cu căști.",
                "Direcția din imagine nu indică distanța, alinierea corpului sau un traseu sigur."], 50, 179, 830)
    finish(c)


def slide_3(c):
    start(c, "Arhitectura sistemului", time="0:25-0:55", source="Sursă: app/main.py; app/vision/processor.py; app/static/js/{camera,websocket,audio}.js")
    stages = [
        (50, 250, 120, "Navigator", "Cameră + JPEG"),
        (195, 250, 120, "WebSocket", "O singură imagine în procesare"),
        (340, 250, 120, "FastAPI", "Verificare + limitare"),
        (485, 250, 120, "Analiză vizuală", "YOLO + ArUco"),
        (630, 250, 120, "Urmărire", "Actualitate + aliniere"),
        (775, 250, 135, "Sunet", "Semnale stereo"),
    ]
    for x, y, width, head, body in stages:
        box(c, x, y, width, 105, head, body, body_style=TINY, title_size=15)
    for x1, x2 in [(170, 194), (315, 339), (460, 484), (605, 629), (750, 774)]:
        arrow(c, x1, 302, x2, 302)
    box(c, 560, 110, 350, 105, "Statistici locale", "Coadă de metadate către SQLite; fără imagini brute", body_style=TINY, title_size=15)
    arrow(c, 690, 250, 690, 217)
    note(c, "Modelul este comun; starea țintei este separată pentru fiecare conexiune WebSocket.", 71)
    finish(c)


def slide_4(c):
    start(c, "De la imagine la rezultat actual", time="0:55-1:25", source="Sursă: app/static/js/{live,websocket,camera}.js; app/main.py; app/vision/frames.py")
    steps = [
        (50, "Captură", "JPEG, ID-ul imaginii, ora capturii"),
        (275, "Trimitere", "WSS; cel mult o imagine în așteptare"),
        (500, "Procesare", "Decodare, detecție, urmărire, durate"),
        (725, "Verificarea vechimii", "Actuală → sunet; veche → liniște"),
    ]
    for x, head, body in steps:
        box(c, x, 280, 190, 125, head, body, body_style=TINY)
    for x in (241, 466, 691):
        arrow(c, x, 340, x + 31, 340)
    label(c, "Limite de siguranță", 50, 239)
    bullets(c, ["Implicit: cel mult 8 imagini/s; JPEG de maximum 1,5 MB și 1280 × 1280 pixeli.",
                "ID-ul imaginii elimină duplicatele; serverul poate cere încetinirea trimiterii.",
                "Răspunsurile întârziate, camera oprită sau conexiunea pierdută opresc sunetul direcțional."], 50, 220, 820, SMALL, 11)
    finish(c)


def slide_5(c):
    start(c, "Detecția devine sunet distinct", time="1:25-2:05", source="Sursă: app/vision/{ball_detector,goal_detector,tracker}.py; app/static/js/{audio,live}.js")
    # Native vector diagram: camera image position maps to stereo pan.
    label(c, "Poziția orizontală din imagine → poziție stereo", 50, 400)
    c.setStrokeColor(MUTED)
    c.setLineWidth(3)
    c.line(105, 356, 855, 356)
    for x, text in [(105, "STÂNGA"), (480, "CENTRU"), (855, "DREAPTA")]:
        c.setFillColor(LIME)
        c.circle(x, 356, 7, fill=1, stroke=0)
        c.setFont("ArialRO-Bold", 12)
        c.drawCentredString(x, 327, text)
    box(c, 50, 130, 410, 155, "Sunetul mingii", "Două note blânde. Ritmul și înălțimea cresc când mingea pare mai mare; poziția stereo urmărește mingea.", body_style=SMALL)
    box(c, 500, 130, 410, 155, "Sunetul porții", "Trei semnale scurte, descendente. Poarta centrată stabil produce o confirmare distinctă, o singură dată.", body_style=SMALL)
    note(c, "Asistența la țintire alternează sunetele fără suprapunere; fiecare țintă poate continua singură.", 83)
    finish(c)


def slide_6(c):
    start(c, "Ce arată măsurătorile", time="2:05-2:40", source="Sursă: README.md, comparația pe clipurile IMG_1522.MOV-IMG_1525.MOV")
    label(c, "Proporția imaginilor cu țintă urmărită recent: 369 de cadre", 50, 406, INK, 18)
    for y, name, value, color in [(332, "YOLO11 Nano / 640", 71.3, MUTED), (246, "YOLO11 Small / 960", 88.6, LIME)]:
        label(c, name, 50, y + 32, INK, 17)
        c.setFillColor(PANEL)
        c.roundRect(50, y - 7, 705, 27, 8, fill=1, stroke=0)
        c.setFillColor(color)
        c.roundRect(50, y - 7, 705 * value / 100, 27, 8, fill=1, stroke=0)
        label(c, f"{value:.1f}%".replace(".", ","), 780, y + 1, color, 22)
    label(c, "Compromis", 50, 173)
    para(c, "Timpul median de inferență a crescut de la 15,8 la 50,5 ms. Pierderile țintei au scăzut de la 12,5 la 2,8/minut.", 50, 155, 840, SMALL)
    note(c, "Rezultate pe o singură minge; nu reprezintă recall, precizie sau FPS măsurat pe iPhone.", 75, RED)
    finish(c)


def slide_7(c):
    start(c, "Ce putem afirma acum", time="2:40-3:00", source="Sursă: ROADMAP.md; README.md; tests/")
    box(c, 50, 229, 410, 185, "Implementat", "Simulare; detectarea mingii și porții; asistență la țintire; sunete stereo distincte; oprire la rezultate vechi; statistici locale.")
    box(c, 500, 229, 410, 185, "De verificat în practică", "Test pe iPhone cu minge și AirPods; markeri montați pe poartă; evaluare pe imagini etichetate; verificarea găzduirii.")
    label(c, "Demonstrație", 50, 190)
    para(c, "Test sunete → minge în direct → markeri → asistență la țintire → ascunderea unei ținte → oprire. Dacă apare o problemă, folosiți simularea etichetată clar.", 50, 171, 850, SMALL)
    note(c, "Nu detectează obstacole, nu garantează deplasarea sigură și nu măsoară distanța sau reușita șutului.", 72, RED)
    finish(c)


def slide_8(c):
    start(c, "Starea și responsabilitățile serverului", kind="DETALII", source="Sursă: app/main.py; app/vision/processor.py; app/session_recorder.py")
    box(c, 50, 284, 258, 133, "Proces comun", "Aplicația FastAPI și un model YOLO comun. Un mecanism de blocare ordonează inferențele între utilizatori.")
    box(c, 351, 284, 258, 133, "Pentru fiecare conexiune", "Procesor vizual, urmărirea mingii și porții, limitator de imagini, ultimul ID și legătura opțională cu sesiunea.")
    box(c, 652, 284, 258, 133, "Scriere în fundal", "O coadă limitată primește metadatele; scrierea în SQLite nu întârzie răspunsul vizual.")
    label(c, "De ce este importantă separarea", 50, 240)
    bullets(c, ["Starea separată împiedică preluarea țintei unui utilizator de către altul.",
                "Modelul comun evită încărcări repetate, dar limitează inferența simultană pe CPU.",
                "Dacă se umple coada, o imagine poate lipsi din statistici; eroarea este raportată."], 50, 220, 840, SMALL)
    finish(c)


def slide_9(c):
    start(c, "Decizia de urmărire a mingii", kind="DETALII", source="Sursă: app/config.py; app/vision/{ball_detector,tracker}.py")
    box(c, 50, 285, 230, 120, "Pragul candidaților", "Modelul arată candidați de la scorul 0,15; cel mai bun apare în Diagnostic.", body_style=TINY)
    box(c, 365, 285, 230, 120, "Preluare", "Un candidat cu 0,40 poate iniția urmărirea. O țintă deja urmărită acceptă un candidat asociat cu 0,25.", body_style=TINY)
    box(c, 680, 285, 230, 120, "Lipsă", "Ultimul chenar poate rămâne punctat, dar nu produce sunet. După 500 ms, ținta este pierdută.", body_style=TINY)
    arrow(c, 282, 345, 363, 345)
    arrow(c, 597, 345, 678, 345)
    label(c, "Asociere și recuperare", 50, 245)
    bullets(c, ["Chenarele sunt asociate prin suprapunere sau centre apropiate; poziția selectată este netezită.",
                "După expirare, o detecție puternică reia imediat urmărirea; una slabă necesită confirmare.",
                "Alinierea cere 300 ms de observații recente și centrate."], 50, 225, 840, SMALL)
    finish(c)


def slide_10(c):
    start(c, "Markerii porții și geometria imaginii", kind="DETALII", source="Sursă: app/vision/goal_detector.py; scripts/generate_markers.py")
    # Diagram of two markers and image midpoint.
    c.setStrokeColor(LINE)
    c.setLineWidth(2)
    c.rect(90, 142, 780, 257, fill=0, stroke=1)
    c.setFillColor(INK)
    c.rect(245, 250, 64, 64, fill=1, stroke=0)
    c.rect(650, 250, 64, 64, fill=1, stroke=0)
    label(c, "ID 0", 248, 231, LIME, 15)
    label(c, "ID 1", 653, 231, LIME, 15)
    c.setStrokeColor(LIME)
    c.setDash(5, 5)
    c.line(277, 282, 682, 282)
    c.setDash()
    c.setFillColor(LIME)
    c.circle(480, 282, 10, fill=1, stroke=0)
    label(c, "Mijlocul porții", 413, 338, LIME, 16)
    para(c, "Ambele ID-uri trebuie să fie vizibile, în ordine stânga-dreapta. Centrele lor definesc mijlocul porții. Dacă un marker lipsește sau ordinea este inversată, sunetul porții se oprește; mingea poate fi ghidată în continuare.", 50, 117, 850, SMALL)
    finish(c)


def slide_11(c):
    start(c, "Regulile sunetului și opririi", kind="DETALII", source="Sursă: app/static/js/{audio,live}.js; tests/test_audio.mjs; tests/test_live.mjs")
    box(c, 50, 289, 260, 121, "Web Audio", "Oscilator → volum controlat → StereoPannerNode → căștile selectate.", body_style=TINY)
    box(c, 350, 289, 260, 121, "Alternarea semnalelor", "Semnalele mingii și porții alternează; un ton programat este anulat înaintea unui semnal incompatibil.", body_style=TINY)
    box(c, 650, 289, 260, 121, "Oprirea", "Oprirea, pierderea țintei sau conexiunii, camera oprită ori fila ascunsă opresc tonurile.", body_style=TINY)
    arrow(c, 312, 350, 347, 350)
    arrow(c, 612, 350, 647, 350)
    label(c, "Ce indică sunetul", 50, 238)
    bullets(c, ["Mărimea aparentă schimbă ritmul și înălțimea, nu indică distanță măsurată sau volum mai mare.",
                "Confirmarea porții indică centrul imaginii, nu alinierea corpului.",
                "Navigatorul nu conectează AirPods; sistemul de operare alege ieșirea audio."], 50, 218, 835, SMALL)
    finish(c)


def slide_12(c):
    start(c, "Greșeli și corecții", kind="DETALII", source="Sursă: README.md, Diagnose persistent iPhone interruptions; ROADMAP.md")
    rows = [
        ("Alegerea modelului", "Erori de acces la Roboflow și rezultate inițiale mai slabe; am păstrat YOLO local."),
        ("Ratări ale modelului", "Un candidat peste 40% nu însemna mereu ghidare actuală; acum afișăm motivele respingerii."),
        ("Geometria pe telefon", "Previzualizarea verticală și chenarele nu coincideau; am aliniat suprapunerea la pixeli JPEG."),
        ("Imagini întârziate", "Un raport arăta 17/26 de imagini prea vechi, în jur de 1 s; am revenit la codificarea JPEG imediată."),
        ("Întârzierea statisticilor", "Scrierea în SQLite întârzia răspunsul; metadatele sunt acum trimise într-o coadă limitată."),
    ]
    y = 410
    for cause, change in rows:
        c.setFillColor(PANEL)
        c.roundRect(50, y - 62, 860, 56, 8, fill=1, stroke=0)
        label(c, cause, 67, y - 27, LIME, 15)
        para(c, change, 235, y - 13, 650, SMALL, 42)
        y -= 70
    note(c, "Revenirea la codificarea anterioară este o corecție țintită; cauza tuturor întârzierilor rămâne neconfirmată.", 46, RED)
    finish(c)


def slide_13(c):
    start(c, "Nivelurile de testare și calitatea dovezilor", kind="DETALII", source="Sursă: tests/; secțiunile de măsurători din README.md; ROADMAP.md")
    rows = [
        ("Teste automate", "La ultima rulare completă au trecut 50 de teste Python și 49 JavaScript: API, urmărire, poartă, sunet, afișare mobilă și flux."),
        ("WebSocket sintetic", "Testul cu un JPEG gol verifică transportul și rularea modelului, nu rata de detectare a mingii."),
        ("Mingea, test offline", "369 de imagini din patru clipuri cu aceeași minge compară două configurații prin aceeași metodă."),
        ("iPhone în direct", "Diagnoza anterioară arată imagini întârziate; este necesar un nou test de 60 s cu metadate exportate."),
    ]
    y = 410
    for name, detail in rows:
        c.setFillColor(PANEL)
        c.roundRect(50, y - 74, 860, 68, 8, fill=1, stroke=0)
        label(c, name, 67, y - 35, LIME, 15)
        para(c, detail, 260, y - 12, 625, TINY, 51)
        y -= 82
    note(c, "De măsurat: rata de detectare, precizia, alarmele false, suprapunerea chenarelor și direcția.", 53, RED)
    finish(c)


def slide_14(c):
    start(c, "Confidențialitate, găzduire și limite", kind="DETALII", source="Sursă: app/main.py; app/config.py; secțiunile Vercel și confidențialitate din README.md")
    box(c, 50, 266, 410, 150, "HTTPS local", "iPhone trimite JPEG-uri către Mac prin WSS. Imaginile sunt procesate în memorie; SQLite păstrează doar metadate.")
    box(c, 500, 266, 410, 150, "Previzualizare Vercel", "Configurația există, dar găzduirea nu este verificată. Imaginile ar ajunge în cloud; SQLite în /tmp nu persistă.")
    label(c, "Înainte de lansarea publică", 50, 226)
    bullets(c, ["Adăugăm autentificare și explicăm procesarea în cloud; protejăm accesul până atunci.",
                "Folosim stocare persistentă pentru sesiuni și gestionăm reconectarea WebSocket.",
                "Verificăm licența modelului și repetăm testele pe iPhone cu serviciul găzduit."], 50, 207, 840, SMALL)
    finish(c)


def slide_15(c):
    start(c, "Demonstrație și variantă de rezervă", kind="DETALII", source="Sursă: ghidul de testare mobilă din README.md; verificările deschise din ROADMAP.md")
    y = 410
    for number, line in [
        ("01", "Verificăm /api/health și alegem configurația locală YOLO11 Small / 960."),
        ("02", "Selectăm AirPods, testăm sunetele mingii și porții, apoi pornim camera din spate."),
        ("03", "Arătăm mingea la stânga, în centru și la dreapta; apoi ambii markeri."),
        ("04", "În Asistență la țintire, ascundem o țintă și confirmăm că celălalt sunet continuă."),
        ("05", "Ascundem ambele ținte și apăsăm Oprire; sunetul trebuie să înceteze."),
    ]:
        label(c, number, 50, y - 11, LIME, 19)
        para(c, line, 109, y, 790, SMALL)
        y -= 63
    note(c, "Rezervă: folosim Simularea, etichetată clar drept sintetică; prezentăm separat testele offline.", 57, RED)
    finish(c)


def slide_16(c):
    start(c, "Întrebări: două minute", kind="DETALII", source="Sursă: README.md; ROADMAP.md")
    qa = [
        ("Cât de precis este detectorul?", "Am măsurat urmărirea pe 369 de imagini offline, dar nu avem încă precizie sau rată de detectare pe imagini etichetate independent."),
        ("De ce a pierdut iPhone ghidarea?", "Un raport arăta răspunsuri vechi de circa 1.000 ms, peste limita de 500 ms. Pot conta și absența sau asocierea greșită a candidaților."),
        ("Poate ghida deplasarea sau șutul?", "Nu. Indică doar direcția în imagine. Antrenamentul este supravegheat; nu detectează obstacole, distanțe sau reușita șutului."),
        ("De ce nu îl lansăm acum?", "Configurația Vercel este o previzualizare. Trebuie verificate funcțiile Python, conexiunea WebSocket, autentificarea și stocarea persistentă."),
    ]
    y = 416
    for q, a in qa:
        label(c, q, 50, y, LIME, 16)
        y = para(c, a, 50, y - 12, 850, SMALL) - 25
    finish(c)


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT), pagesize=(W, H), pageCompression=1)
    c.setTitle("BlindKick AI - Prezentare tehnică completă")
    c.setAuthor("BlindKick AI project")
    for slide in [slide_1, slide_2, slide_3, slide_4, slide_5, slide_6, slide_7,
                  slide_8, slide_9, slide_10, slide_11, slide_12, slide_13,
                  slide_14, slide_15, slide_16]:
        slide(c)
    c.save()
    print(OUT, PAGE)


if __name__ == "__main__":
    main()
