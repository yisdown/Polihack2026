# Demonstrația tehnică BlindKick AI

Acest ghid pregătește demonstrația de **3 minute** și întrebările de **2 minute**. Proiectul este un prototip de antrenament supravegheat. Camera oferă direcții în imagine; nu măsoară distanța, orientarea corpului, obstacolele sau reușita șutului.

## Înainte de prezentare

1. Din rădăcina `blindkick-ai`, activați mediul Python 3.11 și verificați că modelul `yolo11s.pt`, markerii tipăriți și certificatul local există. Conectați Mac-ul și iPhone-ul la aceeași rețea privată. Alegeți AirPods ca ieșire audio a iPhone-ului.
2. Aflați **adresa IP curentă a Mac-ului** din Network Settings sau cu `ipconfig getifaddr en0`. Dacă IP-ul s-a schimbat, generați din nou certificatul pentru IP-ul nou, `localhost` și `127.0.0.1`, apoi reporniți serverul. Instrucțiunile pentru `mkcert` și instalarea certificatului pe iPhone sunt în [RUNNING.md](RUNNING.md#try-on-an-iphone-over-local-https).
3. Porniți serverul din rădăcina repository-ului:

   ```zsh
   source .venv/bin/activate
   python scripts/run_https.py --cert certs/blindkick.pem --key certs/blindkick-key.pem --lan --football-profile
   ```

4. În alt terminal, din același director, rulați verificarea automată. Înlocuiți exemplul cu IP-ul curent al Mac-ului:

   ```zsh
   .venv/bin/python scripts/demo_preflight.py --lan-ip 192.168.1.23
   ```

   Scriptul verifică modelul, fișierele markerilor, TLS, starea detectorului, intrarea YOLO de 960 px și captura de 960 sau 720 px, interfața și rutele markerilor. Rulează împotriva serverului **deja pornit**; nu verifică fizic iPhone-ul sau AirPods. Dacă testul eșuează, remediul apare sub `Before the demo`.
5. Pe iPhone, deschideți `https://<IP-ul-curent-al-Mac-ului>:8443` în Safari. În **Settings**, apăsați **Start audio**, **Test Ball Sound**, **Test Goal Sound** și **Test left / center / right** la volum confortabil.
6. În **Live assistant**, verificați camera spate, mingea reală la stânga/centru/dreapta, ambii markeri ArUco tipăriți la 100% pe A4 și modul **Aim assist**. Mingea și poarta trebuie să aibă indicii sonore distincte, alternate, fără suprapunere. Ascundeți mingea: rămâne doar sunetul porții. Ascundeți un marker: rămâne doar sunetul mingii. Apăsați **Stop assistance**: camera și audio se opresc. Faceți proba cu un ghid/coach, fără deplasare sau șut bazat numai pe aplicație.

Dacă nu aveți minge sau markeri la prezentare, arătați **Simulation** și spuneți explicit că datele sunt sintetice. Un test live incomplet nu trebuie descris ca validare pe teren. Înregistrările locale din [TESTING.md](TESTING.md) ilustrează comparația a 369 de cadre, nu acuratețea pe un set etichetat.

## Traseu de 3 minute

| Timp | Ce arătați | Explicația tehnică |
| --- | --- | --- |
| 0:00–0:25 | Problema și interfața | Direcția mingii și a porții este codificată în stereo pentru un prototip supravegheat. |
| 0:25–1:05 | Diagrama din [prezentare](../output/pdf/blindkick-full-technical-presentation.pdf) sau [ARCHITECTURE_RO.md](ARCHITECTURE_RO.md) | Safari captează JPEG, trimite prin WebSocket la FastAPI; YOLO găsește mingea, OpenCV ArUco găsește cei doi markeri. |
| 1:05–1:45 | Live assistant și Aim assist | Trackerul validează observațiile recente. Browserul alternează sunetul blând al mingii cu trei bipuri descendente pentru poartă; fiecare are panoramare stereo proprie. |
| 1:45–2:20 | Testele audio, apoi acoperirea țintelor | Fiecare sursă audio dispare când propria țintă se pierde; după 500 ms fără detecție proaspătă nu există ghidaj direcțional pentru acea țintă. |
| 2:20–3:00 | [Testele](TESTING.md) și limitele | 50 teste Python, 49 JavaScript la ultima verificare; comparația offline pe 369 de cadre a favorizat YOLO11 Small/960. Nu avem măsurare a distanței, evaluare independentă de precizie/recall sau validare completă iPhone + AirPods + poartă. |

[Notițele vorbitorului](../output/pdf/blindkick-technical-presenter-notes.md) oferă formularea completă, iar [PDF-ul](../output/pdf/blindkick-full-technical-presentation.pdf) conține diagramele. Lăsați serverul pornit și tabul iPhone pregătit înainte de cronometru.

## Întrebări probabile în 2 minute

| Întrebare | Răspuns scurt |
| --- | --- |
| De ce doi markeri pe poartă? | Centrul din imagine este mijlocul dintre markerii identificați; dacă lipsește unul, direcția porții se oprește. |
| Ce înseamnă „mai aproape” în audio? | Mărimea aparentă a mingii în imagine schimbă frecvența pulsului; nu este o distanță măsurată. |
| De ce YOLO11 Small/960? | Pe cele patru clipuri locale, procentul cadrelor cu urmă proaspătă a crescut de la 71,3% la 88,6%; este o comparație pe acel material, nu o garanție generală. |
| Ce salvați? | SQLite păstrează metadate de sesiune; cadrele brute nu sunt salvate implicit. |
| Ce se întâmplă dacă rețeaua sau detecția cade? | Observațiile vechi nu produc ghidaj direcțional; interfața arată ținta pierdută, iar Stop oprește camera și sunetul. |
| Cât de aproape este de folosire reală? | Arhitectura și testele automate sunt pregătite pentru demonstrație; testarea completă pe iPhone cu minge, markeri și AirPods rămâne deschisă. |

## Unde găsiți codul

[README](../README.md) → [captură](../app/static/js/camera.js) → [WebSocket](../app/static/js/websocket.js) → [server](../app/main.py) → [detector minge](../app/vision/ball_detector.py) și [detector poartă](../app/vision/goal_detector.py) → [tracker](../app/vision/tracker.py) → [ghidare](../app/static/js/live.js) → [audio](../app/static/js/audio.js). [ROADMAP.md](../ROADMAP.md) separă implementarea de validarea rămasă.
