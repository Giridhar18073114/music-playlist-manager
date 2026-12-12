from concurrent.futures import ThreadPoolExecutor
import queue
import subprocess
import sys
import threading
import time
import unittest
from urllib.parse import urlsplit

from app import CPlaylistService, SUPPORTED_LICENSE_URLS, _validated_catalog_url, create_app


class PlaylistWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playlist_service = CPlaylistService()
        cls.app = create_app(cls.playlist_service)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        cls.playlist_service.close()

    def setUp(self):
        self.client.post("/api/action", json={"action": "clear"})

    def post_action(self, action, **values):
        return self.client.post("/api/action", json={"action": action, **values})

    def add_song(self, name, artist="Test Artist", album="Test Album", duration=180):
        return self.post_action(
            "add",
            name=name,
            artist=artist,
            album=album,
            duration_seconds=duration,
        )

    def create_isolated_service(self, response_timeout_seconds=5):
        service = CPlaylistService(response_timeout_seconds=response_timeout_seconds)
        app = create_app(service)
        app.config["TESTING"] = True
        self.addCleanup(service.close)
        return service, app

    @staticmethod
    def exit_service(service, graceful=False):
        process = service.process
        if graceful:
            process.stdin.close()
        else:
            process.terminate()
        return_code = process.wait(timeout=3)
        return process.pid, return_code

    def test_dashboard_and_state_route(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"DSA visualization", page.data)

        state = self.client.get("/api/state")
        self.assertEqual(state.status_code, 200)
        self.assertEqual(state.json["statistics"]["count"], 0)
        self.assertEqual(state.json["songs"], [])

        library = self.client.get("/api/library")
        self.assertEqual(library.status_code, 200)
        self.assertEqual(len(library.json["songs"]), 24)
        self.assertEqual(
            {song["language"] for song in library.json["songs"]},
            {"English", "Hindi", "Kannada"},
        )
        self.assertIn(b'<audio id="audio-player" controls', page.data)
        self.assertIn(b'id="genre-filter"', page.data)
        self.assertEqual(sum(song["availability"] == "available" for song in library.json["songs"]), 2)
        self.assertEqual(sum(song["audio_verification"] == "rate_limited" for song in library.json["songs"]), 12)
        self.assertEqual(sum(song["availability"] == "unavailable" for song in library.json["songs"]), 22)

    def test_default_app_starts_c_service_inside_first_playlist_request(self):
        app = create_app()
        app.config["TESTING"] = True
        worker_service = app.extensions["playlist_service"]
        self.addCleanup(worker_service.close)

        self.assertIsNone(worker_service.service)
        client = app.test_client()
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/api/library").status_code, 200)
        self.assertIsNone(worker_service.service)

        state = client.get("/api/state")

        self.assertEqual(state.status_code, 200)
        self.assertIsNotNone(worker_service.service)
        self.assertIsNone(worker_service.service.process.poll())

    def test_concurrent_first_requests_share_one_worker_service(self):
        app = create_app()
        app.config["TESTING"] = True
        worker_service = app.extensions["playlist_service"]
        self.addCleanup(worker_service.close)

        def get_state(_index):
            with app.test_client() as client:
                return client.get("/api/state")

        with ThreadPoolExecutor(max_workers=8) as executor:
            responses = list(executor.map(get_state, range(8)))

        self.assertTrue(all(response.status_code == 200 for response in responses))
        self.assertIsNotNone(worker_service.service)
        self.assertIsNone(worker_service.service.process.poll())
        self.assertEqual(
            sum(response.json["statistics"]["count"] for response in responses),
            0,
        )

    def test_service_shutdown_closes_stdin_and_stops_c_child_cleanly(self):
        service, _app = self.create_isolated_service()
        process = service.process

        service.close()

        self.assertEqual(process.wait(timeout=1), 0)
        self.assertTrue(service.closed)
        with self.assertRaisesRegex(RuntimeError, "has been closed"):
            service.request({"action": "state"})

    def test_linked_list_operations_and_stack_reverse(self):
        self.assertEqual(self.add_song("First Light", "The Aster", duration=121).json["songs"][0]["id"], 1)
        self.add_song("Night Drive", "The Aster", duration=200)
        self.add_song("Quiet City", "Mira", duration=245)

        search = self.post_action("search", query="aster")
        self.assertEqual([song["id"] for song in search.json["matches"]], [1, 2])

        reverse = self.post_action("reverse")
        self.assertEqual([song["id"] for song in reverse.json["reverse_songs"]], [3, 2, 1])
        self.assertEqual([song["id"] for song in reverse.json["songs"]], [1, 2, 3])

        played = self.post_action("play", id=2)
        self.assertEqual(played.json["current_song_id"], 2)
        next_song = self.post_action("next")
        self.assertEqual(next_song.json["current_song_id"], 3)
        wrapped = self.post_action("next")
        self.assertEqual(wrapped.json["current_song_id"], 1)
        previous = self.post_action("previous")
        self.assertEqual(previous.json["current_song_id"], 3)
        wrapped_previous = self.post_action("previous")
        self.assertEqual(wrapped_previous.json["current_song_id"], 2)

        deleted = self.post_action("delete", id=1)
        self.assertTrue(deleted.json["ok"])
        self.assertEqual(deleted.json["current_song_id"], 2)
        self.assertEqual([song["id"] for song in deleted.json["songs"]], [2, 3])

        updated = self.post_action(
            "update",
            id=2,
            name="Night Drive (Live)",
            artist="The Aster",
            album="Sessions",
            duration_seconds=205,
        )
        self.assertEqual(updated.json["songs"][0]["name"], "Night Drive (Live)")
        self.assertEqual(updated.json["statistics"]["duration_seconds"], 450)

        cleared = self.post_action("clear")
        self.assertTrue(cleared.json["ok"])
        self.assertEqual(cleared.json["statistics"]["count"], 0)
        self.assertIsNone(cleared.json["current_song_id"])

    def test_validation_and_missing_song_errors(self):
        invalid_song = self.add_song("   ", duration=0)
        self.assertEqual(invalid_song.status_code, 400)
        self.assertIn("cannot be empty", invalid_song.json["message"])

        too_long = self.add_song("x" * 100)
        self.assertEqual(too_long.status_code, 400)

        missing_song = self.post_action("play", id=99)
        self.assertEqual(missing_song.status_code, 400)
        self.assertEqual(missing_song.json["message"], "Song not found.")

        unknown_action = self.post_action("shuffle")
        self.assertEqual(unknown_action.status_code, 400)

    def test_unresponsive_c_service_times_out_with_json_error(self):
        service, app = self.create_isolated_service(response_timeout_seconds=0.1)
        service._stop_process()
        service.process = subprocess.Popen(
            [
                sys.executable,
                "-u",
                "-c",
                "import sys, time; sys.stdin.readline(); time.sleep(30)",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        service.response_lines = queue.Queue()
        service.response_reader = threading.Thread(
            target=service._read_responses,
            args=(service.process, service.response_lines),
            daemon=True,
        )
        service.response_reader.start()
        service.stderr_reader = threading.Thread(
            target=service._read_stderr,
            args=(service.process,),
            daemon=True,
        )
        service.stderr_reader.start()

        started = time.monotonic()
        response = app.test_client().get("/api/state")

        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json["ok"])
        self.assertIn("timed out", response.json["message"])

    def test_c_process_unexpected_exit_is_detected_and_restarted(self):
        service, _app = self.create_isolated_service()
        service.request({"action": "add", "name": "First", "artist": "Artist",
                         "album": "Album", "duration_seconds": 90})
        old_pid, exit_code = self.exit_service(service)
        self.assertNotEqual(exit_code, 0)

        state = service.request({"action": "state"})

        self.assertNotEqual(service.process.pid, old_pid)
        self.assertIsNone(service.process.poll())
        self.assertEqual([song["name"] for song in state["songs"]], ["First"])

    def test_c_process_exit_code_zero_is_recovered_after_stdin_eof(self):
        service, _app = self.create_isolated_service()
        service.request({"action": "add", "name": "EOF Song", "artist": "Artist",
                         "album": "Album", "duration_seconds": 91})
        old_pid, exit_code = self.exit_service(service, graceful=True)
        self.assertEqual(exit_code, 0)

        state = service.request({"action": "state"})

        self.assertNotEqual(service.process.pid, old_pid)
        self.assertIsNone(service.process.poll())
        self.assertEqual([song["name"] for song in state["songs"]], ["EOF Song"])

    def test_state_request_retries_when_service_exits_cleanly_mid_request(self):
        service, _app = self.create_isolated_service()
        service._stop_process()
        service.process = subprocess.Popen(
            [sys.executable, "-u", "-c",
             "import sys; sys.stdin.readline(); sys.exit(0)"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        service.response_lines = queue.Queue()
        service.response_reader = threading.Thread(
            target=service._read_responses,
            args=(service.process, service.response_lines),
            daemon=True,
        )
        service.response_reader.start()

        state = service.request({"action": "state"})

        self.assertTrue(state["ok"])
        self.assertEqual(state["songs"], [])
        self.assertIsNone(service.process.poll())

    def test_c_process_nonzero_exit_is_recovered(self):
        service, _app = self.create_isolated_service()
        service.request({"action": "add", "name": "Restart Song", "artist": "Artist",
                         "album": "Album", "duration_seconds": 92})
        old_pid, exit_code = self.exit_service(service)
        self.assertNotEqual(exit_code, 0)

        state = service.request({"action": "state"})

        self.assertNotEqual(service.process.pid, old_pid)
        self.assertEqual(state["songs"][0]["id"], 1)
        self.assertEqual(state["songs"][0]["name"], "Restart Song")

    def test_c_process_restarts_successfully_and_accepts_mutation(self):
        service, _app = self.create_isolated_service()
        service.request({"action": "add", "name": "Existing", "artist": "Artist",
                         "album": "Album", "duration_seconds": 93})
        old_pid, _exit_code = self.exit_service(service)

        added = service.request({"action": "add", "name": "New", "artist": "Artist",
                                 "album": "Album", "duration_seconds": 94})

        self.assertNotEqual(service.process.pid, old_pid)
        self.assertTrue(added["ok"])
        self.assertEqual([song["name"] for song in added["songs"]], ["Existing", "New"])

    def test_multiple_sequential_playlist_requests_keep_one_live_process(self):
        service, _app = self.create_isolated_service()
        pid = service.process.pid
        first = service.request({"action": "add", "name": "One", "artist": "Artist",
                                 "album": "Album", "duration_seconds": 10})
        second = service.request({"action": "add", "name": "Two", "artist": "Artist",
                                  "album": "Album", "duration_seconds": 20})
        played = service.request({"action": "play", "id": first["songs"][0]["id"]})
        next_song = service.request({"action": "next"})
        previous_song = service.request({"action": "previous"})
        reverse = service.request({"action": "reverse"})
        state = service.request({"action": "state"})

        self.assertEqual(service.process.pid, pid)
        self.assertIsNone(service.process.poll())
        self.assertEqual(second["statistics"]["count"], 2)
        self.assertEqual(played["current_song_id"], 1)
        self.assertEqual(next_song["current_song_id"], 2)
        self.assertEqual(previous_song["current_song_id"], 1)
        self.assertEqual([song["id"] for song in reverse["reverse_songs"]], [2, 1])
        self.assertEqual([song["id"] for song in state["songs"]], [1, 2])

    def test_concurrent_requests_are_serialized_without_response_mixups(self):
        service, app = self.create_isolated_service()

        def add_song(index):
            with app.test_client() as client:
                return client.post(
                    "/api/action",
                    json={
                        "action": "add",
                        "name": f"Concurrent {index}",
                        "artist": "Artist",
                        "album": "Album",
                        "duration_seconds": index + 1,
                    },
                )

        with ThreadPoolExecutor(max_workers=8) as executor:
            responses = list(executor.map(add_song, range(8)))

        self.assertTrue(all(response.status_code == 200 for response in responses))
        state = service.request({"action": "state"})
        self.assertEqual(state["statistics"]["count"], 8)
        self.assertEqual(sorted(song["id"] for song in state["songs"]), list(range(1, 9)))

    def test_playlist_operations_continue_after_process_restart(self):
        service, _app = self.create_isolated_service()
        client = create_app(service).test_client()
        for name in ("One", "Two", "Three"):
            self.assertEqual(
                client.post(
                    "/api/action",
                    json={"action": "add", "name": name, "artist": "Artist",
                          "album": "Album", "duration_seconds": 100},
                ).status_code,
                200,
            )
        client.post("/api/action", json={"action": "play", "id": 2})
        client.post("/api/action", json={"action": "delete", "id": 3})
        old_pid, exit_code = self.exit_service(service, graceful=True)
        self.assertEqual(exit_code, 0)

        restarted_state = client.get("/api/state")
        added = client.post(
            "/api/action",
            json={"action": "add", "name": "Four", "artist": "Artist",
                  "album": "Album", "duration_seconds": 100},
        )
        removed = client.post("/api/action", json={"action": "delete", "id": 1})
        next_song = client.post("/api/action", json={"action": "next"})
        previous_song = client.post("/api/action", json={"action": "previous"})
        reverse = client.post("/api/action", json={"action": "reverse"})
        display = client.get("/api/state")

        self.assertEqual(restarted_state.status_code, 200)
        self.assertNotEqual(service.process.pid, old_pid)
        self.assertEqual([song["id"] for song in restarted_state.json["songs"]], [1, 2])
        self.assertEqual(added.json["songs"][-1]["id"], 4)
        self.assertTrue(removed.json["ok"])
        self.assertEqual(next_song.json["current_song_id"], 4)
        self.assertEqual(previous_song.json["current_song_id"], 2)
        self.assertEqual([song["id"] for song in reverse.json["reverse_songs"]], [4, 2])
        self.assertEqual([song["id"] for song in display.json["songs"]], [2, 4])
        self.assertIsNone(service.process.poll())

    def test_service_restarts_after_a_communication_timeout(self):
        service, _app = self.create_isolated_service(response_timeout_seconds=0.1)
        service.request({"action": "add", "name": "Kept", "artist": "Artist",
                         "album": "Album", "duration_seconds": 95})
        service._stop_process()
        service.process = subprocess.Popen(
            [sys.executable, "-u", "-c",
             "import sys, time; sys.stdin.readline(); time.sleep(30)"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        service.response_lines = queue.Queue()
        service.response_reader = threading.Thread(
            target=service._read_responses,
            args=(service.process, service.response_lines),
            daemon=True,
        )
        service.response_reader.start()

        with self.assertRaisesRegex(RuntimeError, "timed out"):
            service.request({"action": "state"})
        state = service.request({"action": "state"})

        self.assertEqual([song["name"] for song in state["songs"]], ["Kept"])
        self.assertIsNone(service.process.poll())

    def test_api_http_errors_return_json(self):
        wrong_method = self.client.get("/api/action")
        self.assertEqual(wrong_method.status_code, 405)
        self.assertEqual(wrong_method.json["ok"], False)
        self.assertEqual(set(wrong_method.headers["Allow"].split(", ")), {"OPTIONS", "POST"})

        oversized_request = self.client.post(
            "/api/action",
            data=b"x" * (16 * 1024 + 1),
            content_type="application/json",
        )
        self.assertEqual(oversized_request.status_code, 413)
        self.assertFalse(oversized_request.json["ok"])

    def test_utf8_song_details_round_trip(self):
        created = self.add_song("夜に駆ける", artist="YOASOBI", album="THE BOOK", duration=261)
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json["songs"][0]["name"], "夜に駆ける")

    def test_library_sources_and_previous_on_empty_playlist(self):
        songs = self.client.get("/api/library").json["songs"]
        for song in songs:
            self.assertIn("audio_url", song)
            self.assertIn(
                song["audio_verification"],
                {"playback_verified", "rate_limited", "playback_unverified", "no_licensed_source"},
            )
            self.assertIn("source_platform", song)
            self.assertIn("license_type", song)
            self.assertIn("attribution_info", song)
            self.assertNotIn("preview_url", song)
            if song["audio_verification"] in {"playback_verified", "rate_limited"}:
                audio = urlsplit(song["audio_url"])
                source = urlsplit(song["source_page_url"])
                license_link = urlsplit(song["license_url"])
                self.assertEqual(
                    song["availability"],
                    "available" if song["audio_verification"] == "playback_verified" else "unavailable",
                )
                self.assertEqual(audio.hostname, "upload.wikimedia.org")
                self.assertTrue(audio.path.lower().endswith((".ogg", ".oga", ".wav", ".mp3")))
                self.assertEqual(source.hostname, "commons.wikimedia.org")
                self.assertEqual(license_link.hostname, "creativecommons.org")
                self.assertEqual(SUPPORTED_LICENSE_URLS[song["license_type"]], song["license_url"])
                self.assertTrue(song["attribution_info"])
                if song["audio_verification"] == "rate_limited":
                    self.assertIn("HTTP 429", song["availability_note"])
            else:
                self.assertIsNone(song["audio_url"])
                self.assertTrue(song["availability_note"])
                if song["source_page_url"] is not None:
                    self.assertEqual(urlsplit(song["source_page_url"]).hostname, "commons.wikimedia.org")
                if song["license_url"] is not None:
                    self.assertEqual(urlsplit(song["license_url"]).hostname, "creativecommons.org")

        self.assertEqual(
            sum(song["audio_verification"] == "playback_verified" for song in songs),
            2,
        )
        self.assertEqual(
            sum(song["audio_verification"] == "rate_limited" for song in songs),
            12,
        )
        self.assertTrue(_validated_catalog_url(
            "https://upload.wikimedia.org/wikipedia/commons/example.ogg",
            "upload.wikimedia.org",
        ))
        self.assertFalse(_validated_catalog_url(
            "https://example.com/audio.ogg",
            "upload.wikimedia.org",
        ))
        self.assertFalse(_validated_catalog_url(
            "https://upload.wikimedia.org/wikipedia/commons/example.ogg?redirect=1",
            "upload.wikimedia.org",
        ))

        empty_previous = self.post_action("previous")
        self.assertEqual(empty_previous.status_code, 400)
        self.assertEqual(empty_previous.json["message"], "The playlist is empty.")

    def test_every_library_song_can_be_added_to_the_c_list(self):
        service = CPlaylistService()
        client = create_app(service).test_client()
        try:
            songs = client.get("/api/library").json["songs"]
            for song in songs:
                response = client.post(
                    "/api/action",
                    json={
                        "action": "add",
                        "name": song["title"],
                        "artist": song["artist"],
                        "album": song["album"],
                        "duration_seconds": song["duration_seconds"],
                    },
                )
                self.assertEqual(response.status_code, 200, song["title"])
            state = client.get("/api/state").json
            self.assertEqual(state["statistics"]["count"], len(songs))
        finally:
            service.close()


if __name__ == "__main__":
    unittest.main()
