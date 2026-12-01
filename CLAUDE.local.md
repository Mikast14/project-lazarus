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
- Backend (gepland): Python Flask met SQLite.
- Navigatie in de frontend gaat via URL-hashes (`#miller`), zonder routing-library.

## Mappen en bestanden

- `frontend/src/Scene.tsx` — zwart gat (ray-traced shader), planeten, sterren, Endurance, camera.
- `frontend/src/App.tsx` — HUD en navigatie.
- `frontend/src/data.ts` — placeholder-data voor de stations.
- `frontend/src/stations/` — `Miller.tsx`, `Mann.tsx`, `Edmunds.tsx`.
- `frontend/src/Intro.tsx` — openingsbriefing (ongeveer 15 seconden, één keer per browsersessie).
- `frontend/src/Surface.tsx` — landingsplaats-weergave per planeet (platte illustraties).
- `frontend/src/Minigame.tsx`, `sound.ts` — de shooter-minigame en gesynthetiseerd geluid.
- `backend/app.py` — sinds Fabio's commit `6860e55`: een klein Flask-status-endpoint.
- `.github/workflows/publish.yml` — publiceert de site bij elke push naar `main`.

## Draaien

```powershell
cd frontend
npm run dev
```

Daarna http://localhost:5173 openen. `npm run build` draait `tsc && vite build`.
Git 2.56.1 en Node.js 26.13.1 staan op deze pc; de npm-pakketten zijn al geïnstalleerd.

## Git-afspraken

- Branches: `main`, `fabio`, `mika`, `anselm`, en `gh-pages` (alleen de gebouwde site).
- Ik werk op `mika`. Niet rechtstreeks op `main` committen zonder dat ik het vraag.
- Teamafspraak: wijzigingen gaan via een Pull Request naar `main`.
- **Elke push naar `main` zet de live site binnen ongeveer een minuut online.** Vraag het dus eerst.
- `gh-pages` nooit met de hand aanpassen; de workflow overschrijft die branch.
- Stand op 30 november 2026: `main` en `fabio` staan op `6860e55`; `mika` en `anselm` staan nog op
  `303d5b8` en lopen één commit achter. Controleer dit met `git fetch` voordat je erop vertrouwt.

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

## Wat nog openstaat

- Frontend koppelen aan de backend: stations draaien op placeholder-data en "Verify" meldt
  altijd dat de verbinding offline is.
- De zes kwetsbaarheden, drie flags, de transmissies tussen de planeten en de valse aanwijzing.
- Planeten op slot zetten in missievolgorde; nu zijn ze alle drie open.
- Testen van het hele aanvalspad en draaien binnen de TryHackMe-VM.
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

| Ticket | Titel | Status op 30-11 | Wacht op |
|---|---|---|---|
| KAN-36 | Basis · GitHub-workflow instellen | Gereed | |
| KAN-37 | Basis · Frontend toont de backend-status | Gereed | |
| KAN-46 | Edmunds · Kwetsbaarheid 5: herkomst en integriteit van landingsadvies niet gecontroleerd (A08) | Nog doen | KAN-38 |
| KAN-47 | Edmunds · Kwetsbaarheid 6: te ruime rechten om landingsadvies te wijzigen (A01) | Nog doen | |
| KAN-48 | Edmunds · Stationsscherm koppelen aan de API (vlag 3) | Nog doen | KAN-46, KAN-47 |
| KAN-49 | Oplevering · Missievoortgang en planeten op slot | Nog doen | KAN-38 |
| KAN-50 | Oplevering · TCP/IP-vragen | Nog doen | |
| KAN-53 | Oplevering · Walkthrough en bouwdossier | Nog doen | KAN-51, KAN-52 |

Wat ze vragen:
- **KAN-46**: endpoint dat landingsadviezen controleert, met een bewuste fout in de controle op
  herkomst en integriteit; alleen fictieve testgegevens. Anselm was hieraan begonnen voordat het
  naar mij ging; vraag hem om een overdracht.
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

- **KAN-38** (Fabio): database-schema, testgebruikers en seed-script. Blokkeert KAN-46 en KAN-49.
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
