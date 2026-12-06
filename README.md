# BlindKick AI

**BlindKick AI** este un prototip de antrenament supravegheat pentru fotbaliști nevăzători sau cu deficiențe de vedere. Camera detectează mingea cu YOLO și poarta prin doi markeri ArUco; aplicația transformă poziția lor orizontală din imagine în semnale stereo.

*English summary: BlindKick is a supervised football training prototype that turns camera-image direction into stereo cues.*

> **Stadiu:** codul pentru simulare, detecție, urmărire, sunet și statistici este implementat. Testarea completă pe iPhone, cu minge, markeri montați pe poartă și AirPods, rămâne deschisă. Aplicația nu detectează obstacole și nu confirmă poziția corpului, distanța sau siguranța unui șut.

## Pentru jurați: începeți aici

| Dacă aveți... | Deschideți | Ce vedeți |
| --- | --- | --- |
| 1 minut | [Prezentarea tehnică PDF](output/pdf/blindkick-full-technical-presentation.pdf) | Problema, arhitectura, datele măsurate și limitele. |
| Pregătiți demonstrația | [Ghidul demo de 3 minute și Q&A](docs/DEMO_RO.md) | Verificare automată, probă pe iPhone, traseul prezentării și răspunsuri scurte. |
| 5 minute | [Turul codului și explicația sistemului](docs/ARCHITECTURE_RO.md) | Diagramă, traseul unui cadru, algoritmi, sunet, teste și greșeli corectate. |
| Timp de rulat proiectul | [Pornire locală](#run) și [testare](#tests) | Aplicația pe laptop și comenzile pentru testele automate. |
| Timp de verificat deciziile | [ROADMAP.md](ROADMAP.md) și [rezultatele măsurate](#tests) | Ce este implementat, ce este încă de verificat și compromisul dintre modele. |

**Traseul principal prin cod:** [interfața](app/static/index.html) → [captură](app/static/js/camera.js) → [transport WebSocket](app/static/js/websocket.js) → [server](app/main.py) → [procesare vizuală](app/vision/processor.py) → [urmărire](app/vision/tracker.py) / [markeri](app/vision/goal_detector.py) → [ghidare în interfață](app/static/js/live.js) → [sunet](app/static/js/audio.js). [Configurația](app/config.py), [statisticile](app/sessions.py) și [testele](tests/) completează traseul.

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

Simularea funcționează fără cameră sau model. Interfața oferă **Simulation**, **Live assistant**, **Analytics** și **Settings**. În modul **Aim Assist**, sunetele mingii și porții alternează. [Notițele în română pentru prezentare](output/pdf/blindkick-technical-presenter-notes.md) includ un discurs de trei minute și răspunsuri pentru întrebări.

**Dovezi verificabile:** 50 de teste Python și 49 JavaScript trec. Într-o comparație offline pe 369 de cadre cu aceeași minge, proporția cadrelor cu țintă urmărită recent a fost 71,3% pentru YOLO11 Nano / 640 și 88,6% pentru YOLO11 Small / 960. Aceste valori **nu reprezintă precizia detectorului**; lipsesc imagini etichetate independent și un test complet pe iPhone.

## Ghidurile detaliate

- [Arhitectura explicată de la început la sfârșit](docs/ARCHITECTURE_RO.md) — pentru a înțelege codul și a-l prezenta.
- [Ghidul demonstrației tehnice](docs/DEMO_RO.md) — preflight, pași pe iPhone, discursul de trei minute și întrebări.
- [ROADMAP.md](ROADMAP.md) — stadiul fiecărei funcții și verificările manuale rămase.
- [CONTRIBUTING.md](CONTRIBUTING.md) — cum lucrează colegii pe ramuri și primesc atribuirea corectă pe GitHub.
- Ghiduri complete: [rulare și iPhone prin HTTPS](docs/RUNNING.md), [teste și diagnostic](docs/TESTING.md), [găzduire și confidențialitate](docs/DEPLOYMENT.md).

Simularea nu are nevoie de cameră, model AI, GPU, abonament sau serviciu extern. Sunetul folosește ieșirea audio selectată în sistemul de operare; navigatorul nu conectează singur AirPods.

## Run

Din rădăcina repository-ului (directorul care conține `app/`), cu Python 3.11:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Deschideți `http://127.0.0.1:8000`. Simularea funcționează fără model; prima pornire a detecției live poate descărca modelul YOLO. Pentru iPhone și HTTPS, profilul de fotbal, markerii tipăriți și alternativele de cameră, consultați [ghidul de rulare](docs/RUNNING.md).

## Tests

```bash
python -m pytest -q
node --test tests/*.mjs
```

Ultima verificare: **50 Python și 49 JavaScript trecute**. Rezultatele pe clipuri, comenzile de măsurare și diagnosticul iPhone sunt în [ghidul de testare](docs/TESTING.md). Procentul de cadre urmărite din acest proiect nu este o măsură de precizie/recall pe imagini etichetate.

## Contribuții și stadiu

Pentru fiecare schimbare: ramură proprie, commituri cu identitatea reală a autorului, teste relevante și pull request. Instrucțiunile pentru echipă sunt în [CONTRIBUTING.md](CONTRIBUTING.md); contribuțiile integrate se pot vedea în [graficul GitHub Contributors](https://github.com/yisdown/Polihack2026/graphs/contributors). Stadiul funcțiilor și verificările manuale rămase sunt în [ROADMAP.md](ROADMAP.md). Configurația Vercel este doar o previzualizare tehnică; detaliile sunt în [ghidul de găzduire](docs/DEPLOYMENT.md).
