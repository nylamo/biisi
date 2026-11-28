# biisi – uusi tekoälybiisi joka päivä oman kuunteluhistoriasi perusteella

*In English: [README.md](README.md)*

`biisi` tarkastelee viimeisimpiä Spotify-toistojasi, muuttaa ne lyhyeksi **tyyliyhteenvetoksi ilman nimiä**,
antaa paikallisen kielimallin (**Ollama**) kirjoittaa uudet sanat, säveltää ja esittää uuden kappaleen
**ACE-Step 1.5**:llä, kuuntelee ehdokkaita **Whisperillä** valitakseen sen, jonka sanat ovat selkeimmät,
normalisoi voimakkuuden ja julkaisee yhden biisin päivässä pienellä staattisella verkkosivustolla (soitin, sanat, arkisto, RSS).

Kaikki pyörii omalla tietokoneellasi. Kuuntelemistasi biiseistä ei kopioida mitään: musiikkimalli ei koskaan kuule niitä,
vaan se saa vain tekstikuvauksen, kuten *"warm late-70s soft rock, Rhodes piano, brushed drums, male baritone"*.

## Näin se toimii

| Vaihe | Mitä tapahtuu | Työkalu |
|---|---|---|
| 1. kuuntelu | viimeisimmät 50 toistoa Spotifysta (`user-read-recently-played`), säilytetään yksityisesti kansiossa `data/private/` | Spotify Web API |
| 2. tiivistelmä | kielimalli kirjoittaa englanninkielisen tyylikuvauksen (genre, instrumentit, ääni, tempo, sävellaji) ja teeman. Kaikki ulostulossa olevat artistien tai kappaleiden nimet hylätään | Ollama |
| 3. sanat | kielimalli kirjoittaa sanat osiotunnisteilla, otsikon ja lyhyen kuvauksen; automaattiset tarkistukset (rakenne, pituus, nimet, vieraat merkit, suomen kielen oikeinkirjoituksen tarkistus Voikolla) ja oikolukuvaihe | Ollama, Voikko |
| 4. musiikki | N ehdokasta (eri satunnaissiemenet) ACE-Step 1.5:llä | ACE-Step |
| 5. tarkistus | Whisper litteroi jokaisen ehdokkaan; pistemäärä = kuinka suuri osa sanoista on tunnistettavissa, miinus pitkät hiljaisuudet | Whisper |
| 6. masterointi | kaksivaiheinen EBU R128 -voimakkuuden normalisointi arvoon −14 LUFS / −1 dBTP, MP3 192 kbit/s tageilla, generoitu kansikuva | ffmpeg |
| 7. julkaisu | staattinen sivusto: tämän päivän biisi, yksi sivu per kappale, arkisto hakutoiminnolla, RSS-syöte | `biisi publish` |

## Vaatimukset

* **Muisti**: paras laatu (`acestep-v15-xl-sft` + `acestep-5Hz-lm-4B`, 50 vaihetta) vaatii noin 36 Gt GPU- tai yhdistettyä muistia
  ja kestää 3–5 min per ehdokas Apple M4 Maxilla. 2B turbo-malli (8 vaihetta) vaatii noin 20 Gt ja kestää noin 40 s.
  CPU:lla kesto on kymmeniä minuutteja per biisi jopa turbo-mallilla.
* **Levy**: 10–45 Gt mallipainoille valitsemistasi malleista riippuen.
* **Ollama** ja kieltä hyvin kirjoittava malli. Suomenkielisiin sanoihin suuri malli (esim. `gemma4:31b`) on selvästi parempi kuin pienet mallit.
* **Spotify Premium** -tili (vaaditaan Spotify-kehittäjätilassa oleville sovelluksille).
* `ffmpeg`.

## 1. Spotify-sovellus

1. Kirjaudu sisään osoitteessa <https://developer.spotify.com/dashboard> ja hyväksy kehittäjien ehdot.
2. **Create app**: mikä tahansa nimi ja kuvaus, *Redirect URI* `http://127.0.0.1:8765/callback` (täsmälleen näin, loopback-IP – Spotify ei hyväksy `localhost`), API: **Web API**.
3. Avaa sovellus → *Settings*: kopioi **Client ID** ja **Client secret** tiedostoon `.env` (`SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`). Älä koskaan tallenna `.env`-tiedostoa versionhallintaan.
4. Suorita kertakirjautuminen koneella, jossa on selain:
   `python -m biisi spotify-login` (natiivi) tai
   `docker compose run --rm -p 127.0.0.1:8765:8765 -e SPOTIFY_CALLBACK_BIND=0.0.0.0 biisi-cpu spotify-login` (Docker; avaa tulostettu URL selaimessasi).
   Päivitystunnus (refresh token) tallennetaan tiedostoon `data/secrets/spotify-token.json` (oikeudet 600).
   Kehittäjätilan sovellusten päivitystunnukset voivat vanhentua (hallintapaneeli näyttää voimassaoloajan) – suorita kirjautuminen uudelleen, kun näin käy.

Huomioita: kehittäjätilan sovellukset on tarkoitettu **henkilökohtaiseen, ei-kaupalliseen käyttöön**, rajoitettu 5 käyttäjään ja vaativat Premium-tilauksen.
`audio-features` / `audio-analysis` / `recommendations` eivät ole saatavilla uusille sovelluksille, joten kielimalli valitsee tempon ja sävellajin.

## 2a. Apple Silicon -Mac (natiivisti – suositus Macilla)

Docker ei macOS:ssä pysty käyttämään Metal-näytönohjainta, joten aja prosessi natiivisti MLX-kiihdytyksellä:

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

Ajasta se `launchd`:lla (`scripts/launchd/*.plist`, muokkaa polut) tai cronilla: `night` kerran yöllä, `publish` joka tunti.

## 2b. Linux + NVIDIA GPU (Docker)

Asenna NVIDIA Container Toolkit ja tee sitten seuraavat:

```bash
cp .env.example .env && $EDITOR .env
docker compose --profile cuda build
docker compose --profile cuda run --rm -p 127.0.0.1:8765:8765 -e SPOTIFY_CALLBACK_BIND=0.0.0.0 biisi-cuda spotify-login
docker compose --profile cuda up -d          # scheduler + web
docker compose --profile cuda run --rm biisi-cuda night   # optional: make a song right away
```

Jos VRAM-muistia on alle ~24 Gt, käytä asetuksia `ACESTEP_DIT=acestep-v15-turbo`, `ACESTEP_LM=acestep-5Hz-lm-1.7B`, `ACESTEP_STEPS=8`, `ACESTEP_CFG=1.0`
(tai `ACESTEP_OFFLOAD=1`). Ollama voi pyöriä isäntäkoneella (`OLLAMA_HOST=http://host.docker.internal:11434`) tai valinnaisessa
`ollama`-profiilissa (`--profile ollama`, jolloin `OLLAMA_HOST=http://ollama:11434`).

## 2c. Pelkkä prosessori (Docker)

Toimii kaikkialla, mutta on hidas. Käytä turbo-mallia ja vähemmän ehdokkaita `.env`-tiedostossa:
`ACESTEP_DIT=acestep-v15-turbo`, `ACESTEP_LM=acestep-5Hz-lm-0.6B`, `ACESTEP_STEPS=8`, `ACESTEP_CFG=1.0`, `CANDIDATES=1`, `WHISPER_MODEL=small`.

```bash
docker compose --profile cpu build
docker compose --profile cpu up -d
```

## 2d. Windows

Käytä **WSL2**:ta (Ubuntu) ja Docker Desktopin WSL2-taustajärjestelmää. NVIDIA-näytönohjaimet toimivat WSL2:ssa ajantasaisella Windows-ajurilla – käytä `cuda`-
profiilia. Pidä projektikansio WSL-tiedostojärjestelmässä (esim. `~/biisi`), ei `/mnt/c`-polun alla, nopeuden varmistamiseksi. Ollama for Windows
on tavoitettavissa konteista osoitteessa `http://host.docker.internal:11434`.

## Komennot

| Komento | Kuvaus |
|---|---|
| `biisi spotify-login` | kertaluonteinen Spotify-valtuutus |
| `biisi spotify-fetch` | testi: hae viimeisimmät toistot (yksityinen tiedosto) |
| `biisi night` | tee seuraavan aamun biisi (tiivistelmä → sanat → ehdokkaat → tarkistus → masterointi) |
| `biisi publish` | rakenna sivusto uudelleen kaikilla biiseillä, joiden julkaisuaika on ohitettu |
| `biisi import song.wav meta.json` | lisää oma olemassa oleva kappale |

## Lisenssit ja ehdot

* Tämä koodi: MIT (katso `LICENSE`).
* **ACE-Step 1.5**: MIT (koodi ja painot); tekijät ilmoittavat, että generoitua musiikkia saa käyttää kaupallisesti. Heidän ohjeensa:
  ilmoita tekoälyn käytöstä ja tarkista alkuperäisyys – tämä sivusto merkitsee jokaisen biisin tekoälyllä generoiduksi.
* **Whisper**: MIT. **Ollama**: MIT; tarkista valitsemasi kielimallin lisenssi (esim. Gemman ehdot).
* **Spotify**: kehittäjien ehdot ja käytännöt (Developer Terms/Policy) ovat voimassa. Kehittäjätila on tarkoitettu henkilökohtaiseen, ei-kaupalliseen käyttöön. Älä käytä Spotify-
  sisältöä tekoälymallien kouluttamiseen, älä julkaise uudelleen Spotifyn tietoja, artistien tai kappaleiden nimiä – `biisi` pitää kuuntelutiedot yksityisinä
  ja välittää paikalliselle kielimallille vain lyhyen tekstiyhteenvedon. Älä anna generoidun sivuston esiintyä Spotifyna tai käyttää Spotifyn brändiä.
* Generoidut kappaleet voivat muistuttaa olemassa olevia tyylejä; älä pyydä tekoälyä matkimaan tietyn artistin ääntä tai kappaletta.
