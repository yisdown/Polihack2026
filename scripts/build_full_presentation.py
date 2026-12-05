"""Create a landscape technical presentation with a short core and detailed appendix."""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


OUT = Path("output/pdf/blindkick-full-technical-presentation.pdf")
W, H = 960, 540
BG = colors.HexColor("#07100c")
INK = colors.HexColor("#f1f7f1")
MUTED = colors.HexColor("#b4c7b9")
LIME = colors.HexColor("#c9fa66")
PANEL = colors.HexColor("#14241a")
LINE = colors.HexColor("#3a5943")
RED = colors.HexColor("#f2a6a8")
STYLE = ParagraphStyle("body", fontName="Helvetica", fontSize=17, leading=24, textColor=INK)
SMALL = ParagraphStyle("small", parent=STYLE, fontSize=14.5, leading=20)
TINY = ParagraphStyle("tiny", parent=STYLE, fontSize=11.2, leading=15.5)
PAGE = 0


def para(c, text, x, top, width, style=STYLE, max_height=None):
    obj = Paragraph(text, style)
    _, height = obj.wrap(width, 1000)
    if max_height is not None and height > max_height:
        raise ValueError(f"Text exceeds box ({height:.1f} > {max_height}): {text[:55]}")
    obj.drawOn(c, x, top - height)
    return top - height


def start(c, title, kind="CORE", time=None, source=None):
    global PAGE
    PAGE += 1
    c.setFillColor(BG)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(LIME)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, H - 35, f"BLINDKICK AI  /  {kind}")
    if time:
        c.drawRightString(W - 50, H - 35, time)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 31)
    c.drawString(50, H - 78, title)
    c.setStrokeColor(LINE)
    c.setLineWidth(1)
    c.line(50, H - 92, W - 50, H - 92)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    if source:
        c.drawString(50, 24, source[:130])
    else:
        c.drawString(50, 24, "Technical architecture and evidence | Prototype status")
    c.drawRightString(W - 50, 24, f"{PAGE:02d}")


def finish(c):
    c.showPage()


def label(c, text, x, y, color=LIME, size=15):
    c.setFillColor(color)
    c.setFont("Helvetica-Bold", size)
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
    c.setFont("Helvetica", 12)
    c.drawString(50, y, text)


def slide_1(c):
    global PAGE
    PAGE += 1
    c.setFillColor(BG)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    label(c, "BLINDKICK AI", 54, 468, LIME, 17)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 49)
    c.drawString(54, 356, "Hear the direction.")
    c.setFillColor(LIME)
    c.drawString(54, 295, "Own the moment.")
    para(c, "Technical architecture, measured evidence, mistakes and limits", 54, 235, 810, STYLE)
    c.setStrokeColor(LINE)
    c.line(54, 96, 905, 96)
    label(c, "Slides 2-7: 3-minute talk", 54, 69, MUTED, 13)
    label(c, "Slides 8-16: technical appendix and Q&A", 460, 69, MUTED, 13)
    c.showPage()


def slide_2(c):
    start(c, "What the prototype does", time="0:00-0:25", source="Source: app/static/index.html; app/vision/processor.py; ROADMAP.md")
    box(c, 50, 245, 255, 170, "Find ball", "YOLO11 detects a sports ball in a camera frame. The tracker selects a fresh target and estimates its horizontal image direction.")
    box(c, 352, 245, 255, 170, "Find goal", "OpenCV reads two printed ArUco markers. Their image midpoint gives left, center or right guidance.")
    box(c, 654, 245, 255, 170, "Aim Assist", "Ball and goal tracks run on the same frame. The two sounds alternate and each uses its own stereo pan.")
    label(c, "Scope", 50, 199)
    bullets(c, ["Designed for supervised football practice with headphones.",
                "Image direction is not physical distance, body alignment or a safe path."], 50, 179, 830)
    finish(c)


def slide_3(c):
    start(c, "System architecture", time="0:25-0:55", source="Source: app/main.py; app/vision/processor.py; app/static/js/{camera,websocket,audio}.js")
    stages = [
        (50, 250, 120, "Browser", "Camera + JPEG"),
        (195, 250, 120, "WebSocket", "One frame in flight"),
        (340, 250, 120, "FastAPI", "Validate + limit"),
        (485, 250, 120, "Vision", "YOLO + ArUco"),
        (630, 250, 120, "Tracker", "Freshness + alignment"),
        (775, 250, 135, "Audio", "Stereo cues"),
    ]
    for x, y, width, head, body in stages:
        box(c, x, y, width, 105, head, body, body_style=TINY, title_size=15)
    for x1, x2 in [(170, 194), (315, 339), (460, 484), (605, 629), (750, 774)]:
        arrow(c, x1, 302, x2, 302)
    box(c, 560, 110, 350, 105, "Local analytics", "Metadata queue to SQLite; no raw frames", body_style=TINY, title_size=15)
    arrow(c, 690, 250, 690, 217)
    note(c, "Live model instance is shared; target state is isolated per WebSocket connection.", 71)
    finish(c)


def slide_4(c):
    start(c, "One frame to one fresh result", time="0:55-1:25", source="Source: app/static/js/{live,websocket,camera}.js; app/main.py; app/vision/frames.py")
    steps = [
        (50, "Capture", "JPEG, frame ID, capture time"),
        (275, "Send", "WSS; at most one pending frame"),
        (500, "Process", "Decode, detect, track, return timings"),
        (725, "Check age", "Fresh -> sound; stale -> silence"),
    ]
    for x, head, body in steps:
        box(c, x, 280, 190, 125, head, body, body_style=TINY)
    for x in (241, 466, 691):
        arrow(c, x, 340, x + 31, 340)
    label(c, "Protocol guards", 50, 239)
    bullets(c, ["Default maximum 8 frames/s; JPEG at most 1.5 MB and 1280 x 1280 pixels.",
                "Frame ID rejects duplicates; server can return a throttling delay.",
                "Late responses, stopped camera or a lost connection stop directional audio."], 50, 220, 820, SMALL, 11)
    finish(c)


def slide_5(c):
    start(c, "Detection becomes distinct audio", time="1:25-2:05", source="Source: app/vision/{ball_detector,goal_detector,tracker}.py; app/static/js/{audio,live}.js")
    # Native vector diagram: camera image position maps to stereo pan.
    label(c, "Horizontal image position -> stereo pan", 50, 400)
    c.setStrokeColor(MUTED)
    c.setLineWidth(3)
    c.line(105, 356, 855, 356)
    for x, text in [(105, "LEFT"), (480, "CENTER"), (855, "RIGHT")]:
        c.setFillColor(LIME)
        c.circle(x, 356, 7, fill=1, stroke=0)
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(x, 327, text)
    box(c, 50, 130, 410, 155, "Football sound", "Soft two-note cue. Pulse rate and pitch rise as the fresh ball box appears larger; its pan follows the ball.", body_style=SMALL)
    box(c, 500, 130, 410, 155, "Goal sound", "Three short descending beeps. A stable centered goal plays a distinct confirmation chime once per centered episode.", body_style=SMALL)
    note(c, "Aim Assist alternates the sounds without overlap; either target can continue alone.", 83)
    finish(c)


def slide_6(c):
    start(c, "What the tests actually show", time="2:05-2:40", source="Source: README.md, offline benchmark of IMG_1522.MOV-IMG_1525.MOV")
    label(c, "Fresh track share on the same 369 sampled video frames", 50, 406, INK, 18)
    for y, name, value, color in [(332, "YOLO11 Nano / 640", 71.3, MUTED), (246, "YOLO11 Small / 960", 88.6, LIME)]:
        label(c, name, 50, y + 32, INK, 17)
        c.setFillColor(PANEL)
        c.roundRect(50, y - 7, 705, 27, 8, fill=1, stroke=0)
        c.setFillColor(color)
        c.roundRect(50, y - 7, 705 * value / 100, 27, 8, fill=1, stroke=0)
        label(c, f"{value:.1f}%", 780, y + 1, color, 22)
    label(c, "Tradeoff", 50, 173)
    para(c, "Median inference rose from 15.8 to 50.5 ms. Offline target losses fell from 12.5 to 2.8 per minute.", 50, 155, 840, SMALL)
    note(c, "These are tracking rates on one patterned ball - not labeled recall, precision or live iPhone FPS.", 75, RED)
    finish(c)


def slide_7(c):
    start(c, "What we can claim today", time="2:40-3:00", source="Source: ROADMAP.md; README.md; tests/")
    box(c, 50, 229, 410, 185, "Implemented", "Simulation; ball and goal recognition; Aim Assist; distinct stereo cues; stale-result silence; local metadata analytics.")
    box(c, 500, 229, 410, 185, "Needs field acceptance", "A physical-football iPhone run with AirPods; marker placement on goalposts; labeled ball and no-ball accuracy; cloud deployment check.")
    label(c, "Demo sequence", 50, 190)
    para(c, "Sound test -> live ball -> goal markers -> Aim Assist -> remove a target -> Stop assistance. If the camera fails, switch to the clearly labeled simulator.", 50, 171, 850, SMALL)
    note(c, "No obstacle detection, safe movement claim, measured distance or automatic shot decision.", 72, RED)
    finish(c)


def slide_8(c):
    start(c, "Backend ownership and state", kind="APPENDIX", source="Source: app/main.py; app/vision/processor.py; app/session_recorder.py")
    box(c, 50, 284, 258, 133, "Shared process", "FastAPI app and one YOLO model instance. A lock serializes prediction calls across clients.")
    box(c, 351, 284, 258, 133, "Per connection", "VisionProcessor, ball and goal trackers, frame limiter, last frame ID, optional session binding.")
    box(c, 652, 284, 258, 133, "Storage worker", "Bounded queue accepts frame metadata; SQLite writes happen after the vision response path.")
    label(c, "Why this split matters", 50, 240)
    bullets(c, ["Per connection state prevents one user's track from becoming another user's track.",
                "Shared model reduces repeated model loads but limits parallel CPU inference.",
                "If the queue fills, analytics may skip a frame and reports the error."], 50, 220, 840, SMALL)
    finish(c)


def slide_9(c):
    start(c, "Ball tracker decision path", kind="APPENDIX", source="Source: app/config.py; app/vision/{ball_detector,tracker}.py")
    box(c, 50, 285, 230, 120, "Candidate floor", "Model candidates begin at confidence 0.15; best candidate remains visible in Diagnostics.", body_style=TINY)
    box(c, 365, 285, 230, 120, "Acquire", "A 0.40 candidate can establish a fresh track. A retained track accepts an associated 0.25 candidate.", body_style=TINY)
    box(c, 680, 285, 230, 120, "Miss", "The last box may remain dashed, but it does not drive sound. After 500 ms, the track is lost.", body_style=TINY)
    arrow(c, 282, 345, 363, 345)
    arrow(c, 597, 345, 678, 345)
    label(c, "Association and recovery", 50, 245)
    bullets(c, ["Boxes are linked by overlap or nearby center, then the chosen candidate is smoothed.",
                "After expiry, a strong new detection can reacquire immediately; weaker recovery needs confirmation.",
                "Alignment requires 300 ms of fresh centered observations."], 50, 225, 840, SMALL)
    finish(c)


def slide_10(c):
    start(c, "Goal markers and image geometry", kind="APPENDIX", source="Source: app/vision/goal_detector.py; scripts/generate_markers.py")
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
    label(c, "Goal midpoint", 413, 338, LIME, 16)
    para(c, "Both expected IDs must be visible and in left-to-right order. Their image centers define the midpoint. One missing or reversed marker removes goal guidance; ball guidance can continue in Aim Assist.", 50, 117, 850, SMALL)
    finish(c)


def slide_11(c):
    start(c, "Audio and silence rules", kind="APPENDIX", source="Source: app/static/js/{audio,live}.js; tests/test_audio.mjs; tests/test_live.mjs")
    box(c, 50, 289, 260, 121, "Web Audio", "Oscillator -> gain envelope -> StereoPannerNode -> selected headphone output.", body_style=TINY)
    box(c, 350, 289, 260, 121, "Aim scheduler", "Ball and goal cues alternate; pending tones are cancelled before a conflicting cue.", body_style=TINY)
    box(c, 650, 289, 260, 121, "Stop path", "Stop, target loss, camera end, tab hide or connection loss silences active tones.", body_style=TINY)
    arrow(c, 312, 350, 347, 350)
    arrow(c, 612, 350, 647, 350)
    label(c, "Audible claims", 50, 238)
    bullets(c, ["Ball apparent size changes pulse rate and pitch, not measured distance or volume.",
                "Goal center chime is an image-centered confirmation, not body alignment.",
                "Browser cannot pair AirPods; the operating system selects audio output."], 50, 218, 835, SMALL)
    finish(c)


def slide_12(c):
    start(c, "Mistakes and what changed", kind="APPENDIX", source="Source: README.md, Diagnose persistent iPhone interruptions; ROADMAP.md")
    rows = [
        ("Model choice", "Roboflow access errors and worse early live results; retained local YOLO baseline."),
        ("Model misses", "A 40%+ candidate did not always mean fresh guidance; exposed rejection reasons."),
        ("Mobile geometry", "Portrait preview and boxes diverged; aligned overlay to decoded JPEG pixels."),
        ("Stale frames", "One report showed 17/26 frames too old at about 1 s; restored immediate JPEG encoding."),
        ("Analytics delay", "SQLite writes were on the response path; moved metadata writes to a bounded queue."),
    ]
    y = 410
    for cause, change in rows:
        c.setFillColor(PANEL)
        c.roundRect(50, y - 62, 860, 56, 8, fill=1, stroke=0)
        label(c, cause, 67, y - 27, LIME, 15)
        para(c, change, 235, y - 13, 650, SMALL, 42)
        y -= 70
    note(c, "The restored encoder is a targeted rollback; the full cause of every iPhone gap is unproven.", 46, RED)
    finish(c)


def slide_13(c):
    start(c, "Testing layers and evidence quality", kind="APPENDIX", source="Source: tests/; README.md benchmark sections; ROADMAP.md")
    rows = [
        ("Automated tests", "50 Python + 49 JavaScript tests passed at the last full run. They cover APIs, tracking, goal detection, audio, mobile mapping and flow."),
        ("Synthetic WebSocket", "A blank JPEG check verifies transport and real model execution, not ball recall."),
        ("Offline football", "369 samples from four clips of one patterned ball compare two profiles under the same replay method."),
        ("Live iPhone", "Prior diagnostics show intermittent stale frames; a new 60-second run with exported metadata is still needed."),
    ]
    y = 410
    for name, detail in rows:
        c.setFillColor(PANEL)
        c.roundRect(50, y - 74, 860, 68, 8, fill=1, stroke=0)
        label(c, name, 67, y - 35, LIME, 15)
        para(c, detail, 260, y - 12, 625, TINY, 51)
        y -= 82
    note(c, "Next measurements: labeled recall, precision, false-positive rate, box IoU and direction accuracy.", 53, RED)
    finish(c)


def slide_14(c):
    start(c, "Privacy, deployment and operational limits", kind="APPENDIX", source="Source: app/main.py; app/config.py; README.md Vercel preview and privacy sections")
    box(c, 50, 266, 410, 150, "Local HTTPS", "iPhone sends camera JPEGs to the Mac over WSS. Frames are processed in memory; SQLite stores only session metadata.")
    box(c, 500, 266, 410, 150, "Vercel preview", "Configuration exists, but live deployment is unverified. Cloud frames would leave the phone; SQLite in /tmp is not durable.")
    label(c, "Before a public release", 50, 226)
    bullets(c, ["Add authentication and clear cloud-processing copy; protect the deployment until then.",
                "Use durable storage for sessions and handle WebSocket duration/reconnect safely.",
                "Check model licensing and repeat iPhone performance tests on the hosted endpoint."], 50, 207, 840, SMALL)
    finish(c)


def slide_15(c):
    start(c, "Live demo and fallback", kind="APPENDIX", source="Source: README.md mobile test guide; ROADMAP.md open acceptance checks")
    y = 410
    for number, line in [
        ("01", "Check /api/health and select the intended YOLO11 Small / 960 local profile."),
        ("02", "Set AirPods output, test ball and goal sounds, then start the rear camera."),
        ("03", "Show ball left, center and right; then show both printed markers."),
        ("04", "In Aim Assist, remove one target and confirm the other cue continues."),
        ("05", "Remove all targets and press Stop assistance; audio must cease."),
    ]:
        label(c, number, 50, y - 11, LIME, 19)
        para(c, line, 109, y, 790, SMALL)
        y -= 63
    note(c, "Fallback: use Simulation, clearly labeled as synthetic; show the offline comparison separately.", 57, RED)
    finish(c)


def slide_16(c):
    start(c, "Two-minute Q&A", kind="APPENDIX", source="Source: README.md; ROADMAP.md")
    qa = [
        ("How accurate is the detector?", "We have an offline fresh-track share on 369 frames, but no independently labeled recall or precision. We will label ball and no-ball frames next."),
        ("Why did the iPhone lose guidance?", "One report showed responses around 1,000 ms old, beyond the 500 ms limit. Candidate absence and association also contribute. We need a new timed run to assign causes."),
        ("Can it guide movement or a shot?", "No. It reports camera-image direction only. A guide supervises practice; no obstacle sensing, distance in metres or shot-success decision exists."),
        ("Why not just host it now?", "The Vercel setup is a preview. We must verify large Python functions, live WebSocket performance, authentication and persistent analytics."),
    ]
    y = 416
    for q, a in qa:
        label(c, q, 50, y, LIME, 16)
        y = para(c, a, 50, y - 12, 850, SMALL) - 25
    finish(c)


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT), pagesize=(W, H), pageCompression=1)
    c.setTitle("BlindKick AI - Full Technical Presentation")
    c.setAuthor("BlindKick AI project")
    for slide in [slide_1, slide_2, slide_3, slide_4, slide_5, slide_6, slide_7,
                  slide_8, slide_9, slide_10, slide_11, slide_12, slide_13,
                  slide_14, slide_15, slide_16]:
        slide(c)
    c.save()
    print(OUT, PAGE)


if __name__ == "__main__":
    main()
