import atexit
import json
import os
import queue
import shutil
import subprocess
import threading
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException


PROJECT_ROOT = Path(__file__).resolve().parent
TEXT_LIMIT_BYTES = 99
MAX_DURATION_SECONDS = 2_147_483_647
ALLOWED_ACTIONS = {
    "add",
    "search",
    "play",
    "next",
    "previous",
    "delete",
    "update",
    "reverse",
    "clear",
}
LIBRARY_FILE = PROJECT_ROOT / "data" / "music_library.json"
LIBRARY_URL_HOSTS = {
    "audio_url": "upload.wikimedia.org",
    "artwork_url": "upload.wikimedia.org",
    "source_page_url": "commons.wikimedia.org",
    "license_url": "creativecommons.org",
}
SUPPORTED_LICENSE_URLS = {
    "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC BY-SA 2.5": "https://creativecommons.org/licenses/by-sa/2.5/",
}


class CPlaylistService:
    """Owns one persistent C process and serializes its JSON-lines requests."""

    def __init__(self, project_root=PROJECT_ROOT, response_timeout_seconds=5):
        self.project_root = Path(project_root)
        self.source = self.project_root / "main.c"
        suffix = ".exe" if os.name == "nt" else ""
        self.binary = self.project_root / f"playlist_service{suffix}"
        self.lock = threading.Lock()
        self.process = None
        self.response_timeout_seconds = response_timeout_seconds
        self.response_lines = queue.Queue()
        self._build_service()
        self._start_service()

    def _build_service(self):
        if self.binary.exists() and self.binary.stat().st_mtime_ns >= self.source.stat().st_mtime_ns:
            return

        compiler_name = os.environ.get("CC", "gcc")
        compiler = shutil.which(compiler_name)
        if compiler is None:
            raise RuntimeError(
                f"C compiler '{compiler_name}' was not found. Install GCC and ensure it is on PATH."
            )

        command = [
            compiler,
            "-std=c99",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Wpedantic",
            "-Wconversion",
            "-Wshadow",
            str(self.source),
            "-o",
            str(self.binary),
        ]
        result = subprocess.run(
            command,
            cwd=self.project_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if result.returncode != 0:
            details = result.stderr.strip() or result.stdout.strip() or "No compiler details were provided."
            raise RuntimeError(f"Unable to compile the C playlist service:\n{details}")

    def _start_service(self):
        try:
            self.process = subprocess.Popen(
                [str(self.binary), "--json"],
                cwd=self.project_root,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=None,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
        except OSError as error:
            raise RuntimeError(f"Unable to start the C playlist service: {error}") from error
        self.response_reader = threading.Thread(target=self._read_responses, daemon=True)
        self.response_reader.start()

    def _read_responses(self):
        process = self.process
        if process is None or process.stdout is None:
            return
        try:
            for response_line in process.stdout:
                self.response_lines.put(response_line)
        except (OSError, UnicodeError, ValueError) as error:
            self.response_lines.put(error)
        finally:
            self.response_lines.put(None)

    def _stop_process(self, timeout_seconds=1):
        process = self.process
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=timeout_seconds)

    def _process_error(self):
        if self.process is None:
            return "The C playlist service is not running."
        return_code = self.process.poll()
        if return_code is None:
            return "The C playlist service did not return a response."
        return f"The C playlist service exited with code {return_code}."

    def request(self, payload):
        encoded_request = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        with self.lock:
            if self.process is None or self.process.poll() is not None:
                raise RuntimeError(self._process_error())
            try:
                self.process.stdin.write(encoded_request + "\n")
                self.process.stdin.flush()
            except (OSError, UnicodeError) as error:
                raise RuntimeError(f"Communication with the C playlist service failed: {error}") from error

            try:
                response_line = self.response_lines.get(timeout=self.response_timeout_seconds)
            except queue.Empty as error:
                self._stop_process()
                raise RuntimeError(
                    f"The C playlist service timed out after "
                    f"{self.response_timeout_seconds:g} seconds."
                ) from error

            if isinstance(response_line, Exception):
                raise RuntimeError(f"Reading from the C playlist service failed: {response_line}") from response_line
            if response_line is None:
                raise RuntimeError(self._process_error())
            try:
                response = json.loads(response_line)
            except json.JSONDecodeError as error:
                raise RuntimeError("The C playlist service returned invalid JSON.") from error
            if not isinstance(response, dict) or not isinstance(response.get("ok"), bool):
                raise RuntimeError("The C playlist service returned an unexpected response.")
            return response

    def close(self):
        with self.lock:
            process = self.process
            if process is None:
                return
            try:
                process.stdin.close()
            except OSError:
                self._stop_process(timeout_seconds=3)
            if process.poll() is None:
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self._stop_process(timeout_seconds=3)
            if process.stdout:
                process.stdout.close()
            self.process = None


def _validated_text(payload, field):
    value = payload.get(field)
    if not isinstance(value, str):
        raise ValueError(f"{field.replace('_', ' ').capitalize()} must be text.")
    value = value.strip()
    if not value:
        raise ValueError(f"{field.replace('_', ' ').capitalize()} cannot be empty.")
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{field.replace('_', ' ').capitalize()} contains invalid text.") from error
    if len(encoded) > TEXT_LIMIT_BYTES:
        raise ValueError(f"{field.replace('_', ' ').capitalize()} must be at most 99 UTF-8 bytes.")
    if any(ord(character) < 0x20 for character in value):
        raise ValueError(f"{field.replace('_', ' ').capitalize()} cannot contain control characters.")
    return value


def _validated_id(payload):
    song_id = payload.get("id")
    if (
        isinstance(song_id, bool)
        or not isinstance(song_id, int)
        or song_id < 1
        or song_id > MAX_DURATION_SECONDS
    ):
        raise ValueError("Song ID must be a positive whole number.")
    return song_id


def _validated_duration(payload):
    duration = payload.get("duration_seconds")
    if (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or duration < 1
        or duration > MAX_DURATION_SECONDS
    ):
        raise ValueError("Duration must be a positive whole number of seconds.")
    return duration


def _validated_catalog_url(value, expected_host):
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "https"
            and parsed.hostname == expected_host
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
            and bool(parsed.path)
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        return False


@lru_cache(maxsize=1)
def _load_music_library():
    with LIBRARY_FILE.open("r", encoding="utf-8") as library_file:
        library = json.load(library_file)
    if not isinstance(library, dict) or not isinstance(library.get("songs"), list):
        raise ValueError("The music library must contain a songs list.")

    seen_ids = set()
    required_text = (
        "id",
        "title",
        "artist",
        "album",
        "language",
        "genre",
        "source_platform",
        "license_type",
        "availability",
    )
    for song in library["songs"]:
        if not isinstance(song, dict):
            raise ValueError("Every music library entry must be an object.")
        if any(not isinstance(song.get(field), str) or not song[field].strip() for field in required_text):
            raise ValueError("Every music library entry must include its ID and song details.")
        if song["id"] in seen_ids:
            raise ValueError("Music library song IDs must be unique.")
        seen_ids.add(song["id"])
        duration = song.get("duration_seconds")
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 1:
            raise ValueError(f"Music library song {song['id']} has an invalid duration.")
        for field, expected_host in LIBRARY_URL_HOSTS.items():
            value = song.get(field)
            if field == "artwork_url" and value is None:
                continue
            if song["availability"] == "unavailable" and value is None:
                continue
            if not _validated_catalog_url(value, expected_host):
                raise ValueError(f"Music library song {song['id']} has an invalid {field}.")
        if song["availability"] not in {"available", "unavailable"}:
            raise ValueError(f"Music library song {song['id']} has an invalid availability status.")
        if song["availability"] == "available":
            if not isinstance(song.get("attribution_info"), str) or not song["attribution_info"].strip():
                raise ValueError(f"Available song {song['id']} must include attribution information.")
            if not song.get("audio_url") or not song.get("source_page_url") or not song.get("license_url"):
                raise ValueError(f"Available song {song['id']} must include verified source and license links.")
            if SUPPORTED_LICENSE_URLS.get(song["license_type"]) != song["license_url"]:
                raise ValueError(f"Music library song {song['id']} has an unsupported license type.")
            audio_path = urlsplit(song["audio_url"]).path.lower()
            source_path = urlsplit(song["source_page_url"]).path
            if not audio_path.endswith((".ogg", ".oga", ".wav", ".mp3")):
                raise ValueError(f"Music library song {song['id']} has an unsupported direct audio format.")
            if not source_path.startswith("/wiki/File:"):
                raise ValueError(f"Music library song {song['id']} has an invalid source page.")
        elif song.get("audio_url") is not None:
            raise ValueError(f"Unavailable song {song['id']} cannot include an audio URL.")
    return library


def create_app(playlist_service=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        if request.path.startswith("/api/"):
            response = error.get_response()
            response.data = json.dumps({"ok": False, "message": error.description})
            response.content_type = "application/json"
            return response
        return error

    if playlist_service is None:
        playlist_service = CPlaylistService()
        atexit.register(playlist_service.close)
    app.extensions["playlist_service"] = playlist_service

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/api/library")
    def music_library():
        try:
            return jsonify({"ok": True, **_load_music_library()}), 200
        except (OSError, ValueError, json.JSONDecodeError) as error:
            app.logger.error("Music library could not be loaded: %s", error)
            return jsonify({"ok": False, "message": "The music library is temporarily unavailable."}), 500

    @app.get("/api/state")
    def playlist_state():
        return _service_response(app, {"action": "state"})

    @app.post("/api/action")
    def playlist_action():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"ok": False, "message": "A JSON object is required."}), 400

        action = payload.get("action")
        if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
            return jsonify({"ok": False, "message": "Unknown playlist action."}), 400

        try:
            command = {"action": action}
            if action in {"add", "update"}:
                command.update(
                    {
                        "name": _validated_text(payload, "name"),
                        "artist": _validated_text(payload, "artist"),
                        "album": _validated_text(payload, "album"),
                        "duration_seconds": _validated_duration(payload),
                    }
                )
                if action == "update":
                    command["id"] = _validated_id(payload)
            elif action in {"play", "delete"}:
                command["id"] = _validated_id(payload)
            elif action == "search":
                command["query"] = _validated_text(payload, "query")
        except ValueError as error:
            return jsonify({"ok": False, "message": str(error)}), 400

        return _service_response(app, command)

    return app


def _service_response(app, command):
    try:
        response = app.extensions["playlist_service"].request(command)
    except RuntimeError as error:
        app.logger.error("C playlist service failure: %s", error)
        return jsonify({"ok": False, "message": str(error)}), 503

    return jsonify(response), 200 if response["ok"] else 400


app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
        threaded=True,
    )
