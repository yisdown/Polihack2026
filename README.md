# BlindKick AI

**BlindKick AI** este un prototip de antrenament supravegheat pentru fotbaliști nevăzători sau cu deficiențe de vedere. Camera detectează mingea cu YOLO și poarta cu doi markeri ArUco; aplicația transformă poziția lor orizontală din imagine în semnale audio stereo.

*English: BlindKick is a supervised football training prototype that turns camera-image direction into stereo cues.*

> Prototipul nu detectează obstacole și nu măsoară distanța sau orientarea corpului. Direcția din imagine nu confirmă o cale sigură sau reușita unui șut. Validarea completă pe iPhone, cu minge, markeri pe poartă și AirPods, este încă necesară.

## Funcționalități

- **Simulation:** demonstrație sintetică fără cameră, model sau server AI.
- **Find ball:** detecție YOLO, urmărire a observațiilor recente și sunet stereo blând. Pulsul se accelerează când mingea apare mai mare în imagine; mărimea aparentă nu este o distanță măsurată.
- **Find goal:** doi markeri ArUco identifică stâlpul stâng și drept; centrul lor din imagine produce trei bipuri descendente cu panoramare stereo.
- **Aim assist:** alternează sunetele mingii și porții fără suprapunere. Dacă o țintă dispare, ghidarea celeilalte continuă; un centru stabil al porții produce un singur chime de confirmare a imaginii.
- **Analytics și Settings:** metadate locale de sesiune, diagnostic, teste separate ale sunetelor și calibrare stânga/centru/dreapta.

## Arhitectură

```mermaid
flowchart LR
    A[Camera iPhone / laptop] --> B[Browser: JPEG și ID cadru]
    B -->|WSS / WS, un cadru în așteptare| C[FastAPI]
    C --> D[YOLO: candidați minge]
    C --> E[OpenCV ArUco: doi markeri]
    D --> F[Urmărire și verificarea vechimii]
    E --> F
    F -->|Poziție în imagine și stare| G[Browser: sunet stereo și chenar]
    F --> H[(SQLite: doar metadate)]
```

**Traseul codului:** [interfață](app/static/index.html) → [captură](app/static/js/camera.js) → [WebSocket](app/static/js/websocket.js) → [server](app/main.py) → [procesare](app/vision/processor.py) → [tracker](app/vision/tracker.py) și [markeri](app/vision/goal_detector.py) → [ghidare](app/static/js/live.js) → [audio](app/static/js/audio.js). [Configurația](app/config.py), [sesiunile](app/sessions.py) și [testele](tests/) completează sistemul.

Detaliile tehnice sunt în [arhitectura explicată](docs/ARCHITECTURE_RO.md). [Prezentarea tehnică PDF](output/pdf/blindkick-full-technical-presentation.pdf) conține diagrame și rezultatele experimentelor.

## Pornire dintr-o clonă nouă

Este necesar **Python 3.11** și acces la internet la prima pornire pentru instalarea pachetelor și descărcarea modelului YOLO. Node.js 20+ este necesar numai pentru testele JavaScript. Pe macOS, dacă lipsește `python3.11`, instalați-l cu `brew install python@3.11`.

```bash
git clone https://github.com/yisdown/Polihack2026.git
cd Polihack2026
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Deschideți `http://127.0.0.1:8000` pe același calculator. În altă filă, verificați `http://127.0.0.1:8000/api/health`: `"live_vision": true` înseamnă că modelul mingii este pregătit; `"goal_vision": true` indică suportul pentru markerii porții. Prima pornire poate descărca `yolo11n.pt`; dacă modelul nu se încarcă, câmpul `model_error` explică problema. **Simulation** poate fi folosită fără model.

În **Settings**, testați separat sunetul mingii și al porții, apoi panoramarea stânga/centru/dreapta. În **Live assistant**, permiteți accesul la cameră și alegeți **Find ball**, **Find goal** sau **Aim assist**. Pentru poartă folosiți [markerul stâng](app/static/markers/goal_left_0.svg) și [markerul drept](app/static/markers/goal_right_1.svg), tipăriți la 100% pe A4. Apăsați **Stop assistance** pentru a închide camera și ghidarea. Proba fizică se face cu ghid sau antrenor.

Pentru iPhone, camera Safari necesită HTTPS pe o rețea locală privată, un certificat de încredere și adresa IP **actuală** a calculatorului. Pașii compleți sunt în [ghidul de rulare](docs/RUNNING.md#try-on-an-iphone-over-local-https). Nu există un link public de demonstrație validat; fiecare instalare locală rulează aplicația completă pe propriul server. Modelele descărcate, certificatele și baza de date locală sunt excluse din Git.

## Teste și rezultate

```bash
python -m pytest -q
node --test tests/*.mjs
```

La ultima rulare au trecut **50 teste Python și 49 JavaScript**. Pe 369 de cadre din patru clipuri locale cu aceeași minge, proporția cadrelor cu țintă urmărită recent a fost **71,3%** pentru YOLO11 Nano / 640 și **88,6%** pentru YOLO11 Small / 960. Aceasta este o măsură de continuitate pe materialul testat, nu precizie sau recall pe imagini etichetate independent. Metodologia și limitele sunt în [ghidul de testare](docs/TESTING.md).

## Stadiu și limite

Codul pentru simulare, detecție, urmărire, audio și statistici este implementat și testat automat. Rămân de verificat detecția, direcția percepută în AirPods și oprirea ghidării pe iPhone, cu minge fizică și ambii markeri montați pe poartă. Cadrele brute sunt procesate în memorie și nu sunt salvate implicit. Configurația de găzduire cloud nu este validată ca serviciu public.
