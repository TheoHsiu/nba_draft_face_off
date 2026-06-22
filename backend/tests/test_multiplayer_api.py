from fastapi.testclient import TestClient

from backend.app_factory import create_app
from backend.storage import Storage


def _create_client(tmp_path):
    db_file = tmp_path / "test_draft.db"
    storage = Storage(database_url=f"sqlite:///{db_file}")
    app = create_app(storage=storage)
    return TestClient(app)


def test_two_players_can_join_and_pick(tmp_path):
    client = _create_client(tmp_path)

    create = client.post("/rooms", json={"mode": "Snake"})
    assert create.status_code == 200
    room_1 = create.json()
    room_code = room_1["room_code"]
    player_1 = room_1["player_id"]
    assert room_1["team"] == "Team 1"

    join = client.post(f"/rooms/{room_code}/join", json={})
    assert join.status_code == 200
    room_2 = join.json()
    player_2 = room_2["player_id"]
    assert room_2["team"] == "Team 2"

    available = client.get(f"/rooms/{room_code}/available_players")
    assert available.status_code == 200
    first_option = available.json()["players"][0]

    pick_1 = client.post(
        f"/rooms/{room_code}/pick",
        json={
            "player_id": player_1,
            "position": "PG",
            "player": first_option["player"],
            "season": first_option["season"],
        },
    )
    assert pick_1.status_code == 200

    bad_repeat = client.post(
        f"/rooms/{room_code}/pick",
        json={
            "player_id": player_1,
            "position": "SG",
            "player": first_option["player"],
            "season": first_option["season"],
        },
    )
    assert bad_repeat.status_code == 400

    available_2 = client.get(f"/rooms/{room_code}/available_players")
    next_option = available_2.json()["players"][0]
    pick_2 = client.post(
        f"/rooms/{room_code}/pick",
        json={
            "player_id": player_2,
            "position": "PG",
            "player": next_option["player"],
            "season": next_option["season"],
        },
    )
    assert pick_2.status_code == 200


def test_websocket_receives_state_updates(tmp_path):
    client = _create_client(tmp_path)
    room = client.post("/rooms", json={"mode": "Snake"}).json()
    room_code = room["room_code"]
    p1 = room["player_id"]
    p2 = client.post(f"/rooms/{room_code}/join", json={}).json()["player_id"]

    with client.websocket_connect(f"/ws/{room_code}/{p1}") as ws1:
        first_message = ws1.receive_json()
        assert first_message["event"] == "state_snapshot"
        available = client.get(f"/rooms/{room_code}/available_players").json()["players"][0]
        with client.websocket_connect(f"/ws/{room_code}/{p2}") as _ws2:
            pick = client.post(
                f"/rooms/{room_code}/pick",
                json={
                    "player_id": p1,
                    "position": "PG",
                    "player": available["player"],
                    "season": available["season"],
                },
            )
            assert pick.status_code == 200
            update = ws1.receive_json()
            assert update["event"] == "state_updated"


def test_room_settings_toggle_is_persisted(tmp_path):
    client = _create_client(tmp_path)
    room = client.post("/rooms", json={"mode": "Snake"}).json()
    room_code = room["room_code"]
    player_id = room["player_id"]

    update = client.patch(
        f"/rooms/{room_code}/settings",
        json={"player_id": player_id, "show_picker_stats": False},
    )
    assert update.status_code == 200
    assert update.json()["view"]["state"]["show_picker_stats"] is False
