import atexit
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

from flask import Flask, jsonify, render_template, request


PROJECT_ROOT = Path(__file__).resolve().parent
TEXT_LIMIT_BYTES = 99
MAX_DURATION_SECONDS = 2_147_483_647
ALLOWED_ACTIONS = {"add", "search", "play", "next", "delete", "update", "reverse", "clear"}


class CPlaylistService:
    """Owns one persistent C process and serializes its JSON-lines requests."""

    def __init__(self, project_root=PROJECT_ROOT):
        self.project_root = Path(project_root)
        self.source = self.project_root / "main.c"
        suffix = ".exe" if os.name == "nt" else ""
        self.binary = self.project_root / f"playlist_service{suffix}"
        self.lock = threading.Lock()
        self.process = None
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
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
        except OSError as error:
            raise RuntimeError(f"Unable to start the C playlist service: {error}") from error

    def _process_error(self):
        if self.process is None:
            return "The C playlist service is not running."
        return_code = self.process.poll()
        if return_code is None:
            return "The C playlist service did not return a response."
        details = self.process.stderr.read().strip() if self.process.stderr else ""
        suffix = f" Details: {details}" if details else ""
        return f"The C playlist service exited with code {return_code}.{suffix}"

    def request(self, payload):
        encoded_request = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        with self.lock:
            if self.process is None or self.process.poll() is not None:
                raise RuntimeError(self._process_error())
            try:
                self.process.stdin.write(encoded_request + "\n")
                self.process.stdin.flush()
                response_line = self.process.stdout.readline()
            except (OSError, UnicodeError) as error:
                raise RuntimeError(f"Communication with the C playlist service failed: {error}") from error

            if not response_line:
                raise RuntimeError(self._process_error())
            try:
                response = json.loads(response_line)
            except json.JSONDecodeError as error:
                raise RuntimeError("The C playlist service returned invalid JSON.") from error
            if not isinstance(response, dict) or not isinstance(response.get("ok"), bool):
                raise RuntimeError("The C playlist service returned an unexpected response.")
            return response

    def close(self):
        process = self.process
        if process is None:
            return
        if process.poll() is None:
            try:
                process.stdin.close()
                process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        if process.stdout:
            process.stdout.close()
        if process.stderr:
            process.stderr.close()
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


def create_app(playlist_service=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

    if playlist_service is None:
        playlist_service = CPlaylistService()
        atexit.register(playlist_service.close)
    app.extensions["playlist_service"] = playlist_service

    @app.get("/")
    def home():
        return render_template("index.html")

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
