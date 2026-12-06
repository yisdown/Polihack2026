# BlindKick AI — notițe pentru prezentarea tehnică

Primele șapte diapozitive formează prezentarea de **trei minute**. Diapozitivele 8–16 sunt detalii pentru cele **două minute de întrebări**. Demonstrația în direct este opțională: o problemă de cameră sau rețea nu trebuie să consume timpul prezentării. PDF-ul scurt anterior rămâne un rezumat; PDF-ul cu 16 diapozitive este prezentarea tehnică completă.

## Discursul de trei minute

| Timp | Diapozitiv | Ce spunem |
| --- | --- | --- |
| 0:00–0:25 | 1–2 | „BlindKick este un prototip pentru antrenament supravegheat al fotbaliștilor nevăzători sau cu deficiențe de vedere. Transformă poziția orizontală a mingii și a porții marcate în sunet stereo. Nu stabilește dacă deplasarea sau șutul sunt sigure.” Arătăm cele trei moduri. |
| 0:25–0:55 | 3 | „Navigatorul capturează un JPEG și trimite câte o imagine prin WebSocket. Serverul FastAPI verifică datele, YOLO caută mingea, iar OpenCV citește markerii ArUco. Urmărirea este separată pentru fiecare conexiune; navigatorul generează sunetul.” Urmărim săgețile din diagramă. |
| 0:55–1:25 | 4 | „Răspunsul conține ID-ul imaginii, detecțiile și duratele etapelor. Folosim direcția doar când observația este recentă. Dacă răspunsul întârzie, camera se oprește sau conexiunea cade, sunetul se oprește. Preferăm liniștea unei direcții vechi.” |
| 1:25–2:05 | 5 | Redăm cele două sunete din Setări. „Mingea are două note mai blânde. Când apare mai mare în imagine, ritmul și înălțimea cresc, dar aceasta nu este o distanță în metri. Poarta are trei semnale descendente. Fiecare țintă are propria direcție stereo; modul Asistență la țintire alternează sunetele. Poarta centrată produce un sunet distinct de confirmare.” |
| 2:05–2:40 | 6 | „Am comparat două configurații pe aceleași 369 de imagini din patru clipuri cu aceeași minge. Proporția imaginilor cu țintă urmărită recent a crescut de la 71,3% la 88,6%. Timpul median de inferență a crescut de la 15,8 la 50,5 ms. Aceasta este disponibilitatea urmăririi offline, nu precizie sau rată de detectare măsurată pe imagini etichetate.” |
| 2:40–3:00 | 7 | „Funcțiile principale sunt implementate și testate automat. Mai trebuie un test complet pe iPhone, cu minge reală, markeri și AirPods, plus imagini etichetate pentru măsurarea detecției. Găzduirea cloud este încă o previzualizare tehnică.” Ne oprim aici. |

### Dacă facem o demonstrație în direct

Pornim serverul HTTPS local cu configurația măsurată YOLO11 Small / 960, pregătim iPhone, AirPods, mingea și doi markeri tipăriți. Verificăm că `/api/health` indică disponibilitatea viziunii în direct. În Setări, testăm sunetele la volum confortabil. În asistentul în direct, arătăm mingea la stânga, centru și dreapta. Arătăm ambii markeri, activăm Asistență la țintire, ascundem pe rând câte o țintă și apăsăm Oprire. Confirmăm liniștea când țintele dispar sau asistența este oprită. Dacă demonstrația cu camera devine instabilă, trecem imediat la Simulare și spunem clar că pozițiile sunt sintetice.

## Arhitectura explicată

### Captură și transport

După acțiunea utilizatorului, navigatorul solicită accesul la cameră, desenează imaginea într-un canvas și o codifică JPEG. Mesajul WebSocket conține ID-ul imaginii, modul, JPEG-ul codificat și, opțional, ID-ul sesiunii și momentul capturii. Clientul permite o singură imagine trimisă și încă neconfirmată. Configurația implicită limitează serverul la opt imagini pe secundă, JPEG-ul la 1,5 MB și imaginea decodată la 1280 × 1280 pixeli. Duplicatele sau imaginile trimise prea repede primesc un răspuns de respingere ori limitare. HTTPS și WSS permit accesul la camera telefonului în configurația locală.

### Detecția și urmărirea mingii

YOLO11 detectează clasa COCO „sports ball”. Configurația implicită folosește modelul Nano cu intrare 640; configurația locală explicită pentru fotbal folosește Small cu intrare 960. Modelul raportează candidați de la scorul 0,15. Un candidat cu minimum 0,40 poate iniția urmărirea; o țintă deja urmărită poate păstra un candidat asociat cu minimum 0,25. Asocierea folosește suprapunerea chenarelor sau apropierea centrelor. Netezirea poziției și pragurile cu histerezis reduc oscilația între stânga și dreapta. După o imagine fără detecție, ultimul chenar poate rămâne punctat doar ca indiciu vizual, fără sunet. După 500 ms fără observație recentă, ținta expiră. Confirmarea unei poziții centrate cere 300 ms de observații recente. Aceste praguri sunt alegeri de funcționare, nu probabilități calibrate de siguranță.

### Poarta și Asistența la țintire

OpenCV caută implicit markerii ArUco din dicționarul `DICT_4X4_50`, cu ID-urile 0 și 1. Ambii trebuie să fie vizibili, în ordine stânga-dreapta. Centrele lor în imagine definesc mijlocul porții. Sistemul nu reconstruiește poziția 3D, orientarea fizică sau distanța. În Asistență la țintire, detecția mingii și a porții rulează pe aceeași imagine, cu stări de urmărire separate. Dacă mingea dispare, sunetul porții poate continua. Dacă lipsește un marker, sunetul mingii poate continua; sunetul porții necesită ambii markeri.

### Sunet și oprire sigură

Web Audio creează oscilatoare, contururi de volum și poziționare stereo prin `StereoPannerNode`. Mingea folosește două note blânde, iar poarta trei semnale scurte, descendente și mai înalte. Asistența la țintire le programează fără suprapunere. O poartă centrată stabil produce o confirmare distinctă o singură dată pentru fiecare episod de centrare. Mărimea aparentă a mingii modifică ritmul și înălțimea, nu volumul și nu indică metri reali. Navigatorul nu conectează singur AirPods; utilizatorul le alege în sistemul de operare. Oprirea asistenței, camera închisă, fila ascunsă, conexiunea pierdută, ținta absentă și răspunsurile vechi opresc ghidarea direcțională. Opțiunile de mut și ghidare vocală necesită verificare manuală pe dispozitivul folosit.

### Statistici și confidențialitate

Serverul local păstrează în SQLite metadate despre imagini procesate: timp, mod, scor, starea urmăririi, durate și evenimente explicite despre încercări introduse prin API. Implicit, nu stochează imaginile brute ale camerei. O coadă limitată mută scrierea în SQLite în afara traseului răspunsului vizual; dacă se umple, lipsa înregistrării este raportată. Simularea nu intră în statisticile de detecție în direct. Fila Coach a fost eliminată din interfața actuală, deci rezultatele manuale ale șuturilor se introduc acum numai prin API. Pe Vercel, baza SQLite din `/tmp` este temporară și nu este comună tuturor instanțelor.

## Rezultatele și formularea lor corectă

Comparația a folosit 369 de imagini eșantionate la aproximativ opt cadre pe secundă din patru videoclipuri locale ale aceleiași mingi de interior, cu model colorat. Imaginile au fost redimensionate, codificate JPEG și rejucate prin model și urmărire. Nano / 640: candidat cu scor ≥0,40 în 69,7% dintre imagini, țintă urmărită recent în 71,3%, 12,5 pierderi ale țintei pe minut și inferență mediană de 15,8 ms. Small / 960: candidat în 87,3%, țintă urmărită recent în 88,6%, 2,8 pierderi pe minut și inferență mediană de 50,5 ms. JPEG-urile au fost mai mari pentru Small: mediană 89,2 KB față de 47,8 KB.

Imaginile nu au chenare etichetate independent și nu includ un set util de scene fără minge. **Nu numim aceste procente „acuratețe”, „precizie” sau „recall”.** Comparația nu măsoară FPS-ul în direct pe iPhone, întârzierea Bluetooth sau siguranța pe teren.

O rejucare separată, de 30 de imagini după încălzirea aplicației, a măsurat timpul median dus-întors prin WebSocket: 39,4 ms cu scrierea statisticilor în răspunsul vechi și 34,6 ms cu noua coadă. Între rulări poate exista variație de CPU. Concluzia tehnică sigură este că răspunsul nu mai așteaptă fiecare scriere SQLite. Acest test local exclude camera, Wi-Fi, afișarea și sunetul.

La ultima rulare completă au trecut **50 de teste Python și 49 JavaScript**. Acestea acoperă pragurile direcției, urmărirea, poarta, generarea markerilor, WebSocket, sunetul, suprapunerea mobilă, sesiunile și oprirea sigură. Testele sintetice nu demonstrează rata de detectare în lumea reală sau direcția percepută prin AirPods.

## Greșeli și corecții — cum le explicăm sincer

1. **Roboflow și potrivirea modelului.** Modelul opțional a dat inițial erori de acces 401 și a părut mai slab în prima comparație în direct. Am păstrat YOLO local ca alegere implicită. Nu am demonstrat că Roboflow este universal mai slab; comparația inițială nu a fost un test controlat, etichetat.
2. **Candidat versus ghidare.** Un candidat peste 40% nu a fost acceptat mereu de urmărire. Diagnostic afișează separat scorul candidatului, ținta selectată, motivul respingerii și starea mecanismului care oprește rezultatele vechi. Un scor mare nu garantează sunet valid.
3. **Alinierea pe ecranul vertical.** Dimensiunile previzualizării, coordonatele JPEG și dimensiunile stratului desenat diferă pe telefon. Acum mapăm chenarele din imaginea decodată la scara și deplasarea previzualizării. Un test fizic în orientare verticală și orizontală rămâne de făcut.
4. **Imagini vechi pe iPhone.** Un raport arăta 17 din 26 de imagini peste limita de 500 ms, unele aproape de 1.000 ms, la circa 2,3 imagini procesate pe secundă. Într-un cadru, timpul de rețea și server afișat era numai 27 ms; inferența singură nu explică întregul decalaj. Am revenit la codificarea JPEG imediată și am adăugat durate pentru captură, codificare, programare, rețea și verificarea vechimii. Este o corecție țintită, nu dovada cauzei tuturor întârzierilor.
5. **Scrierea sesiunilor pe traseul răspunsului.** SQLite adăuga întârziere direct la fiecare rezultat. Coada limitată separă scrierile. Dacă statisticile eșuează, oprirea ghidării rămâne funcțională, iar pierderile de metadate sunt vizibile.
6. **Concentrarea prezentării.** Fila Coach a fost eliminată deoarece distrăgea de la demonstrația cu minge, poartă și sunet. Cerința de antrenament supravegheat rămâne.

## Limite și următoarele experimente

- Facem un test de 60 s cu minge staționară pe iPhone, folosind Small / 960, și exportăm jurnalul de metadate. Măsurăm capturile și procesările pe secundă, vechimea imaginilor, timpul dus-întors, opririle pentru imagini vechi, candidații ratați și urmăririle acceptate. Repetăm cu mișcare lentă, obstacol parțial, ascundere completă și reapariție.
- Etichetăm independent imagini cu și fără minge, din medii diferite. Măsurăm rata de detectare, precizia, alarmele false, suprapunerea chenarelor și corectitudinea stânga/centru/dreapta. Țintele propuse de 95% pentru minge staționară și 90% pentru minge în mișcare lentă sunt încă neverificate.
- Testăm markerii montați pe o poartă reală și direcția percepută prin AirPods, pe dispozitivul final, cu un ghid. Verificăm orientarea camerei, chenarele, opțiunile mut și voce, și butonul Oprire.
- Tratăm Vercel ca previzualizare până verificăm dimensiunea funcțiilor, latența WebSocket, autentificarea, protejarea găzduirii, informarea privind procesarea în cloud și stocarea persistentă. În cloud, imaginile părăsesc telefonul; textul actual despre procesarea locală trebuie actualizat.
- Verificăm licența modelului Ultralytics înaintea distribuirii comerciale.

## Răspunsuri pentru cele două minute de întrebări

**Cât de precis este?** „Am măsurat 88,6% imagini cu țintă urmărită recent într-un test offline pe 369 de imagini ale unei singure mingi. Nu putem declara încă precizia sau rata reală de detectare. Avem nevoie de imagini pozitive și negative etichetate.”

**De ce YOLO și ArUco?** „Mingea poate apărea în multe poziții, deci detectorul propune candidați. Markerii cu ID cunoscut arată explicit partea stângă și dreaptă a porții. Ambele necesită observații recente.”

**De ce se oprește sunetul când mingea apare pe ecran?** „Previzualizarea camerei poate fi înaintea răspunsului procesat. Candidatul poate fi sub prag, poate să nu corespundă țintei urmărite sau poate ajunge prea târziu. După 500 ms oprim sunetul deoarece direcția veche poate induce în eroare.”

**Sunetul indică distanța?** „Nu. O minge aparent mai mare accelerează ritmul și ridică puțin tonul. Zoomul, unghiul și mărimea mingii schimbă dimensiunea din imagine. Este doar un indiciu relativ.”

**Poate înlocui antrenorul sau ghidul?** „Nu. Nu detectează obstacole, alinierea corpului sau siguranța șutului. Antrenamentul rămâne supravegheat.”

**Este găzduit online?** „Configurația Vercel există în Git, dar o lansare în direct nu a fost validată. Stocarea statisticilor și informarea privind datele camerei trebuie rezolvate înainte de lansare.”

## Cod și documentație de referință

- Prezentare și stadiu: [README.md](../../README.md), [ROADMAP.md](../../ROADMAP.md). Măsurători: [docs/TESTING.md](../../docs/TESTING.md).
- Server și WebSocket: [app/main.py](../../app/main.py), [app/config.py](../../app/config.py), [app/vision/frames.py](../../app/vision/frames.py).
- Minge și poartă: [app/vision/ball_detector.py](../../app/vision/ball_detector.py), [app/vision/tracker.py](../../app/vision/tracker.py), [app/vision/goal_detector.py](../../app/vision/goal_detector.py), [app/vision/processor.py](../../app/vision/processor.py).
- Navigator: [app/static/js/camera.js](../../app/static/js/camera.js), [app/static/js/websocket.js](../../app/static/js/websocket.js), [app/static/js/live.js](../../app/static/js/live.js), [app/static/js/audio.js](../../app/static/js/audio.js).
- Teste: [tests/](../../tests/).
