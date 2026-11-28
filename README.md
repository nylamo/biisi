# biisi – a new AI song every day from your own listening

*Suomeksi: [LUEMINUT.md](LUEMINUT.md)*

`biisi` looks at what you have played on Spotify recently, turns it into a short **style summary without any names**,
lets a local language model (via **Ollama**) write new lyrics, composes and sings a brand-new song with
**ACE-Step 1.5**, listens to the candidates with **Whisper** to pick the one whose words are sung most clearly,
normalises the loudness and publishes one song a day on a small static website (player, lyrics, archive, RSS).

Everything runs on your own computer. Nothing is copied from the songs you listen to: the music model never hears them,
it only gets a text description such as *"warm late-70s soft rock, Rhodes piano, brushed drums, male baritone"*.

## How it works

| Step | What happens | Tool |
|---|---|---|
| 1. listen | last 50 plays from Spotify (`user-read-recently-played`), kept private in `data/private/` | Spotify Web API |
| 2. brief | LLM writes an English style caption (genre, instruments, voice, tempo, key) and a theme. Any artist or track name in the output is rejected | Ollama |
| 3. lyrics | LLM writes lyrics with section tags, title and a short description; automatic checks (structure, length, names, foreign characters, Finnish spell check with Voikko) and a proofreading pass | Ollama, Voikko |
| 4. music | N candidates (different seeds) with ACE-Step 1.5 | ACE-Step |
| 5. check | Whisper transcribes each candidate; score = how much of the lyrics is recognisable, minus long silences | Whisper |
| 6. master | two-pass EBU R128 loudness normalisation to −14 LUFS / −1 dBTP, MP3 192 kbit/s with tags, generated cover | ffmpeg |
| 7. publish | static site: today's song, one page per song, archive with search, RSS feed | `biisi publish` |

## Requirements

* **Memory**: the best quality (`acestep-v15-xl-sft` + `acestep-5Hz-lm-4B`, 50 steps) needs about 36 GB of GPU/unified memory
  and takes 3–5 min per candidate on an Apple M4 Max. The 2B turbo model (8 steps) needs ~20 GB and ~40 s.
  On a CPU expect tens of minutes per song even with the turbo model.
* **Disk**: 10–45 GB for model weights depending on the models you choose.
* **Ollama** with a model that writes your language well. For Finnish lyrics a large model (e.g. `gemma4:31b`) is clearly better than small ones.
* **Spotify Premium** account (required for Spotify development-mode apps).
* `ffmpeg`.

## 1. Spotify app

1. Log in at <https://developer.spotify.com/dashboard> and accept the developer terms.
2. **Create app**: any name and description, *Redirect URI* `http://127.0.0.1:8765/callback` (exactly, loopback IP – Spotify does not accept `localhost`), API: **Web API**.
3. Open the app → *Settings*: copy **Client ID** and **Client secret** into `.env` (`SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`). Never commit `.env`.
4. Run the one-time login on the machine where you have a browser:
   `python -m biisi spotify-login` (native) or
   `docker compose run --rm -p 127.0.0.1:8765:8765 -e SPOTIFY_CALLBACK_BIND=0.0.0.0 biisi-cpu spotify-login` (Docker; open the printed URL in your browser).
   The refresh token is saved to `data/secrets/spotify-token.json` (mode 600).
   Spotify refresh tokens of development apps can expire (the dashboard shows the lifetime) – run the login again when that happens.

Notes: development-mode apps are for **personal, non-commercial use**, limited to 5 users and require Premium.
`audio-features` / `audio-analysis` / `recommendations` are not available to new apps, so tempo and key are chosen by the LLM.

## 2a. Apple Silicon Mac (native – recommended on a Mac)

Docker on macOS cannot use the Metal GPU, so run the pipeline natively with MLX acceleration:

```bash
git clone <this repo> biisi && cd biisi
./scripts/install-macos.sh            # Python 3.12 venv, ACE-Step 1.5 + MLX, mlx-whisper, model download
cp .env.example .env && $EDITOR .env  # Spotify keys, OLLAMA_HOST=http://127.0.0.1:11434, ACESTEP_ROOT=./ACE-Step-1.5
brew install ollama libvoikko ffmpeg  # or the Ollama app; then: ollama pull gemma4:31b
./scripts/biisi.sh spotify-login
./scripts/biisi.sh night              # make tomorrow's song now (takes a while)
./scripts/biisi.sh publish            # build the site into ./site/current
docker compose up -d web              # serve it on http://localhost:8080 (or any static web server)
```

Schedule it with `launchd` (`scripts/launchd/*.plist`, edit paths) or cron: `night` once at night, `publish` every hour.

## 2b. Linux + NVIDIA GPU (Docker)

Install the NVIDIA Container Toolkit, then:

```bash
cp .env.example .env && $EDITOR .env
docker compose --profile cuda build
docker compose --profile cuda run --rm -p 127.0.0.1:8765:8765 -e SPOTIFY_CALLBACK_BIND=0.0.0.0 biisi-cuda spotify-login
docker compose --profile cuda up -d          # scheduler + web
docker compose --profile cuda run --rm biisi-cuda night   # optional: make a song right away
```

With less than ~24 GB VRAM use `ACESTEP_DIT=acestep-v15-turbo`, `ACESTEP_LM=acestep-5Hz-lm-1.7B`, `ACESTEP_STEPS=8`, `ACESTEP_CFG=1.0`
(or `ACESTEP_OFFLOAD=1`). Ollama can run on the host (`OLLAMA_HOST=http://host.docker.internal:11434`) or in the optional
`ollama` profile (`--profile ollama`, then `OLLAMA_HOST=http://ollama:11434`).

## 2c. CPU only (Docker)

Works everywhere but is slow. Use the turbo model and fewer candidates in `.env`:
`ACESTEP_DIT=acestep-v15-turbo`, `ACESTEP_LM=acestep-5Hz-lm-0.6B`, `ACESTEP_STEPS=8`, `ACESTEP_CFG=1.0`, `CANDIDATES=1`, `WHISPER_MODEL=small`.

```bash
docker compose --profile cpu build
docker compose --profile cpu up -d
```

## 2d. Windows

Use **WSL2** (Ubuntu) with Docker Desktop's WSL2 backend. NVIDIA GPUs work in WSL2 with a current Windows driver – use the `cuda`
profile. Keep the project folder inside the WSL file system (e.g. `~/biisi`), not under `/mnt/c`, for speed. Ollama for Windows
is reachable from containers at `http://host.docker.internal:11434`.

## Commands

| Command | |
|---|---|
| `biisi spotify-login` | one-time Spotify authorisation |
| `biisi spotify-fetch` | test: fetch recent plays (private file) |
| `biisi night` | make the next morning's song (brief → lyrics → candidates → check → master) |
| `biisi publish` | rebuild the site with every song whose publish time has passed |
| `biisi import song.wav meta.json` | add your own existing song |

## Licences and terms

* This code: MIT (see `LICENSE`).
* **ACE-Step 1.5**: MIT (code and weights); the authors state that generated music may be used commercially. Their guidance:
  disclose AI involvement and check originality – this site labels every song as AI-generated.
* **Whisper**: MIT. **Ollama**: MIT; check the licence of the LLM you choose (e.g. Gemma terms).
* **Spotify**: the Developer Terms/Policy apply. Development mode is for personal, non-commercial use. Do **not** use Spotify
  content to train AI models, do not republish Spotify data, artist or track names – `biisi` keeps the listening data private
  and only passes a short text summary to the local LLM. Do not let the generated site present itself as Spotify or use Spotify branding.
* Generated songs may resemble existing styles; do not prompt for a specific artist's voice or song.
