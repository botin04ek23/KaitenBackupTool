import unittest

from import_manager import ImportManager
from kaiten_api import KaitenAPIClient


class FakeResponse:
    def __init__(self, status_code=201, payload=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = str(self._payload)

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.calls = []
        self._counters = {
            "spaces": 1000,
            "boards": 2000,
            "columns": 3000,
            "lanes": 4000,
            "cards": 5000,
        }

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json))

        def _next_id(name):
            current = self._counters[name]
            self._counters[name] += 1
            return current

        if url == f"{self.base_url}/spaces":
            return FakeResponse(payload={"id": _next_id("spaces"), "name": json.get("title", "")})
        if url.endswith("/boards"):
            return FakeResponse(payload={"id": _next_id("boards"), "name": json.get("name", "")})
        if url.endswith("/columns"):
            return FakeResponse(payload={"id": _next_id("columns"), "name": json.get("name", "")})
        if url.endswith("/lanes"):
            return FakeResponse(payload={"id": _next_id("lanes"), "name": json.get("name", "")})
        if url.endswith("/cards"):
            return FakeResponse(payload={"id": _next_id("cards"), "title": json.get("title", "")})

        return FakeResponse(status_code=404)


class ImportEndpointsTest(unittest.TestCase):
    def setUp(self):
        self.client = KaitenAPIClient("example.kaiten.ru", "token")
        self.fake_session = FakeSession(self.client.base_url)
        self.client.session = self.fake_session
        self.manager = ImportManager(self.client)

    def test_import_uses_correct_endpoints(self):
        import_data = {
            "version": "1.0",
            "spaces": [
                {"id": 1, "name": "Test Space", "description": "Demo space"}
            ],
            "boards": [
                {"id": 10, "name": "Board", "description": "Demo board", "space_id": 1, "type": "kanban"}
            ],
            "columns": [
                {"id": 100, "name": "Column", "board_id": 10, "position": 0}
            ],
            "lanes": [
                {"id": 200, "name": "Lane", "board_id": 10, "position": 0}
            ],
            "cards": [
                {
                    "id": 300,
                    "title": "Card",
                    "description": "Demo card",
                    "board_id": 10,
                    "column_id": 100,
                    "lane_id": 200,
                    "position": 0
                }
            ],
            "comments": [],
            "custom_fields": [],
            "card_files": [],
            "users": [],
            "folders": [],
            "documents": [],
            "document_files": [],
            "tags": [],
            "card_types": [],
            "members": []
        }

        stats = self.manager.import_data(import_data)

        # Проверяем, что все основные сущности импортированы
        self.assertEqual(stats["spaces"], 1)
        self.assertEqual(stats["boards"], 1)
        self.assertEqual(stats["columns"], 1)
        self.assertEqual(stats["lanes"], 1)
        self.assertEqual(stats["cards"], 1)

        # Проверяем корректность эндпоинтов
        endpoints = [url for url, _ in self.fake_session.calls]
        self.assertEqual(endpoints[0], f"{self.client.base_url}/spaces")
        self.assertTrue(endpoints[1].startswith(f"{self.client.base_url}/spaces/"))
        self.assertTrue(endpoints[1].endswith("/boards"))
        self.assertTrue(endpoints[2].startswith(f"{self.client.base_url}/boards/"))
        self.assertTrue(endpoints[2].endswith("/columns"))
        self.assertTrue(endpoints[3].startswith(f"{self.client.base_url}/boards/"))
        self.assertTrue(endpoints[3].endswith("/lanes"))
        # Карточки создаются через /cards, а не /boards/{id}/cards
        self.assertEqual(endpoints[4], f"{self.client.base_url}/cards")

        # Проверяем полезную нагрузку
        _, space_payload = self.fake_session.calls[0]
        self.assertEqual(space_payload["title"], "Test Space")

        _, board_payload = self.fake_session.calls[1]
        self.assertEqual(board_payload["name"], "Board")
        self.assertEqual(board_payload["title"], "Board")
        self.assertEqual(board_payload["type"], "kanban")

        _, column_payload = self.fake_session.calls[2]
        self.assertEqual(column_payload["name"], "Column")
        self.assertEqual(column_payload["title"], "Column")

        _, lane_payload = self.fake_session.calls[3]
        self.assertEqual(lane_payload["name"], "Lane")
        self.assertEqual(lane_payload["title"], "Lane")

        _, card_payload = self.fake_session.calls[4]
        self.assertEqual(card_payload["title"], "Card")
        self.assertIn("board_id", card_payload)  # board_id должен быть в теле запроса


if __name__ == "__main__":
    unittest.main()

