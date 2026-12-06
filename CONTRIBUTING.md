# Cum contribuim la BlindKick AI

Acest proiect are un repository Git comun. Fiecare membru lucrează pe propria ramură și face commituri cu **propria identitate GitHub**. Pull requestul arată schimbarea, testele și cine a contribuit. [README](README.md) este intrarea rapidă, [arhitectura](docs/ARCHITECTURE_RO.md) explică modulele, iar [ROADMAP](ROADMAP.md) arată verificările deschise.

## 1. Accesul colegilor

Dacă repository-ul este în contul personal al unui membru, proprietarul intră pe GitHub la **Settings → Collaborators → Add people**, invită numele de utilizator GitHub al colegului, iar colegul acceptă invitația. [Pașii oficiali GitHub](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository) descriu interfața actuală. Un coleg cu acces poate crea o ramură și o poate împinge în repository. Dacă nu primește acces, poate propune o schimbare printr-un fork și un pull request, conform [ghidului GitHub pentru ramuri și forkuri](https://docs.github.com/en/pull-requests/concepts/writing-code-for-a-project).

Nu împărțiți parole, tokenuri sau o singură identitate Git. Fiecare lucrează din contul propriu, chiar dacă folosește același calculator.

## 2. Identitatea commiturilor

Fiecare coleg configurează **în copia sa locală** un nume și o adresă de email asociată contului GitHub. Poate folosi adresa `noreply` din setările GitHub dacă vrea să țină emailul personal privat. Înlocuiți valorile exemplu de mai jos cu cele proprii. Nu puneți emailurile colegilor în acest fișier.

```bash
git config user.name "Numele tău"
git config user.email "adresa-ta-asociata-cu-GitHub"
git config --get user.name
git config --get user.email
```

GitHub folosește adresa din commit pentru a-l asocia profilului. [Instrucțiunile GitHub pentru emailul de commit](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address) explică și varianta `noreply`. Configurația de mai sus este **locală repository-ului**, astfel nu schimbă celelalte proiecte ale colegului.

## 3. O schimbare, o ramură, un pull request

Din copia clonată a repository-ului, actualizați `main` și creați o ramură cu un nume legat de sarcină:

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/nume-scurt
```

Faceți o schimbare reală și verificabilă. Exemple potrivite: un test pentru un caz lipsă, îmbunătățirea accesibilității unui control, corectarea unei erori de afișare, un set de măsurători reproductibil sau documentație tehnică bazată pe cod. Folosiți [ROADMAP](ROADMAP.md) pentru lucrările încă deschise. Nu marcați o verificare manuală ca finalizată dacă nu a fost făcută pe dispozitivul real.

```bash
python -m pytest -q
node --test tests/*.mjs
git status --short
git add -p
git commit -m "Descriere concretă a schimbării"
git push -u origin feat/nume-scurt
```

`git add -p` selectează schimbările din fișiere deja urmărite. Pentru un fișier nou, folosiți separat `git add calea/fișierului-nou`. Verificați `git status --short` înainte de commit ca să nu includeți fișiere locale sau secrete.

Deschideți apoi un **pull request către `main`** pe GitHub, descrieți ce ați modificat și ce ați testat, apoi cereți verificarea unui coleg. Folosiți [modelul de pull request](.github/pull_request_template.md). Un colaborator poate folosi o ramură în repository; fără acces de scriere, folosește un fork și deschide un PR către proiectul principal. [GitHub explică acest flux](https://docs.github.com/en/pull-requests/concepts/writing-code-for-a-project).

## 4. Cum apare contribuția fiecăruia

- **Cel mai clar:** colegul face propriile commituri cu emailul asociat contului său, deschide un PR, iar schimbarea este integrată în `main`. Astfel se văd autorul commitului, PR-ul și revizia.
- **Lucru făcut împreună în același commit:** folosiți `Co-authored-by: Nume <email-asociat-GitHub>` numai pentru persoanele care au participat efectiv. Cereți fiecăruia adresa pe care vrea să o folosească; poate fi adresa GitHub `noreply`. [Documentația GitHub despre coautori](https://docs.github.com/en/pull-requests/how-tos/commit-changes/creating-a-commit-with-multiple-authors) explică formatul.
- **Alte contribuții reale:** comentariile de revizie și PR-urile arată munca de colaborare. Pentru contribuția în graficul profilului, GitHub are [criterii legate de email și ramura implicită](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference). Graficul „Contributors” se bazează pe commituri ajunse în ramura implicită; [GitHub explică și întârzierile de actualizare](https://docs.github.com/en/enterprise-cloud@latest/repositories/viewing-activity-and-data-for-your-repository/viewing-a-projects-contributors).

În prezent, istoricul existent este atribuit unui singur cont Git. Nu schimbăm retroactiv autorii și nu adăugăm coautori fictivi. Colegii vor apărea pe GitHub după ce contribuțiile lor reale sunt integrate.

## 5. Ce verificăm la revizie

- Schimbarea rezolvă o problemă descrisă și are un domeniu clar.
- Testele relevante trec; dacă verificarea necesită iPhone, AirPods sau o minge fizică, PR-ul spune ce a fost testat efectiv și ce rămâne deschis.
- Simularea și detecția live rămân distincte. Un chenar păstrat sau un rezultat vechi nu produce ghidare direcțională.
- Nicio imagine brută de cameră, cheie privată, certificat secret, fișier `.env` sau greutate de model nu intră în commit.
- README, ghidurile și testele sunt actualizate dacă se schimbă comportamentul aplicației.

Pentru o introducere rapidă în cod, urmați [traseul unui cadru](docs/ARCHITECTURE_RO.md#4-urmărim-un-singur-cadru-pas-cu-pas).
