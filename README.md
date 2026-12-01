# Project Lazarus — Gargantua Navigation System

An interactive, space-themed cybersecurity challenge inspired by the film *Interstellar*. You operate
the navigation computer of the Endurance, in orbit around the black hole Gargantua, and visit three
silent research stations: Miller, Mann and Edmunds.

**Live site: https://mikast14.github.io/project-lazarus/**

This repository holds the **frontend**. It currently runs on built-in placeholder data; the Flask
backend with the challenge logic is developed separately and is not published here.

## What is in it

- A ray-traced black hole with a lensed accretion disk, drawn in a WebGL shader
- Three procedurally shaded planets with clouds, atmosphere and station beacons
- The Endurance, with a Ranger or Lander that flies out to each planet and back
- An opening briefing, shown once per browser session
- A station screen for each planet with a typed last message and a landing-site camera view
- A mission-complete ending (add `?complete` to the URL)
- A small shooter minigame: click the Endurance, or use "Flight simulator" on the home screen
- Synthesised sound (off by default; button at the bottom of the screen)

## Run it

Needs Node.js 20 or newer.

```bash
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173.

For the live backend status in the HUD, start Flask in a second terminal (Python 3.9+):

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py   # builds database.db with the test users and station data
FLASK_DEBUG=1 .venv/bin/python app.py   # PowerShell: $env:FLASK_DEBUG=1; .venv\Scripts\python app.py
```

`FLASK_DEBUG=1` restarts Flask when a file changes. Leave it out on the VM: debug mode lets a
visitor run code on the server.

`seed.py` rebuilds the database from scratch, so everyone gets the same one, and prints the two
test accounts (`rookie`, crew; `commander`, officer, with a new random password each time).
Each station has its own file (`backend/miller.py`, `mann.py`, `edmunds.py`) with its tables,
endpoints and test data. The flags are not in this repo: the backend reads them from the
environment variables `FLAG_MILLER`, `FLAG_MANN` and `FLAG_EDMUNDS`, the session key from
`SECRET_KEY` and the key that signs landing advice from `ADVICE_KEY`.

Log in with `POST /api/login` (JSON `username` and `password`); `backend/auth.py` has
`@login_required` for endpoints that need a logged-in user. Run the backend tests with
`.venv/bin/python -m unittest` from `backend/`.

It listens on port 5001 (5000 is taken by AirPlay Receiver on macOS); Vite proxies `/api` to it.

## Publishing

Every push to `main` rebuilds the site and republishes it to the live link (see `.github/workflows/publish.yml`). It takes about a minute.

## Built with

React, TypeScript, Tailwind CSS, Three.js with React Three Fiber, and Motion.

## Notes

- A fan project made for study. Not affiliated with or endorsed by the makers of *Interstellar*.
- No music is included. To use your own, put an MP3 at `frontend/public/music.mp3`.
