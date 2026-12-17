# Music Playlist Manager

A responsive music dashboard built with HTML, CSS, JavaScript, Python Flask, and a C playlist engine. **C owns every playlist operation**: the singly linked list stores the songs, and the C stack produces the reverse-order view. Flask validates browser requests and exchanges JSON Lines with one persistent C process.

## Features

- Browse all 24 catalog entries across English, Hindi, and Kannada. Two recordings are currently browser-verified; 12 licensed Commons sources are disabled while their URLs are rate-limited; 10 other entries remain unavailable because playback was not verified or a free license was not established.
- Filter the library by title/artist, language, artist, and genre.
- Play licensed recordings directly in the browser with the native HTML5 `<audio controls>` player. Its controls provide play/pause, seeking, elapsed/total time, and volume.
- Use C-backed previous/next navigation; the player advances through the C playlist when audio ends.
- Add and remove songs, search, update metadata, and reverse the playlist using the existing C linked list and stack.
- Responsive dark dashboard with source/license attribution and unavailable-source messages.

Library metadata is in `data/music_library.json`. Wikimedia Commons was chosen because its file pages document source, author, and reuse license and provide direct upload URLs. Internet Archive search results included questionable license claims, so they were not treated as permission to use a recording. Jamendo requires a registered API application; no key is needed or used by this static catalog. Metadata is bundled locally; playback requests go from the browser directly to Wikimedia Commons. No music service API key is exposed or required.

**Artwork:** the selected file pages do not provide reusable album-cover artwork for these recordings. The library therefore uses original CSS-generated placeholders rather than reusing copyrighted cover images.

## Audio availability and compatibility

The catalog records the result of the latest audio check in each entry's `audio_verification` field:

- **Two playback-verified tracks:** *Be Thankful Song* (Ogg, CC BY 3.0) and *Binbataye* (OGA/Ogg, CC BY-SA 3.0). Both were streamed in Chromium and reported playable media metadata.
- **Twelve rate-limited tracks:** their Commons file pages exist, the direct paths and file formats match, and the Commons API license metadata matches the catalog. Direct range requests returned HTTP 429, so playback is disabled until a later check confirms access. A 429 is treated as temporary rate limiting, not proof that a file is dead.
- **Two playback-unverified Commons tracks:** *State Song of Montana* (CC0) and *Don't You Know* (CC BY 3.0). They remain disabled because prior browser playback was not confirmed.
- **Eight entries without a verified free audio source:** seven Kannada commercial recordings and *Blinding Lights*. Their catalog information is retained, but they have no audio URL.

All 14 URLs previously marked playable were checked: two returned HTTP 206 and twelve returned HTTP 429. The 14 corresponding Commons file pages currently exist, their listed formats are Ogg/OGA or WAV, their direct file paths match the catalog, and their Commons license labels match the recorded license. The two HTTP 206 results were then played in Chromium. No file returned 404/410, so no replacement URL was justified. The twelve rate-limited tracks keep their candidate source URLs and attribution in the catalog but the player does not expose a Play action for them.

| Language | Playback-verified recordings | License |
|---|---|---|
| English | Be Thankful Song | CC BY 3.0 |
| Hindi | Binbataye | CC BY-SA 3.0 |
| Kannada | None currently verified | — |

The twelve rate-limited recordings are not listed as playable. Individual creator/performer credits, source pages, and license links remain in the JSON catalog. Their cards identify the rate-limit status and leave playback disabled.

The catalog uses Ogg/OGA and WAV files; the Flask catalog validator also permits MP3, though no current catalog entry uses it. HTML5 codec support varies by browser, particularly for Ogg in Safari and some mobile browsers. Playback streams directly from Wikimedia Commons; the app does not fetch media bytes through Flask and does not require cross-origin JavaScript access. Seeking depends on the source supporting byte ranges. Wikimedia may throttle requests, and a browser can reject a source or codec even when its Commons page and license are valid. The player reports loading, buffering, playback, and media failures; each licensed entry links to its source page.

CC BY and CC BY-SA recordings require appropriate attribution and a license link; CC BY-SA also requires adaptations to use the same or a compatible license. CC0 is dedicated to the public domain, although the catalog retains source credit. Credits and license links are stored in the JSON catalog and shown on library cards. Confirm the linked file page and license before reusing a recording outside this demonstration.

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

### Standalone local C MP3 player (Windows)

The standalone C console scans a `songs\` folder beside its executable (the build command below places the executable in the project directory). Put only MP3 files you are authorized to play in `music_playlist_manager\songs\`. The program checks that each file exists and can be decoded before adding it to the singly linked list; unsupported, missing, or corrupted files are reported and skipped. It does not fetch or search for music.

The `miniaudio.h` dependency is included beside `main.c`. If you need to obtain it again, use the official [miniaudio repository](https://github.com/mackron/miniaudio); no MP3 codec or extra Windows audio library is needed.

Build and run the console player from the project directory:

```powershell
Set-Location 'C:\MusicPlaylistManager\music_playlist_manager'
gcc -std=c99 -Wall -Wextra -Wpedantic main.c -o music_playlist_manager.exe
.\music_playlist_manager.exe
```

The console scans the folder at startup. Its menu can rescan, list, search, remove a song from the in-memory playlist, play by ID, pause, resume, move next/previous, display reverse order, show statistics, and clear the playlist. Next-song navigation wraps through the list; playback advances automatically when a track ends. Removing an entry does not delete the MP3 file, so a rescan can add it again.

**Scope note:** this local miniaudio player is the C console program. The existing Flask browser dashboard described above is unchanged and retains its separate browser-based audio behavior.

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

The automated suite exercises the real C service through Flask and checks linked-list operations, stack reversal, previous/next, source/license schema, URL validation, rate-limited/unavailable entries, and all 24 records being addable to C. A Chromium check streamed the two currently verified recordings. Controls remain native HTML5 controls; browser, codec, mobile, and Wikimedia rate-limit behavior can vary.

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
