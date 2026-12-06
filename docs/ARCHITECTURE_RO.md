# BlindKick AI — ghidul tehnic al întregului sistem

Acest document este pentru două situații: un jurat care vrea să găsească repede codul relevant și un membru al echipei care vrea să înțeleagă sistemul suficient de bine ca să îl explice. Începem cu ideea, apoi urmărim un singur cadru de la cameră până la sunet. Numele de clase, fișiere și câmpuri JSON rămân în engleză deoarece așa apar în cod.

## 1. Ideea în 30 de secunde

BlindKick este un **prototip de antrenament supravegheat**, care transformă poziția orizontală **din imaginea camerei** într-un sunet stereo. Pentru minge folosește un detector YOLO, iar pentru poartă folosește doi markeri tipăriți ArUco, unul în stânga și unul în dreapta. Un modul de urmărire decide dacă observația este suficient de nouă și stabilă pentru ghidare. Sunetul este produs în navigatorul de pe telefon sau laptop, nu în server.

Trei moduri de lucru:

| Mod în cod | Ce caută | Ce produce |
| --- | --- | --- |
| `ball` | Mingea, prin YOLO | Direcția mingii și sunetul ei blând, cu două note. |
| `goal` | Ambii markeri ArUco | Mijlocul porții și trei semnale descendente. |
| `aim` | Mingea **și** ambii markeri, în același cadru | Două direcții independente; sunetele alternează. |

**Ce nu înseamnă „centru”:** ținta este în centrul **imaginii**, nu înseamnă că corpul utilizatorului este aliniat. Aplicația nu măsoară distanța în metri, nu vede toate obstacolele și nu decide dacă un șut este sigur. Este necesar un antrenor sau ghid.

### Dicționarul termenilor pe care îi folosim

| Termen | Înseamnă aici | De ce contează |
| --- | --- | --- |
| **Cadru / frame** | O singură imagine capturată de cameră. | Sistemul ia decizii repetate, cadru cu cadru. |
| **JPEG** | Imagine comprimată înainte de trimitere. | Reduce datele transmise, dar codificarea și rețeaua consumă timp. |
| **Bounding box / chenar** | Dreptunghiul `[x1, y1, x2, y2]` din jurul unei mingi detectate. | Centrul lui dă poziția orizontală. |
| **Candidat** | O propunere brută a modelului YOLO, cu un scor. | Poate fi respinsă de urmărire sau poate ajunge prea târziu. |
| **Țintă urmărită** | Candidatul acceptat după verificarea scorului și a poziției în timp. | Doar o observație proaspătă poate produce ghidare direcțională. |
| **Inferență** | Rularea modelului deja antrenat pe o imagine. | Este una dintre componentele latenței; nu înseamnă antrenarea modelului. |
| **FPS** | Cadre procesate pe secundă. | Arată ritmul, dar nu spune singur câte ținte sunt corecte. |
| **Latență / vechimea cadrului** | Timpul până la răspuns / timpul de la captură până la folosire. | O imagine poate fi corect detectată, dar inutilă dacă e prea veche. |
| **Pan stereo** | Distribuția sunetului între casca stângă și cea dreaptă. | Codifică poziția **în imagine**, nu distanța fizică. |

YOLO11 este un model preantrenat pentru clasa COCO `sports ball`; în acest proiect îl folosim pentru inferență, fără să pretindem că am antrenat un model nou. ArUco este o metodă de identificare a unor markeri tipăriți, nu încă un model AI. Fișierele mari ale modelelor și cheile private sunt excluse din Git.

## 2. Unde este fiecare componentă

```text
blindkick-ai/
├── app/
│   ├── main.py                 API HTTP, WebSocket, pornirea modelului
│   ├── config.py               praguri, limite și variabile de mediu
│   ├── vision/
│   │   ├── frames.py           validare și decodare JPEG
│   │   ├── rate_limit.py       maximum de cadre acceptate pe secundă
│   │   ├── ball_detector.py    YOLO → candidați minge
│   │   ├── goal_detector.py    ArUco → doi markeri → mijlocul porții
│   │   ├── tracker.py          identitatea și vechimea mingii
│   │   └── processor.py        coordonarea detecției și răspunsul JSON
│   ├── guidance/direction.py   poziție normalizată → direcție și pan stereo
│   ├── sessions.py            SQLite și calculele statisticilor
│   ├── session_recorder.py    coada de scriere a metadatelor
│   └── static/
│       ├── index.html          cele patru file vizibile
│       ├── styles.css          afișarea pe laptop și telefon
│       └── js/
│           ├── app.js          evenimentele interfeței
│           ├── camera.js       acces cameră și captură JPEG
│           ├── websocket.js    un singur cadru în așteptare
│           ├── live.js         bucla live, vechime, chenar, sunet
│           ├── audio.js        semnale stereo și oprire
│           ├── preview_geometry.js  coordonate JPEG → ecran
│           ├── simulator.js    mod sintetic, fără cameră
│           ├── guidance.js     regula de direcție pentru simulare
│           └── analytics.js    afișarea sesiunilor
├── scripts/                    HTTPS, markeri, diagnostic, măsurători
├── tests/                      teste Python și JavaScript
├── docs/                       arhitectură, rulare, testare, găzduire
├── CONTRIBUTING.md             fluxul de lucru al echipei
├── ROADMAP.md                  stadiul funcțiilor și verificările rămase
└── README.md                   intrarea rapidă pentru jurați
```

**Traseu rapid prin cod:** deschideți întâi [interfața](../app/static/index.html), apoi [bucla live](../app/static/js/live.js), [ruta WebSocket](../app/main.py), [procesorul](../app/vision/processor.py) și [motorul audio](../app/static/js/audio.js). Comportamentul fiecărei părți se poate verifica în [teste](../tests/).

## 3. Arhitectura: cine execută ce

```mermaid
flowchart LR
    subgraph Telefon_sau_laptop[Navigator pe telefon sau laptop]
      C[Camera] --> J[Canvas + codificare JPEG]
      J --> W[Client WebSocket]
      A[Motor Web Audio] --> H[Căști / AirPods selectate în sistem]
      UI[Interfață + chenar + verificarea vechimii] --> A
    end
    W -->|JSON: imagine, ID, mod| S[FastAPI pe Mac sau server]
    S --> V[Validare JPEG și limitarea ratei]
    V --> P[VisionProcessor]
    P --> Y[YOLO: candidați minge]
    P --> M[OpenCV ArUco: markeri]
    Y --> T[Urmărirea mingii]
    M --> G[Urmărirea porții]
    T --> R[Rezultat JSON]
    G --> R
    R -->|direcție, vârstă, scor, chenar| UI
    R --> Q[Coadă de metadate]
    Q --> DB[(SQLite local)]
```

Serverul încarcă **un singur model YOLO** la pornire. Pentru fiecare conexiune WebSocket creează separat un `VisionProcessor`, cu propriile stări pentru minge și poartă. Astfel, ținta urmărită pentru un utilizator nu devine ținta altuia. Un `Lock` în [detector](../app/vision/ball_detector.py) ordonează apelurile la modelul comun. Asta economisește încărcarea mai multor modele, dar limitează procesarea simultană.

FastAPI servește interfața și API-ul din aceeași origine. Pe laptop, `http://127.0.0.1:8000` folosește `ws://`. Pentru iPhone folosim HTTPS local și `wss://` pe o rețea privată. [Ghidul de configurare iPhone](RUNNING.md#try-on-an-iphone-over-local-https) descrie certificatul și adresa exactă.

## 4. Urmărim un singur cadru, pas cu pas

### Pasul A — captură în navigator

[CameraCapture](../app/static/js/camera.js) cere acces la camera aleasă după apăsarea butonului. Imaginea video este desenată într-un `canvas` la dimensiunile permise de configurație. `canvas.toDataURL('image/jpeg', 0.82)` produce un JPEG codificat, care este trimis ca text base64. Captura poartă lățimea, înălțimea și timpul local al navigatorului.

[VisionSocket](../app/static/js/websocket.js) acceptă **un singur cadru trimis și încă neconfirmat**. Dacă nu primește răspuns în două secunde, închide conexiunea. Această regulă împiedică acumularea unui șir de cadre vechi; nu garantează însă un FPS constant.

Mesajul trimis arată schematic astfel; `image` conține JPEG-ul, nu textul literal din exemplu:

```json
{
  "frame_id": 42,
  "mode": "aim",
  "image": "<JPEG codificat base64>",
  "session_id": "<ID opțional, 32 de caractere hexazecimale>",
  "captured_at_ms": 81703
}
```

`captured_at_ms` este timpul monotonic al navigatorului, util pentru a calcula vechimea pe acel dispozitiv; nu îl scădem direct din ceasul serverului. Serverul înregistrează separat `received_at_ms` pentru statistici.

### Pasul B — acceptarea și validarea pe server

Ruta `/ws/vision` din [app/main.py](../app/main.py) verifică originea conexiunii, ID-ul imaginii, modul și ID-ul opțional al sesiunii. [frames.py](../app/vision/frames.py) validează formatul base64 și JPEG, apoi îl decodează prin OpenCV. Configurația implicită permite cel mult **8 cadre/s**, **1,5 MB/JPEG** și **1280 × 1280 pixeli** decodați. Cadrele duplicate ori trimise prea repede primesc răspuns `dropped` sau `throttled`, cu timpul recomandat până la următoarea încercare.

### Pasul C — detecția mingii și a porții

În `ball` sau `aim`, [BallDetector](../app/vision/ball_detector.py) apelează YOLO pentru clasa COCO `sports ball`. Rezultatul este o listă de **candidați**, fiecare cu `bbox = [x1, y1, x2, y2]` și un scor. Scorul este o valoare a modelului, nu o probabilitate calibrată că ghidarea este sigură. Pragul minim pentru afișarea candidaților este **0,15**.

În `goal` sau `aim`, [GoalDetector](../app/vision/goal_detector.py) caută markerii `DICT_4X4_50` cu ID-urile implicite **0** și **1**. Ambii trebuie să fie vizibili și în ordinea stânga-dreapta. Mijlocul porții este media centrelor lor din imagine. Dacă unul lipsește ori ordinea este inversată, nu se produce o direcție pentru poartă. Un singur marker nu este suficient.

[VisionProcessor](../app/vision/processor.py) rulează ramurile necesare modului curent și pune rezultatele într-un singur răspuns. În `aim`, câmpul `target` reprezintă **poarta**, iar `ball_target` reprezintă **mingea**. Cele două stări de urmărire rămân independente.

### Pasul D — acceptarea și urmărirea unei ținte

[BallTracker](../app/vision/tracker.py) distinge un **candidat YOLO** de o **țintă acceptată**:

| Situație | Regula implicită | Ce se întâmplă |
| --- | --- | --- |
| Nu există țintă activă | Scor ≥ **0,40** | Se poate iniția urmărirea. |
| Ținta există deja | Scor ≥ **0,25** **și** asociere spațială | Urmărirea poate continua. |
| Recuperare după pierdere, scor 0,25–0,40 | Asociere cu poziția anterioară și două confirmări recente | Evită reluarea grăbită a unei ținte slabe. |
| Nicio detecție acceptată | Cel mult **500 ms** de la ultima observație recentă | Ultimul chenar poate fi arătat punctat, dar **nu produce direcție audio**. |
| Peste 500 ms fără observație recentă | Ținta expiră | Identitatea este pierdută, sunetul direcțional se oprește. |

Asocierea folosește suprapunerea chenarelor (`IoU`) sau apropierea centrelor. Dacă apar mai multe mingi, selecția ține cont de poziția deja urmărită. Coordonatele chenarului sunt netezite pentru a reduce tremuratul. O poziție centrată devine `aligned` abia după **300 ms** de observații recente și centrate. `aligned` înseamnă exclusiv centru în imagine.

[Răspunsul JSON](../app/vision/processor.py) conține, între altele, `frame_id`, `mode`, `status`, `target`, `track`, `detection_age_ms`, `candidate_count`, `max_candidate_confidence`, `candidate_rejection_reason`, `processing_ms` și `inference_ms`. `target` este observația proaspătă folosită pentru ghidare; `track` poate fi doar poziția veche, afișată punctat. În `aim` apar și câmpurile separate `ball_target` și `ball_track`.

### Pasul E — direcția stereo

[direction.py](../app/guidance/direction.py) transformă centrul orizontal al chenarului, pe o imagine de lățime `W`, astfel:

```text
u = ((x1 + x2) / 2) / W        # poziție normalizată, între 0 și 1
pan = 2 × u − 1               # −1 stânga, 0 centru, +1 dreapta
```

Pentru poartă, în loc de centrul chenarului mingii folosim media coordonatelor orizontale ale markerilor. Poziția este netezită printr-o **medie mobilă exponențială**: `pan_nou = 0,35 × pan_curent + 0,65 × pan_vechi`. Pragul de centru este **±0,15**, iar o histereză de **0,04** evită schimbările dese stânga/centru/dreapta când ținta se mișcă puțin în jurul limitei.

Exemplu: dacă mingea este la `u = 0,25`, atunci `pan = −0,5`: sunetul se aude mai mult în stânga. Dacă este la `u = 0,5`, `pan = 0`: sunet central. Aceasta este **geometrie 2D a imaginii**, nu poziția 3D a utilizatorului sau a mingii.

### Pasul F — verificarea finală în navigator și sunetul

[LiveAssistant](../app/static/js/live.js) calculează vechimea imaginii de la captură până la afișare. Dacă depășește **500 ms**, ignoră rezultatul pentru sunet. Un temporizator separat oprește ghidarea și când nu mai vine nicio observație recentă. Oprirea camerei, pierderea conexiunii, ascunderea filei și butonul Oprire opresc sunetele active.

[AudioEngine](../app/static/js/audio.js) creează sunetul prin `AudioContext`, `OscillatorNode`, `GainNode` și `StereoPannerNode`:

- **Mingea:** două note sinusoidale blânde. Când chenarul mingii pare mai mare, ritmul și înălțimea cresc. **Volumul nu crește** și nu se calculează o distanță în metri.
- **Poarta:** trei semnale scurte, descendente și mai înalte; pentru o poartă centrată stabil există un sunet distinct de confirmare, o dată pentru fiecare episod de centrare.
- **Asistență la țintire:** sunetele alternează fără suprapunere, fiecare cu propriul `pan`. Dacă dispare mingea, poarta poate continua; dacă dispare un marker, mingea poate continua.

Navigatorul folosește ieșirea audio selectată de sistemul de operare. Aplicația **nu conectează** singură AirPods.

### Pasul G — chenarele și statisticile

[preview_geometry.js](../app/static/js/preview_geometry.js) transformă coordonatele chenarului din JPEG în coordonatele previzualizării prin scalarea `contain` și deplasările corespunzătoare. `devicePixelRatio` reglează claritatea stratului desenat. Această transformare schimbă **doar afișarea**; direcția audio vine din coordonatele imaginii procesate.

[SessionRecorder](../app/session_recorder.py) pune metadatele într-o coadă limitată și le scrie în fundal în [SQLite](../app/sessions.py). Imaginile brute **nu sunt salvate implicit**. Dacă se umple coada, aplicația raportează că unele statistici au lipsit; ghidarea continuă după regulile de siguranță. Fila Analytics arată măsurători din sesiunile live; Simularea nu este inclusă. Fila Coach a fost scoasă din interfață, deși API-ul pentru evenimente manuale încă există.

## 5. De ce există Simularea separat

[Simulatorul](../app/static/js/simulator.js) creează ținte sintetice în JavaScript; [guidance.js](../app/static/js/guidance.js) aplică aceleași reguli de direcție fără JPEG, YOLO sau WebSocket. Acest mod permite explicarea stereo și testarea butonului Oprire chiar dacă modelul nu se poate încărca. Interfața îl etichetează explicit ca **simulare**. Nu este dovadă că recunoașterea mingii funcționează pe teren.

## 6. Configurația și de ce am ales-o

Valorile implicite sunt în [app/config.py](../app/config.py). Modelul implicit este **YOLO11 Nano / 640** pentru pornire ușoară. Scriptul [run_https.py](../scripts/run_https.py) oferă opțiunea `--football-profile`, care selectează explicit **YOLO11 Small / 960** pentru testul local cu mingea filmată. Este o configurație de test măsurată pe acele clipuri, nu o promisiune de funcționare pe orice minge sau telefon. Roboflow este o alternativă opțională, instalată separat; nu este necesară pentru traseul principal.

Comparația offline a folosit **369 de imagini** din **patru clipuri cu aceeași minge colorată**, la aproximativ 8 imagini/s:

| Configurație | Cadre cu candidat ≥0,40 | Cadre cu țintă urmărită recent | Pierderi/minut | Inferență mediană | JPEG median |
| --- | ---: | ---: | ---: | ---: | ---: |
| YOLO11 Nano / 640 | 69,7% | 71,3% | 12,5 | 15,8 ms | 47,8 KB |
| YOLO11 Small / 960 | 87,3% | 88,6% | 2,8 | 50,5 ms | 89,2 KB |

**Interpretarea corectă:** Small a urmărit mingea mai des pe aceste imagini, dar a cerut mai mult timp de inferență și mai multe date transmise. Procentul de cadre urmărite **nu este „acuratețe” sau „recall”**: nu avem chenare etichetate independent și un set util de imagini fără minge. Rezultatul nu include camera iPhone în direct, Wi-Fi sau latența AirPods. Detaliile și comenzile de repetare sunt în [ghidul de testare](TESTING.md#tests).

## 7. Greșeli, diagnostic și ce am învățat

1. **Un candidat de 40% nu însemna automat ghidare.** Modelul poate propune o minge, dar urmărirea o poate respinge din cauza asocierii sau răspunsul poate fi deja prea vechi. Panoul Diagnostic arată separat candidatul, ținta selectată, motivul respingerii și starea mecanismului de expirare.
2. **Poziția chenarului pe iPhone a fost neclară.** Previzualizarea verticală, JPEG-ul și stratul desenat pot avea dimensiuni diferite. Am făcut transformarea explicită a coordonatelor și o vedere a JPEG-ului exact procesat. Testul fizic complet în ambele orientări rămâne deschis.
3. **Unele imagini au sosit prea târziu.** Un raport iPhone a arătat 17 din 26 de cadre peste limita de 500 ms, unele aproape de 1 s. Am revenit la codificarea JPEG imediată și am instrumentat capturarea, codificarea, programarea, transportul și procesarea. Nu pretindem că am dovedit cauza tuturor întârzierilor.
4. **Scrierile SQLite întârziau răspunsul.** O coadă limitată le-a mutat în fundal. Un test local a arătat o îmbunătățire mică a timpului median dus-întors, dar nu stabilește performanța pe iPhone.
5. **Serviciul Roboflow a avut erori de acces 401 și un rezultat inițial mai slab.** Am păstrat YOLO local ca traseu implicit. Fără un test etichetat controlat, nu afirmăm că alternativa este mereu mai slabă.

Pentru o problemă nouă, verificăm în această ordine: **s-a capturat imaginea? → a ajuns la server? → există candidat? → a fost acceptat de urmărire? → are sub 500 ms? → există sunet și ieșire stereo?** Așa evităm să schimbăm modelul pentru o problemă de cameră, transport, afișare sau căști.

## 8. Testare și stare reală

Din directorul `blindkick-ai`, cu mediul Python activ:

```bash
python -m pytest -q
node --test tests/*.mjs
```

La ultima rulare completă documentată au trecut **50 de teste Python și 49 JavaScript**. Testele acoperă validarea mesajelor, limitele de cadre, urmărirea, markerii, sunetul, previzualizarea mobilă, sesiunile și oprirea. Testele automate folosesc și imagini sau modele simulate; nu pot înlocui verificarea pe teren.

**De verificat înainte de o demonstrație supravegheată:** iPhone cu minge fizică și configurația Small / 960, markerii montați pe poartă, direcția percepută prin AirPods, cadrele în portret și peisaj, pierderea țintei, mut, modul vocal, pierderea conexiunii și Oprire. Pentru evaluarea detectorului trebuie imagini etichetate cu și fără minge, din medii diferite, pentru precizie, rata de detectare, alarme false, suprapunerea chenarelor și direcția corectă.

## 9. Găzduire, confidențialitate și limite

Local, iPhone trimite JPEG-urile prin WSS către Mac, unde sunt procesate în memorie. SQLite reține doar metadate. Certificatul local este necesar pentru camera Safari; cheia privată și fișierele modelului nu se pun în Git.

[Configurația Vercel](../vercel.json) este pentru **previzualizare tehnică** și nu este validată ca serviciu public. O găzduire cloud ar trimite imaginile în afara telefonului și ar necesita informare clară, protejarea accesului, testarea conexiunii WebSocket și stocare persistentă pentru sesiuni. SQLite în `/tmp` nu este durabil pe Vercel. Nu prezentăm această configurație drept produs gata de lansare.

## 10. Cum explicăm sistemul unui jurat în două minute

> „BlindKick ia imagini JPEG din camera telefonului și trimite un singur cadru la un moment dat către FastAPI. YOLO găsește candidați pentru minge, iar OpenCV citește doi markeri ArUco pentru poartă. Un modul de urmărire verifică scorul, potrivirea cu ținta anterioară și vechimea observației. Transformăm coordonata orizontală din imagine într-o poziție stereo: stânga, centru sau dreapta. Navigatorul produce două sunete distincte pentru minge și poartă; în Asistență la țintire ele alternează. Dacă rezultatul depășește 500 ms sau se pierde camera, ghidarea direcțională se oprește. Am testat componentele automat și am comparat două modele pe 369 de cadre, dar mai avem de făcut evaluarea etichetată și testul complet pe iPhone cu AirPods. Este un prototip de antrenament supravegheat, nu un sistem de navigație sau o garanție de șut sigur.”

Pentru prezentarea cronometrată de trei minute și întrebări, folosiți [PDF-ul](../output/pdf/blindkick-full-technical-presentation.pdf) și [notițele](../output/pdf/blindkick-technical-presenter-notes.md).
