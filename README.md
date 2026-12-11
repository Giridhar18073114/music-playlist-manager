# Music Playlist Manager

A responsive music dashboard built with HTML, CSS, JavaScript, Python Flask, and a C playlist engine. **All playlist operations run in C** on a singly linked list; Flask validates requests and exchanges JSON-lines messages with one persistent C process. The reverse-order view uses a stack allocated by the C program.

## Features

- Add, play, advance, search, update, and delete songs.
- Display total song count, total duration, current track, and artist summary.
- Clear the playlist and show recently played tracks in the browser session.
- Visualize the live `head -> Song -> Song -> NULL` structure.
- Reverse the display using a C stack of song-node pointers.
- Responsive dark dashboard with mobile navigation and playback controls.

Playback is a playlist-navigation demonstration; it does not play audio files. Playlist data lives in the C process memory and resets when the server stops. Recently played history is held in the current browser session.

## Requirements

- Python 3.9 or newer stable release.
- GCC available on `PATH` (`gcc --version`).
- A modern browser.

## Setup and run

From this directory:

```powershell
# Select an installed stable Python version (3.14 shown here).
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. If your Python version differs, replace `3.14` with the version installed on your computer. On Linux/macOS, create the environment with `python3 -m venv .venv` and activate it with `source .venv/bin/activate`.

The Flask app compiles `main.c` to `playlist_service.exe` (Windows) or `playlist_service` (Linux/macOS) if the binary is absent or older than the C source, then starts it in `--json` mode. Set `CC` to the compiler executable if your GCC command has another name. The original C console application remains available:

```sh
gcc -std=c99 -Wall -Wextra -Wpedantic main.c -o music_playlist_manager
./music_playlist_manager
```

On Windows, use `-o music_playlist_manager.exe` and run `.\music_playlist_manager.exe`.

## Deploy to Render

1. Push this project folder to your GitHub repository yourself; this project is not pushed automatically.
2. In Render, choose **New → Web Service** and connect the repository.
3. If this folder is inside a larger repository, set **Root Directory** to `music_playlist_manager`. If the repository root is this folder itself, leave Root Directory blank.
4. Choose the **Python** runtime. Use these commands:

**Build Command**

```sh
pip install -r requirements.txt && gcc -std=c99 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wshadow main.c -o playlist_service
```

**Start Command**

```sh
gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 30 app:app
```

Render provides `PORT` at runtime. Do not hardcode a port or set `PORT` yourself. The app binds to all network interfaces. It exports the Gunicorn application as `app` and starts the C service when the web process imports the module. The single Gunicorn worker is intentional: the playlist lives in one C process's memory, and multiple workers would have separate, inconsistent playlists. Threads within that worker share the same C service safely.

**Environment variables**

| Variable | Required | Purpose |
|---|---|---|
| `PORT` | Supplied by Render | HTTP port Gunicorn binds to. |
| `CC` | No | Optional C compiler command; defaults to `gcc`. |

No database URL, API key, or other application secret is currently used. `.env` files, local credential files, private keys, and `secrets/` are excluded by `.gitignore`; keep real credentials in Render's environment settings and never commit them.

**Deployment and persistence notes**

- GCC is needed in Render's build environment. The build command compiles the service to `playlist_service`; the app only recompiles at startup if that binary is missing or older than `main.c`.
- Playlist songs and playback state exist only in the C process's memory. They reset on deploys, restarts, crashes, or instance replacements. Render disk persistence alone would not preserve this in-memory state. A persistent database and C-side load/save logic would be needed for durable playlists.
- Keep one instance and one Gunicorn worker. Horizontal scaling, multiple workers, and worker recycling can lose or split playlist state.
- Gunicorn is installed on non-Windows platforms through the platform marker in `requirements.txt`; the Flask development server is only for local use.

## Architecture

```text
Browser (HTML / CSS / JavaScript)
              | JSON over HTTP
              v
          Flask app.py
              | JSON Lines over stdin/stdout
              v
      main.c --json (persistent process)
              |
      Singly linked list + stack
```

The C program is the source of truth for song nodes, IDs, playback pointer, search, updates, deletion, statistics, and reverse traversal. Flask validates field lengths and types, serializes one JSON object per command, and protects the persistent process with a lock. No database or third-party frontend assets are used.

## Tests

```sh
python -m unittest discover -s tests -t . -v
```

The tests compile and exercise the real C service through Flask's test client. They cover list operations, reverse stack order, search, current-song navigation, validation, Unicode text, and the dashboard route.

## Project files

- `main.c` - shared C linked-list implementation; console mode and JSON-lines service mode.
- `app.py` - Flask routes, input validation, and managed C subprocess.
- `templates/index.html` - accessible dashboard structure.
- `static/css/style.css` - responsive dark interface.
- `static/js/app.js` - browser interactions and rendering.
- `tests/test_web_app.py` - Flask-to-C integration tests.
- `requirements.txt` - Python dependency list.
- Render build command - installs requirements and compiles the C service.
- `project_report.md` - academic report, algorithms, complexity, test cases, and viva Q&A.
- `sample_output.txt` - example output from the C console mode.
- `.gitignore` - generated artifacts and local environment exclusions.

## GitHub workflow

To publish this project in a GitHub repository, create an empty repository on GitHub, then run these commands from this folder (replace the URL with your own repository URL):

```sh
git init
git add .
git commit -m "Build C linked-list playlist manager web app"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```
