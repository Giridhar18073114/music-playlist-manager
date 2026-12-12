# Music Playlist Manager

A responsive music dashboard built with HTML, CSS, JavaScript, Python Flask, and a C playlist engine. **C owns every playlist operation**: the singly linked list stores the songs, and the C stack produces the reverse-order view. Flask validates browser requests and exchanges JSON Lines with one persistent C process.

## Features

- Browse 24 catalog entries across English, Hindi, and Kannada; 14 have a verified direct audio source and license, and 10 are clearly marked unavailable.
- Filter the library by title/artist, language, artist, and genre.
- Play licensed recordings directly in the browser with the native HTML5 `<audio controls>` player. Its controls provide play/pause, seeking, elapsed/total time, and volume.
- Use C-backed previous/next navigation; the player advances through the C playlist when audio ends.
- Add and remove songs, search, update metadata, and reverse the playlist using the existing C linked list and stack.
- Responsive dark dashboard with source/license attribution and unavailable-source messages.

Library metadata is in `data/music_library.json`. Wikimedia Commons was chosen because its file pages document source, author, and reuse license and provide direct upload URLs. Internet Archive search results included questionable license claims, so they were not treated as permission to use a recording. Jamendo requires a registered API application; no key is needed or used by this static catalog. Metadata is bundled locally; playback requests go from the browser directly to Wikimedia Commons. No music service API key is exposed or required.

**Artwork:** the selected file pages do not provide reusable album-cover artwork for these recordings. The library therefore uses original CSS-generated placeholders rather than reusing copyrighted cover images.

## Audio availability and compatibility

Fourteen recordings are marked playable after direct-file, license, and browser playback checks: five English recordings, eight Hindi recordings, and one Kannada recording. **State Song of Montana** (CC0) and **Don't You Know** (CC BY 3.0) have source/license pages, but the tested browser could not confirm audio playback; both are disabled pending re-verification. Eight other entries are metadata-only: seven Kannada commercial recordings and **Blinding Lights**, for which no free audio license was verified. Unavailable entries have no playable audio URL.

| Language | Browser-verified direct-play recordings | License |
|---|---|---|
| English | Be Thankful Song; Boykisser; Scarborough Fair; Old Nassau; Turkey in the Straw | CC BY 3.0, CC BY-SA 3.0 |
| Hindi | Binbataye; Ektara; Aa Gai Satyagraha; Chalo Bhaiya Ekta Banaake; Dilli Mein Ude Re; Humein Cheenane Hai; Jan Satyagraha Hamara; Jan Satyagraha Pyaaro Re | CC BY-SA 3.0, CC BY-SA 4.0 |
| Kannada | Desha Desha Nannadu | CC BY-SA 2.5 |

Individual creator/performer credits, source pages, and license links are in the JSON catalog and shown on each playable card.

The playable audio files use Ogg/OGA and WAV formats. Playback was tested in the integrated Chromium browser; codec support varies in other browsers, particularly for Ogg in Safari. The browser streams the source directly; the app does not fetch/read media bytes in JavaScript, so it does not require CORS permission for cross-origin playback. Seeking depends on the source host supporting byte-range requests. External files can move, become rate-limited, or be removed; playback errors appear in the player, and each playable card links to its source and license.

CC BY and CC BY-SA tracks require attribution; CC BY-SA also has share-alike terms for adaptations. Credit and license links are shown on cards and stored in the JSON catalog. Verify the linked license before redistributing, adapting, or embedding a recording outside this demonstration.

## Requirements

- Python 3.9 or newer.
- GCC available on `PATH` (`gcc --version`).
- A modern browser and an internet connection for direct audio.

## Run locally (PowerShell)

```powershell
Set-Location 'C:\MusicPlaylistManager\music_playlist_manager'
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. Replace `3.14` with the stable Python version installed on your computer. The app serves `/api/library`, validates HTTPS audio/source/license hosts and audio formats, and compiles `main.c` to `playlist_service.exe` if the binary is absent or older than the source.

Run the C console application separately:

```powershell
Set-Location 'C:\MusicPlaylistManager\music_playlist_manager'
gcc -std=c99 -Wall -Wextra -Wpedantic main.c -o music_playlist_manager.exe
.\music_playlist_manager.exe
```

## Architecture

```text
Browser (library JSON + direct Wikimedia audio)
       | playlist actions: JSON over HTTP
       v
Flask app.py
       | JSON Lines over stdin/stdout
       v
main.c --json (persistent process)
       |
Singly linked list + stack
```

Flask creates the C service lazily in the serving Gunicorn worker, never while the master imports the app. It forwards add, remove, search, play, next, previous, reverse, statistics, and clear requests to C. C remains the source of truth for playlist IDs, nodes, current-song position, and operations. C responses have a five-second timeout; a stalled or exited service is stopped and restarted on the next request, with the last acknowledged playlist state restored through the C protocol. C stderr is forwarded to the Flask/Gunicorn logger. Browser API calls also time out after ten seconds and show a readable error. Browser metadata is matched to C playlist entries by title, artist, and album; JavaScript does not implement a replacement playlist data structure.

The library is static JSON, so the app makes no runtime API requests to Internet Archive, Jamendo, or Commons for metadata. Flask validates the catalog at load time; the browser requests playable audio directly from the `upload.wikimedia.org` host. A source outage does not prevent the catalog page from loading.

## Tests

Run from the project directory:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

The automated suite exercises the real C service through Flask and checks linked-list operations, stack reversal, previous/next, source/license schema, URL validation, unavailable entries, and all 24 records being addable to C. Browser checks additionally covered native controls, audio loading/playback, seeking, next/previous, end-of-track advance, library search/filters, and a 375 CSS-pixel viewport.

## Deploy to Render

1. Push this folder to the configured GitHub repository.
2. In Render, create a **Python Web Service** and connect the repository. Set the root directory to `music_playlist_manager` if this project is nested.
3. Use these commands:

**Build**

```sh
pip install -r requirements.txt && gcc -std=c99 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wshadow main.c -o playlist_service
```

**Start**

```sh
gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 30 app:app
```

The start command must include both the bind address/Render `$PORT` and the WSGI target `app:app`; `gunicorn --bind 0.0` is incomplete. Keep one Gunicorn worker and one instance: the worker keeps the recovery snapshot in memory, so C child-process restarts preserve the last acknowledged state, but Gunicorn worker restarts, deployments, and instance replacements do not. Render supplies `PORT`; no API credentials or other application secrets are needed. A push to the connected branch triggers deployment if auto-deploy is enabled.

## Commit and push (PowerShell)

```powershell
Set-Location 'C:\MusicPlaylistManager\music_playlist_manager'
git status
git add app.py main.c data/music_library.json templates/index.html static/js/app.js static/css/style.css tests/test_web_app.py README.md project_report.md
git commit -m "Add licensed direct audio playback" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
git push origin main
```

## Project files

- `main.c` - C linked-list implementation, stack reverse, console menu, and JSON-lines service.
- `app.py` - Flask endpoints, catalog validation, and managed C subprocess.
- `data/music_library.json` - catalog metadata, direct audio links, licenses, and attribution.
- `templates/index.html` - dashboard and native audio controls.
- `static/css/style.css` - responsive dark interface.
- `static/js/app.js` - library, player, and Flask API interactions.
- `tests/test_web_app.py` - Flask-to-C integration tests.
- `project_report.md` - academic report, algorithms, testing, and viva questions.
