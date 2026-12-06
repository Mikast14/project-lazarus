# Project Lazarus — persoonlijke notities van Mika

Dit bestand is persoonlijk en staat in `.git/info/exclude`. Het wordt niet gecommit of gepusht.
Praat Nederlands met mij.

## Wat het project is

Een interactieve cybersecurity-challenge in de stijl van *Interstellar*. De speler bedient de
navigatiecomputer van de Endurance bij het zwarte gat Gargantua en bezoekt drie stille
onderzoeksstations: Miller, Mann en Edmunds. Doel: een filmische ervaring, geen dashboard.

- Repo: https://github.com/Mikast14/project-lazarus (publiek)
- Live site: https://mikast14.github.io/project-lazarus/
- Team: Mika (eigenaar van de repo), Fabio, Anselm
- Bedoelde omgeving voor de challenge: een Linux-VM op TryHackMe

## Het plan

Volgorde: Endurance → Gargantua → Miller → Mann → Edmunds → Mission Complete.
Elke planeet heeft twee kwetsbaarheden en één flag.

| Planeet | Thema | Kwetsbaarheden | Beloning |
|---|---|---|---|
| Miller | Oceaanstation | 1. Te weinig toegangscontrole op interne noodberichten. 2. Opgeslagen sensordata onvoldoende beschermd. | Flag 1 + transmissie naar Mann |
| Mann | Bevroren station | 3. Simulatiedata en echte metingen niet gescheiden. 4. Wijzigingen aan rapporten worden niet gelogd. | Flag 2 + transmissie naar Edmunds |
| Edmunds | Landingssysteem | 5. Herkomst en integriteit van landingsadvies niet gecontroleerd. 6. Gewone gebruikers mogen landingsadvies wijzigen. | Flag 3 + bevestiging van Edmunds |

Valse aanwijzing: het verouderde landingsadvies voor Mann, afkomstig uit een oude simulatie.

Regels uit het plan:
- De frontend mag geen flags, oplossingen of beschermde informatie bevatten.
- Missievoortgang moet komen van geverifieerde backend-events, niet van het bezoeken van een pagina.
- Kwetsbare functies blijven binnen de trainingsomgeving.

## Stack

- Frontend: React + TypeScript, Tailwind CSS, Three.js met React Three Fiber, Motion. Gebouwd met Vite.
- Backend: Python Flask met SQLite.
- Navigatie in de frontend gaat via URL-hashes (`#miller`), zonder routing-library.

## Mappen en bestanden

- `frontend/src/Scene.tsx` — zwart gat (ray-traced shader), planeten, sterren, Endurance, camera.
- `frontend/src/App.tsx` — HUD en navigatie.
- `frontend/src/data.ts` — placeholder-data voor de stations.
- `frontend/src/stations/` — `Miller.tsx`, `Mann.tsx`, `Edmunds.tsx`.
- `frontend/src/Intro.tsx` — openingsbriefing (ongeveer 15 seconden, één keer per browsersessie).
- `frontend/src/Surface.tsx` — landingsplaats-weergave per planeet (platte illustraties).
- `frontend/src/Minigame.tsx`, `sound.ts` — de shooter-minigame en gesynthetiseerd geluid.
- `frontend/src/backend.ts` — alle aanroepen naar de backend: status, wie is ingelogd, inloggen.
- `frontend/src/Login.tsx` — logt de speler automatisch in als `rookie` en toont dat in de HUD.
- `backend/app.py` — start Flask, sluit de login en de drie planeten aan.
- `backend/database.py` — de gedeelde tabellen `users` en `progress`, en `get_flag()`.
- `backend/auth.py` — `POST /api/login`, `GET /api/me` en `@login_required` voor endpoints.
- `backend/miller.py`, `mann.py`, `edmunds.py` — per planeet de tabellen, endpoints en testdata.
- `backend/seed.py` — bouwt de database opnieuw op met `rookie` en `commander`.
- `backend/test_edmunds.py` — tests voor de login en het landingsadvies.
- `backend/test_miller.py` — tests voor de Miller-berichten en de bewuste fout van KAN-40.
- `.github/workflows/publish.yml` — publiceert de site bij elke push naar `main`.

## Draaien

```powershell
cd frontend
npm run dev
```

Daarna http://localhost:5173 openen. `npm run build` draait `tsc && vite build`.

De backend, in een tweede terminal (macOS; op Windows `.venv\Scripts\python`):

```bash
cd backend
.venv/bin/python seed.py                  # database opnieuw opbouwen; toont het wachtwoord van commander
FLASK_DEBUG=1 .venv/bin/python app.py     # poort 5001; FLASK_DEBUG=1 herlaadt bij wijzigingen
.venv/bin/python -m unittest              # de tests
```

Na een wijziging aan een tabel moet iedereen `seed.py` opnieuw draaien.
Git 2.56.1 en Node.js 26.13.1 staan op deze pc; de npm-pakketten zijn al geïnstalleerd.

## Git-afspraken

- Branches: `main`, `fabio`, `mika`, `anselm`, en `gh-pages` (alleen de gebouwde site).
- Ik werk op `mika`. Niet rechtstreeks op `main` committen zonder dat ik het vraag.
- Teamafspraak: wijzigingen gaan via een Pull Request naar `main`.
- **Elke push naar `main` zet de live site binnen ongeveer een minuut online.** Vraag het dus eerst.
- `gh-pages` nooit met de hand aanpassen; de workflow overschrijft die branch.
- Stand op 1 december 2026: Fabio's KAN-38 staat in `main` (pull requests #4 en #5), KAN-46 en
  de login ook (pull request #6), en KAN-47 en KAN-48 ook (pull request #8). Daarmee is heel
  Edmunds behalve het Verify-veld (KAN-49) in `main`. `anselm` loopt achter en moet `main` binnenhalen.
  Miller (KAN-40, KAN-41, KAN-42) staat in `main` via pull request #7, gemerged op 1 december.
  Na het binnenhalen moet iedereen `seed.py` opnieuw draaien: de Miller-tabellen zijn veranderd.
  Controleer dit met `git fetch` voordat je erop vertrouwt.

## Wat nooit in de repo mag

- **Flags en oplossingen.** De repo is publiek. De map `backend` wordt sinds Fabio's commit niet
  meer genegeerd, dus alles wat daarin komt is voor iedereen leesbaar.
- **Het muziekbestand** (`frontend/public/music.mp3`). Het is een commerciële opname; de app valt
  terug op het ingebouwde orgel.

## Wat af is

- Gargantua-thuisscherm met drie klikbare planeten, vluchten en camera-overgangen.
- Stationsschermen met getypte laatste berichten en landingsplaats-weergave.
- Intro, einde (`?complete` achter de URL), minigame met multiplier, pulse en wrak.
- 4K-ondersteuning en automatische resolutieverlaging; 60 fps gemeten op een Mac Studio.
- Automatisch publiceren naar GitHub Pages.

### Gedaan op 1 december 2026

- **Backend op poort 5001** (pull request #3). Poort 5000 is op macOS bezet door AirPlay, waardoor
  de HUD de backend altijd als offline toonde.
- **KAN-38, database-schema, testgebruikers en seed-script** (Fabio, pull request #4). Gedeelde
  tabellen `users` (met wachtwoord-hash en rol `crew` of `officer`) en `progress` (één rij per
  opgeloste planeet). Elke planeet heeft een eigen bestand met tabellen, testdata en een
  `/status`-endpoint. Flags komen uit `FLAG_MILLER`, `FLAG_MANN` en `FLAG_EDMUNDS`.
- **`seed.py` werkt ook op macOS** (pull request #5). De wachtwoord-hash gebruikt nu pbkdf2, omdat
  de Python van macOS geen scrypt heeft.
- **Inloggen.** `POST /api/login` zet de gebruiker in de sessie-cookie van Flask, `GET /api/me`
  zegt wie er is ingelogd, en `@login_required` beschermt een endpoint. De frontend logt de speler
  automatisch in als `rookie`; er is bewust geen inlogformulier. Als `commander` inloggen kan nog
  met bijvoorbeeld curl, om te testen.
- **KAN-46, kwetsbaarheid 5.** `GET` en `POST /api/edmunds/advice`. Een advies heeft een herkomst
  en een handtekening (HMAC met `ADVICE_KEY`); in de controle zit de bewuste fout. De nieuwe kolom
  `created_by` legt vast welke gebruiker een advies indiende; dat wordt het bewijs voor vlag 3.
  Het ontwerp met de oplossing staat in het privé-document "KAN-46: ontwerp kwetsbaarheid 5",
  niet in deze repo.
- **KAN-47, kwetsbaarheid 6.** `PUT /api/edmunds/advice/<id>` wijzigt de tekst van een advies en
  legt in `updated_by` vast wie dat deed. Het endpoint controleert wel de login, maar bewust niet
  de rol. Een advies uit de testdata dat door een `crew`-gebruiker is gewijzigd, wordt het tweede
  bewijs voor vlag 3.
- **KAN-48, het Edmunds-scherm aan de API.** Het scherm toont de landingsadviezen uit de backend
  en ververst ze elke tien seconden. Officieren krijgen een formulier om een advies te wijzigen;
  voor `crew` is dat verborgen. `GET /api/edmunds/transmission` telt hoeveel van de twee fouten
  een `crew`-gebruiker heeft aangetoond en geeft vlag 3 pas terug bij twee. De vlag komt uit
  `FLAG_EDMUNDS` en staat dus nooit in de frontend. De atmosfeer, de landingsplaatsen en het
  kamplogboek zijn nog vaste gegevens in de frontend.
- **Edmunds speelbaar vanaf het scherm (3 december, nog niet gecommit).** Gelijkgetrokken met Miller
  en Mann, voor spelers die vijf maanden op de opleiding zitten. Nieuw paneel SUBMIT ADVICE voor
  iedereen, dat de weigering van de backend letterlijk toont. Het wijzigformulier staat nu voor
  `crew` verborgen in de pagina (`hidden`) in plaats van weggelaten. De teller "faults 0 / 2" is
  van het scherm; hij zit nog wel in het antwoord van `/api/edmunds/transmission`. De testdata heeft
  acht adviezen in plaats van drie, als ruis. Nieuwe testdata alleen op site `edmunds` zetten:
  het landingsplan van Mann toont elke `mann`-rij. Na het binnenhalen `seed.py` opnieuw draaien.
- **De twee Edmunds-fouten hangen aan elkaar (3 december, nog niet gecommit).** `PUT
  /api/edmunds/advice/<id>` werkt alleen nog als de gebruiker zelf een ander advies in het systeem
  heeft staan. Crew kan niet tekenen en komt dus alleen via kwetsbaarheid 5 aan een eigen advies.
  De rol wordt nog steeds bewust niet gecontroleerd. `POST /api/edmunds/advice` weigert een advies
  dat al in het systeem staat (409), anders kon je een getekend advies uit de lijst opnieuw insturen.
  Het wijzigformulier toont nu het antwoord van de backend. De privé-walkthrough "Edmunds
  walkthrough: vlag 3" beschrijft nog de oude route en moet worden bijgewerkt.
- **Hintsysteem met TARS (3 en 4 december, nog niet gecommit).** Knop ASK TARS op het
  navigatiescherm en op elk stationsscherm. `frontend/src/Tars.tsx` tekent de robot in 3D: hij
  loopt binnen, draait naar de lezer, volgt de muis en maakt bij elke nieuwe regel een gebaar. Bij
  het sluiten spreidt hij zijn platen tot een wiel en rolt hij weg (`LEAVE_S`). Het venster met de
  tekstwolk is `Guidance` in `ui.tsx`.
  De speler kiest niets: `GET /api/hints/<n>` in `app.py` bepaalt zelf waar hij is. Op een
  stationsscherm is dat dat station (`?planet=`); op het navigatiescherm het eerste station in
  missievolgorde dat nog niet in de tabel `progress` staat. Binnen een station bepaalt het
  planeetbestand de stap, met een functie `hints(conn)` die de hints voor die stap teruggeeft, van
  vaag naar specifiek; NEXT HINT loopt daar doorheen. Edmunds kijkt welke van de twee fouten al
  zijn aangetoond. Sinds KAN-49 schrijft `/api/verify` naar `progress`, dus TARS
  volgt de speler ook op het navigatiescherm. Miller heeft `hints(conn)` (zie hieronder); Anselm
  moet het nog toevoegen aan `mann.py`, tot dan zegt TARS dat hij voor Mann niets heeft.
  Een nieuwe hint kan één keer per dertig minuten (`HINT_WAIT_S` in `app.py`); de backend houdt dat
  bij in de tabel `hints_given`. Een hint die al gegeven is kan altijd opnieuw gelezen worden.
  `seed.py` draaien zet de wachttijd terug. Bekeken via losse schermafbeeldingen, niet in de echte app.
- **Miller-hints (Fabio, 6 december, via `fabio-test` in `main`).** `hints(conn)` in
  `miller.py` met drie stappen van elk drie hints: het geheime bericht vinden, het spoor naar het
  archief volgen, het archief ontsleutelen. Omdat Miller niets wegschrijft, houdt de nieuwe tabel
  `miller_events` bij welke stap `crew` heeft gehaald (`internal_read`, `archive_opened`); officers
  tellen niet mee. Na `miller` in `progress` (KAN-49) geeft TARS een gratis statusregel. Regel 81 van
  `test_edmunds.py` aangepast: Miller heeft nu wel hints. Na het binnenhalen `seed.py` opnieuw draaien.
- **KAN-49, missievoortgang en planeten op slot (5 december, nog niet gecommit, niet in de browser
  bekeken).** `POST /api/verify` met `{"flag": ...}` vergelijkt met de drie vlaggen en zet het
  station in `progress`; `GET /api/progress` geeft `{"recovered": [...]}`. `station_lock` in `app.py`
  weigert `/api/mann/...` tot Miller is opgelost en `/api/edmunds/...` tot Mann is opgelost (403);
  `/status` blijft open. `get_flag()` geeft zonder omgevingsvariabele nu voor alle drie
  `FLAG{local-placeholder-<planeet>}`, zodat je lokaal alles kunt doorspelen. Frontend: `PROGRESS`
  in `data.ts` is weg; `useRecovered()` en `setRecovered()` in `backend.ts` houden de voortgang bij
  voor de teller, de bakens, het wrak bij Mann en het eindscherm. Een planeet op slot toont LOCKED
  en weigert de klik. Zonder backend (live site) staat niets op slot. `test_mann.py` en
  `test_edmunds.py` zetten de eerdere stations in `progress`. Voortgang wissen: `seed.py`.
- **Twee beveiligingsfixes.** Flask start alleen nog in debug-modus met `FLASK_DEBUG=1`, en
  `/api/users` werkt alleen nog als je bent ingelogd.
- **Tests.** `backend/test_edmunds.py` test de login, de invoercontrole en het landingsadvies.
  Eén test slaagt alleen zolang de bewuste fout erin zit.
- **Afspraken over het schema** staan in het privé-document "KAN-38: voorstel databaseschema".
- **De oplossing van de twee Edmunds-fouten** staat in twee privé-documenten (niet in de repo):
  "KAN-46: ontwerp kwetsbaarheid 5" en de volledige walkthrough "Edmunds walkthrough: vlag 3".
  Die walkthrough is het ruwe materiaal voor het bouwdossier (KAN-53).
- **KAN-40, kwetsbaarheid 1** (Fabio, pull request #7, in `main`). Acht berichten vertellen de
  laatste uren van Miller. Berichten hebben codes (`MLR-9B07`) in plaats van oplopende nummers.
  `GET /api/miller/messages` toont crew de interne berichten als CLASSIFIED, zonder code en tekst.
  Route: relay-bericht `MLR-2C66` noemt `MLR-9B07` → `GET /api/miller/messages/<code>` controleert
  niet of een bericht intern is (IDOR, A01) → `MLR-9B07` verwijst naar `MLR-0F2B` → daarin staan
  `/api/miller/archive` en een toegangscode `TIDE-XXXXXX`. Die code is willekeurig per seed, staat
  in tabel `miller_archive_access` en is bedoeld om in KAN-41 te controleren. `MLR-6E40` wordt
  nergens genoemd (alleen voor officers zichtbaar). Tests: `backend/test_miller.py`.
  De route en de oplossing staan in het privé-document "KAN-40: ontwerp kwetsbaarheid 1"
  (https://claude.ai/artifact/KiQZGvyk7SnMG72ZriMK4z), niet in de repo. KAN-40 staat op Done in Jira.
- **KAN-41, kwetsbaarheid 2** (Fabio, pull request #7, in `main`; Done in Jira). `GET /api/miller/archive?code=TIDE-XXXXXX` vraagt een inlog en
  de toegangscode (goed beveiligd). Het archief is versleuteld met XOR en een herhaalde sleutel van
  4 bytes, willekeurig per seed in `miller_archive_access.cipher_key` (A02). Het antwoord noemt
  formaat en velden; met `{"st` als bekende tekst reken je de sleutel terug. Inhoud: metingen,
  transmissie van Mann (met een oude meetdatum als hint naar kwetsbaarheid 3) en vlag 1 uit
  `FLAG_MILLER` (lokaal `FLAG{local-placeholder-miller}`). Ontwerp: privé-document
  "KAN-41: ontwerp kwetsbaarheid 2" (https://claude.ai/artifact/KK4JCLfansFxpqoCuG2SS1).
  Stap-voor-stap route tot vlag 1, voor KAN-51 en KAN-53: privé-document "Miller walkthrough: van
  inloggen tot vlag 1" (https://claude.ai/artifact/D5WWgjLR2fEBwh5fENQwWK). Fabio heeft de route
  op 1 december zelf doorlopen met CyberChef.
- **KAN-42, Miller-scherm aan de API** (Fabio, pull request #7, in `main`; Done in Jira).
  `frontend/src/backend.ts` heeft nu `apiGet` en `useApi` naast Mika's `api` (die geeft bij elke fout
  `null`; `apiGet` houdt de status, zodat Miller 403 van offline kan onderscheiden), pad zonder `/api` (herbruikbaar voor Mann en Edmunds; probeert
  opnieuw tot de automatische inlog klaar is). `Miller.tsx`: berichtenlog uit de API met een veld
  RETRIEVE BY CODE, nieuw paneel SENSOR ARCHIVE (toegangscode, toont het versleutelde blok met
  kopieerknop, ontsleutelt niets), golfgrafiek en sensortabel uit `GET /api/miller/telemetry`.
  Zonder backend (live site) valt de grafiek terug op `MOCK.miller.telemetry`; berichten en archief
  tonen STATION LINK OFFLINE. `MOCK.miller.messages` en `restricted` zijn weg.
  Backend: metingen zijn nu 24 samples tot 1200 m (gelijk aan de grafiek); `MLR-6E40` noemt het
  sensorbereik in plaats van 38 m; `MLR-5D18` en `/api/miller/telemetry` tonen het exportformaat
  onversleuteld (`{"station": "miller", "exported_at": ...`), de hint voor de bekende tekst. Let op:
  `jsonify` sorteert sleutels, daarom gebruikt de telemetrie `json.dumps`.

## Wat nog openstaat

### Direct

- In de browser controleren: rechtsonder op het navigatiescherm hoort "CREW · ROOKIE · CREW" te
  staan, en het Edmunds-scherm hoort de adviezen uit de backend te tonen. Beide zijn alleen via
  de API getest, niet bekeken.
- Fabio en Anselm: `main` binnenhalen, `seed.py` opnieuw draaien, en de backend voortaan starten
  met `FLASK_DEBUG=1` als ze automatisch herladen willen.
- Jira bijwerken: KAN-38 is klaar, KAN-46 is gebouwd.

### Mijn tickets

- **KAN-49**: het Verify-veld via de backend laten controleren, de teller 0/3 echt maken, planeten
  op slot zetten in de volgorde Miller, Mann, Edmunds, en het eindscherm na drie vlaggen.
- **KAN-50**: TCP/IP-vragen. Hangt nergens van af.
- **KAN-53**: walkthrough en bouwdossier. Wacht op KAN-51 en KAN-52.

### Voor Fabio, bij het bouwen van de VM (KAN-52)

`deploy/setup-vm.sh` (6 december, in `main`, nog niet op een echte VM getest) doet de punten hieronder op Ubuntu Server 24.04: gunicorn als account `lazarus` via systemd,
nginx op poort 80 met `/api/` naar 127.0.0.1:5001, flags en sleutels in `/etc/lazarus/lazarus.env`
(alleen root), database alleen leesbaar voor `lazarus`. Draaien met `sudo bash deploy/setup-vm.sh`
vanuit een clone van de repo; het vraagt de drie flags. Opnieuw draaien na nieuwe code kan.
`.gitattributes` houdt `.sh` op LF-regeleinden.

- `FLAG_MILLER`, `FLAG_MANN`, `FLAG_EDMUNDS`, `SECRET_KEY` en `ADVICE_KEY` zetten in een bestand
  buiten de repo dat alleen het backend-account mag lezen.
- De flags in de TryHackMe-room moeten exact gelijk zijn aan de waarden op de VM.
- De backend zonder debug-modus draaien, dus zonder `FLASK_DEBUG=1`.
- `database.db` mag niet leesbaar zijn voor de speler.
- De backend luistert nu alleen op `127.0.0.1`; op de VM moet hij bereikbaar zijn voor de speler.
- Speler en backend onder verschillende Linux-accounts laten draaien. Anders kan een speler met een
  shell de flags lezen via `/proc/<pid>/environ` van het Flask-proces.

### Voor het team

- **De repo is publiek, dus de kwetsbaarheden zijn voor iedereen te lezen.** Kiezen: accepteren,
  de backend naar een privé-repo verplaatsen, of de hele repo privé maken. Bij privé werkt GitHub
  Pages niet meer op een gratis account, dus dan gaat de live site offline.
- **Dit notitiebestand staat in de publieke repo**, terwijl bovenaan staat dat het niet gecommit
  wordt. Beslissen of het erin blijft.
- De endpoints voor Mann (Anselm, KAN-43 t/m KAN-45). Miller (KAN-40 t/m KAN-42) is af en in `main`.
- De flags, de transmissies tussen de planeten en de complete aanvalsroute (Anselm, KAN-51).

### Bekende beperkingen

- Een officier heeft nu ook eerst een eigen advies nodig voordat hij iets kan wijzigen.
- Er is geen limiet op het aantal inlogpogingen.
- De backend is op macOS en Windows (Fabio's pc, 1 december) gedraaid en getest, nog niet op Linux.
- Nog niet getest: het wrak in de minigame, de weergave op een telefoon, snelheid op een echt
  4K-scherm.

## Jira

Bord: project "team rocky" (sleutel `KAN`) op https://lararus.atlassian.net.
Het bord is op 30 november 2026 opnieuw opgebouwd. De oude tickets (KAN-3, KAN-9 t/m KAN-29) zijn
verwijderd; verwijzingen naar bijvoorbeeld KAN-11 in oude commits wijzen nergens meer heen.
Jira is de bron van waarheid; deze lijst is een momentopname.

Ieder heeft één hele planeet, van backend tot frontend:
- Fabio: Miller en vlag 1 (groep KAN-31)
- Anselm: Mann en vlag 2 (groep KAN-32)
- Mika: Edmunds en vlag 3 (groep KAN-33)

### Mijn tickets

| Ticket | Titel | Status op 1-12 | Wacht op |
|---|---|---|---|
| KAN-36 | Basis · GitHub-workflow instellen | Gereed | |
| KAN-37 | Basis · Frontend toont de backend-status | Gereed | |
| KAN-46 | Edmunds · Kwetsbaarheid 5: herkomst en integriteit van landingsadvies niet gecontroleerd (A08) | Gebouwd, in `main` | |
| KAN-47 | Edmunds · Kwetsbaarheid 6: te ruime rechten om landingsadvies te wijzigen (A01) | Gereed, in `main` | |
| KAN-48 | Edmunds · Stationsscherm koppelen aan de API (vlag 3) | Gereed, in `main` | |
| KAN-49 | Oplevering · Missievoortgang en planeten op slot | Gebouwd, nog niet gecommit | |
| KAN-50 | Oplevering · TCP/IP-vragen | Nog doen | |
| KAN-53 | Oplevering · Walkthrough en bouwdossier | Nog doen | KAN-51, KAN-52 |

Wat ze vragen:
- **KAN-46**: endpoint dat landingsadviezen controleert, met een bewuste fout in de controle op
  herkomst en integriteit; alleen fictieve testgegevens. Anselm was er nog niet aan
  begonnen, dus er is geen overdracht nodig.
- **KAN-47**: endpoint om testlandingsadviezen te wijzigen, met bewust te weinig autorisatie, zodat
  een gewone testgebruiker kan wijzigen.
- **KAN-48**: landingsdashboard aan de API koppelen, atmosferische gegevens en adviezen tonen,
  vlag 3 vrijgeven na het aantonen van de kwetsbaarheden. Geen vlaggen in de frontend.
- **KAN-49**: Verify-veld controleert een vlag via de backend; teller 0/3 toont echte voortgang;
  planeten openen in volgorde Miller, Mann, Edmunds; eindscherm na drie vlaggen.
- **KAN-50**: vragen over de vier TCP/IP-lagen, gekoppeld aan handelingen uit de challenge.
- **KAN-53**: architectuur, zes kwetsbaarheden, aanvalsstappen, oplossingen, screenshots,
  testresultaten, hoe het beveiligd zou moeten worden; planeetontwerp bijwerken.

### Tickets van de anderen die mij raken

- **KAN-38** (Fabio): database-schema, testgebruikers en seed-script. Klaar en in `main` sinds 1-12.
  Vraagt ook een eigen bestand per planeet voor endpoints en testdata.
- **KAN-51** (Anselm): complete aanvalsroute testen. Wacht op mijn KAN-48 en KAN-49.
- **KAN-52** (Fabio): TryHackMe-room. Komt na KAN-51 en vóór mijn KAN-53.
## Losse feiten

- Een eerdere, uitgebreidere versie van de backend (met flags) staat alleen op mijn Mac en is
  nooit gepusht. Die is ongetest en niet gekoppeld.
- De teksten van de briefing en de stationsberichten zijn eigen formuleringen, geen citaten uit de film.
- De gegevens over Mann's landingsplaats zijn bewust vaag gehouden, zodat ze niet verraden dat
  zijn data vervalst is.
- De Mac heeft een deploy key op de repo ("Mac Studio push key"); deze Windows-pc logt in via de
  browser bij de eerste push.
