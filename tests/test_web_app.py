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
        self.assertEqual(sum(song["availability"] == "available" for song in library.json["songs"]), 14)
        self.assertEqual(sum(song["availability"] == "unavailable" for song in library.json["songs"]), 10)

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
        service = CPlaylistService.__new__(CPlaylistService)
        service.lock = threading.Lock()
        service.response_timeout_seconds = 0.1
        service.response_lines = queue.Queue()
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
        service.response_reader = threading.Thread(target=service._read_responses, daemon=True)
        service.response_reader.start()
        self.addCleanup(service.close)

        started = time.monotonic()
        response = create_app(service).test_client().get("/api/state")

        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json["ok"])
        self.assertIn("timed out", response.json["message"])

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
            self.assertIn("source_platform", song)
            self.assertIn("license_type", song)
            self.assertIn("attribution_info", song)
            self.assertNotIn("preview_url", song)
            if song["availability"] == "available":
                audio = urlsplit(song["audio_url"])
                source = urlsplit(song["source_page_url"])
                license_link = urlsplit(song["license_url"])
                self.assertEqual(audio.hostname, "upload.wikimedia.org")
                self.assertTrue(audio.path.lower().endswith((".ogg", ".oga", ".wav", ".mp3")))
                self.assertEqual(source.hostname, "commons.wikimedia.org")
                self.assertEqual(license_link.hostname, "creativecommons.org")
                self.assertEqual(SUPPORTED_LICENSE_URLS[song["license_type"]], song["license_url"])
                self.assertTrue(song["attribution_info"])
            else:
                self.assertIsNone(song["audio_url"])
                self.assertTrue(song["availability_note"])
                if song["source_page_url"] is not None:
                    self.assertEqual(urlsplit(song["source_page_url"]).hostname, "commons.wikimedia.org")
                if song["license_url"] is not None:
                    self.assertEqual(urlsplit(song["license_url"]).hostname, "creativecommons.org")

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
