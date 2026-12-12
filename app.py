import atexit
import json
import logging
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
    """Owns a restartable C process and serializes its JSON-lines requests."""

    def __init__(self, project_root=PROJECT_ROOT, response_timeout_seconds=5):
        self.project_root = Path(project_root)
        self.source = self.project_root / "main.c"
        suffix = ".exe" if os.name == "nt" else ""
        self.binary = self.project_root / f"playlist_service{suffix}"
        self.lock = threading.Lock()
        self.process = None
        self.response_timeout_seconds = response_timeout_seconds
        self.response_lines = queue.Queue()
        self.state_snapshot = {
            "songs": [],
            "current_song_id": None,
            "next_song_id": 1,
            "id_exhausted": False,
        }
        self.owner_pid = os.getpid()
        self.closed = False
        self._build_service()
        with self.lock:
            self._start_and_restore()
        if hasattr(os, "register_at_fork"):
            os.register_at_fork(after_in_child=self._after_fork_child)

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
        response_lines = queue.Queue()
        try:
            process = subprocess.Popen(
                [str(self.binary), "--json"],
                cwd=self.project_root,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
        except OSError as error:
            raise RuntimeError(f"Unable to start the C playlist service: {error}") from error
        self.process = process
        self.response_lines = response_lines
        logging.getLogger(__name__).info(
            "Started C playlist service pid=%s for worker pid=%s",
            process.pid,
            os.getpid(),
        )
        self.response_reader = threading.Thread(
            target=self._read_responses,
            args=(process, response_lines),
            daemon=True,
        )
        self.response_reader.start()
        self.stderr_reader = threading.Thread(
            target=self._read_stderr,
            args=(process,),
            daemon=True,
        )
        self.stderr_reader.start()

    @staticmethod
    def _read_responses(process, response_lines):
        if process.stdout is None:
            return
        try:
            for response_line in process.stdout:
                response_lines.put(response_line)
        except (OSError, UnicodeError, ValueError) as error:
            response_lines.put(error)
        finally:
            response_lines.put(None)

    @staticmethod
    def _read_stderr(process):
        if process.stderr is None:
            return
        logger = logging.getLogger(__name__)
        try:
            for line in process.stderr:
                logger.warning("C playlist service: %s", line.rstrip())
        except (OSError, UnicodeError, ValueError) as error:
            logger.warning("Unable to read C playlist service stderr: %s", error)

    def _after_fork_child(self):
        process = self.process
        if process is not None:
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except (OSError, ValueError):
                        pass
        self.lock = threading.Lock()
        self.response_lines = queue.Queue()
        self.process = None
        self.owner_pid = os.getpid()
        self.closed = False

    def _stop_process(self, timeout_seconds=1):
        process = self.process
        if process is None:
            return
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=timeout_seconds)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=timeout_seconds)
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None:
                try:
                    stream.close()
                except (OSError, ValueError):
                    pass
        if self.process is process:
            self.process = None

    def _process_error(self):
        if self.process is None:
            return "The C playlist service is not running."
        return_code = self.process.poll()
        if return_code is None:
            return "The C playlist service did not return a response."
        return f"The C playlist service exited with code {return_code}."

    def _start_and_restore(self):
        if self.closed:
            raise RuntimeError("The C playlist service has been closed.")
        self._start_service()
        try:
            for song in self.state_snapshot["songs"]:
                response = self._exchange(
                    {
                        "action": "restore_song",
                        **song,
                    }
                )
                if not response["ok"]:
                    raise RuntimeError(response.get("message", "Unable to restore a playlist song."))

            response = self._exchange(
                {
                    "action": "restore_cursor",
                    "next_song_id": self.state_snapshot["next_song_id"],
                    "id_exhausted": self.state_snapshot["id_exhausted"],
                }
            )
            if not response["ok"]:
                raise RuntimeError(response.get("message", "Unable to restore playlist ID state."))

            current_song_id = self.state_snapshot["current_song_id"]
            if current_song_id is not None:
                response = self._exchange({"action": "play", "id": current_song_id})
                if not response["ok"]:
                    raise RuntimeError(response.get("message", "Unable to restore current song."))
        except RuntimeError:
            self._stop_process()
            raise

    def _exchange(self, payload):
        process = self.process
        if process is None or process.poll() is not None:
            raise RuntimeError(self._process_error())
        try:
            process.stdin.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
            process.stdin.flush()
        except (OSError, UnicodeError, ValueError) as error:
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
            try:
                process.wait(timeout=0.1)
            except subprocess.TimeoutExpired:
                pass
            raise RuntimeError(self._process_error())
        try:
            response = json.loads(response_line)
        except json.JSONDecodeError as error:
            self._stop_process()
            raise RuntimeError("The C playlist service returned invalid JSON.") from error
        if (
            not isinstance(response, dict)
            or not isinstance(response.get("ok"), bool)
            or not isinstance(response.get("songs"), list)
            or isinstance(response.get("next_song_id"), bool)
            or not isinstance(response.get("next_song_id"), int)
            or response["next_song_id"] < 1
            or not isinstance(response.get("id_exhausted"), bool)
            or (
                response.get("current_song_id") is not None
                and (
                    isinstance(response.get("current_song_id"), bool)
                    or not isinstance(response.get("current_song_id"), int)
                )
            )
            or any(
                not isinstance(song, dict)
                or isinstance(song.get("id"), bool)
                or not isinstance(song.get("id"), int)
                or not isinstance(song.get("name"), str)
                or not isinstance(song.get("artist"), str)
                or not isinstance(song.get("album"), str)
                or isinstance(song.get("duration_seconds"), bool)
                or not isinstance(song.get("duration_seconds"), int)
                for song in response.get("songs", [])
            )
        ):
            self._stop_process()
            raise RuntimeError("The C playlist service returned an unexpected response.")
        return response

    def _save_state(self, response):
        self.state_snapshot = {
            "songs": [
                {
                    "id": song["id"],
                    "name": song["name"],
                    "artist": song["artist"],
                    "album": song["album"],
                    "duration_seconds": song["duration_seconds"],
                }
                for song in response["songs"]
            ],
            "current_song_id": response.get("current_song_id"),
            "next_song_id": response["next_song_id"],
            "id_exhausted": response["id_exhausted"],
        }

    def request(self, payload):
        with self.lock:
            if self.closed:
                raise RuntimeError("The C playlist service has been closed.")
            if self.owner_pid != os.getpid():
                self._after_fork_child()
            state_request = payload.get("action") == "state"
            for attempt in range(2 if state_request else 1):
                if self.process is None or self.process.poll() is not None:
                    if self.process is not None:
                        logging.getLogger(__name__).warning(
                            "%s Restarting service and restoring in-memory playlist state.",
                            self._process_error(),
                        )
                        self._stop_process()
                    self._start_and_restore()
                try:
                    response = self._exchange(payload)
                except RuntimeError:
                    process = self.process
                    exited_during_request = process is not None and process.poll() is not None
                    self._stop_process()
                    if state_request and attempt == 0 and exited_during_request:
                        logging.getLogger(__name__).warning(
                            "C playlist service exited during a state request; restarting and retrying once."
                        )
                        continue
                    raise
                self._save_state(response)
                return response
            raise RuntimeError("The C playlist service could not return playlist state.")

    def close(self):
        with self.lock:
            process = self.process
            if process is None:
                self.closed = True
                return
            self.closed = True
            try:
                if process.stdin:
                    process.stdin.close()
            except (OSError, ValueError):
                pass
            if process.poll() is None:
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self._stop_process(timeout_seconds=3)
            if self.process is process:
                logging.getLogger(__name__).info(
                    "Stopping C playlist service pid=%s during worker shutdown (exit=%s)",
                    process.pid,
                    process.poll(),
                )
                self._stop_process(timeout_seconds=3)


class WorkerPlaylistService:
    """Create and own the C service inside the serving worker, not the Gunicorn master."""

    def __init__(self):
        self.lock = threading.Lock()
        self.owner_pid = os.getpid()
        self.service = None

    def _service_for_worker(self):
        if self.owner_pid != os.getpid():
            self.lock = threading.Lock()
            self.owner_pid = os.getpid()
            self.service = None
        with self.lock:
            if self.service is None:
                self.service = CPlaylistService()
            return self.service

    def request(self, payload):
        return self._service_for_worker().request(payload)

    def close(self):
        if self.owner_pid != os.getpid():
            return
        with self.lock:
            service = self.service
            self.service = None
            if service is not None:
                service.close()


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
        "audio_verification",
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
        verification = song["audio_verification"]
        if verification not in {
            "playback_verified",
            "rate_limited",
            "playback_unverified",
            "no_licensed_source",
        }:
            raise ValueError(f"Music library song {song['id']} has an invalid audio verification status.")

        if (song["availability"] == "available") != (verification == "playback_verified"):
            raise ValueError(f"Music library song {song['id']} has inconsistent audio availability.")
        if verification == "rate_limited" and song.get("audio_url") is None:
            raise ValueError(f"Rate-limited song {song['id']} must retain its candidate audio URL.")
        if verification in {"playback_unverified", "no_licensed_source"} and song.get("audio_url") is not None:
            raise ValueError(f"Unverified song {song['id']} cannot expose a playable audio URL.")
        if verification == "no_licensed_source":
            if song["license_type"] != "Not verified":
                raise ValueError(f"Song {song['id']} without a licensed source cannot claim a license.")
            if song.get("source_page_url") is not None or song.get("license_url") is not None:
                raise ValueError(f"Song {song['id']} without a licensed source cannot link unverified metadata.")
        else:
            if not isinstance(song.get("attribution_info"), str) or not song["attribution_info"].strip():
                raise ValueError(f"Licensed song {song['id']} must include attribution information.")
            if not song.get("source_page_url") or not song.get("license_url"):
                raise ValueError(f"Licensed song {song['id']} must include source and license links.")
            if SUPPORTED_LICENSE_URLS.get(song["license_type"]) != song["license_url"]:
                raise ValueError(f"Music library song {song['id']} has an unsupported license type.")
            source_path = urlsplit(song["source_page_url"]).path
            if not source_path.startswith("/wiki/File:"):
                raise ValueError(f"Music library song {song['id']} has an invalid source page.")
            if verification in {"playback_verified", "rate_limited"}:
                if not song.get("audio_url"):
                    raise ValueError(f"Song {song['id']} must include its direct audio URL.")
                audio_path = urlsplit(song["audio_url"]).path.lower()
                if not audio_path.endswith((".ogg", ".oga", ".wav", ".mp3")):
                    raise ValueError(f"Music library song {song['id']} has an unsupported direct audio format.")
            elif song.get("audio_url") is not None:
                raise ValueError(f"Unverified song {song['id']} cannot include a playable audio URL.")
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
        playlist_service = WorkerPlaylistService()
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
