import unittest

from app import CPlaylistService, create_app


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

    def test_utf8_song_details_round_trip(self):
        created = self.add_song("夜に駆ける", artist="YOASOBI", album="THE BOOK", duration=261)
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json["songs"][0]["name"], "夜に駆ける")


if __name__ == "__main__":
    unittest.main()
