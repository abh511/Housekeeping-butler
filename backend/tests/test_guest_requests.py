from app.ai import ParsedItem, ParsedRequest
from conftest import room

TOWELS = "Can I have extra towels, and please skip cleaning today. Room 101"


def answer(room=None, items=(), unclear=False, reason=None):
    return ParsedRequest(room=room, items=[ParsedItem(kind=k, text=t) for k, t in items], unclear=unclear, reason=reason)


def review_queue(client):
    return client.get("/api/guest-requests", params={"status": "needs_review"}).json()


def test_message_becomes_a_task_and_a_note_on_the_room(client, parser):
    parser.answer = answer("101", [("task", "Bring extra towels"), ("note", "Skip cleaning today")])

    response = client.post("/api/guest-requests", json={"message": TOWELS})

    assert response.status_code == 201
    assert response.json()["status"] == "processed"
    room_101 = room(client, "101")
    assert [t["description"] for t in room_101["tasks"]] == ["Bring extra towels"]
    assert [n["text"] for n in room_101["notes"]] == ["Skip cleaning today"]


def test_ai_failure_sends_the_request_to_review(client, parser):
    parser.error = "timeout"

    response = client.post("/api/guest-requests", json={"message": TOWELS})

    assert response.json()["status"] == "needs_review"
    assert [r["message"] for r in review_queue(client)] == [TOWELS]
    assert room(client, "101")["tasks"] == []


def test_a_room_the_message_doesnt_mention_is_not_trusted(client, parser):
    parser.answer = answer("101", [("task", "Bring extra towels")])

    response = client.post("/api/guest-requests", json={"message": "Extra towels please"})

    assert response.json()["status"] == "needs_review"
    assert "doesn't mention it" in response.json()["review_reason"]


def test_unclear_request_goes_to_review_with_the_ai_reason(client, parser):
    parser.answer = answer("101", unclear=True, reason="The guest only says thanks.")

    response = client.post("/api/guest-requests", json={"message": "Thanks so much! Room 101"})

    assert response.json()["status"] == "needs_review"
    assert response.json()["review_reason"] == "The guest only says thanks."


def test_staff_can_turn_a_reviewed_request_into_a_task(client, parser):
    parser.error = "timeout"
    request_id = client.post("/api/guest-requests", json={"message": "Towels pls"}).json()["id"]

    response = client.post(
        f"/api/guest-requests/{request_id}/resolve",
        json={"action": "task", "room_number": "102", "text": "Bring towels"},
    )

    assert response.json()["status"] == "resolved"
    assert [t["description"] for t in room(client, "102")["tasks"]] == ["Bring towels"]
    assert review_queue(client) == []


def test_a_room_with_no_guest_is_not_trusted(client, parser):
    parser.answer = answer("104", [("task", "Bring extra towels")])

    response = client.post("/api/guest-requests", json={"message": "Towels for room 104 please"})

    assert response.json()["status"] == "needs_review"
    assert response.json()["review_reason"] == "The message mentions room 104, but no guest is staying there."


def test_local_room_request_creates_independent_tasks_and_note(client):
    from app.ai import RequestParser, get_parser
    from app.main import app

    app.dependency_overrides[get_parser] = lambda: RequestParser()
    message = "Room 102: i need fe towels and menu for dinner, and please skip cleaning today."
    result = client.post("/api/guest-requests", json={"message": message}).json()
    assert result["status"] == "processed"
    towels, menu = result["tasks"]
    assert [towels["description"], menu["description"]] == ["Bring towels", "Deliver a dinner menu"]
    assert client.post(f"/api/tasks/{towels['id']}/complete").status_code == 200
    updated = room(client, "102")
    assert [t["id"] for t in updated["tasks"]] == [menu["id"]]
    assert [n["text"] for n in updated["notes"]] == ["Skip cleaning today"]


def test_offline_parser_reviews_the_whole_message_if_any_clause_is_unknown(client):
    from app.ai import RequestParser, get_parser
    from app.main import app

    app.dependency_overrides[get_parser] = lambda: RequestParser()
    result = client.post("/api/guest-requests", json={"room_number": "102", "message": "Towels and fix the shower"}).json()
    assert result["status"] == "needs_review"
    assert room(client, "102")["tasks"] == []


def test_a_message_naming_two_rooms_goes_to_review(client, parser):
    parser.answer = answer("101", [("task", "Bring extra towels")])

    response = client.post("/api/guest-requests", json={"message": "Towels for room 101 or 102?"})

    assert response.json()["status"] == "needs_review"
    assert response.json()["review_reason"] == "The message mentions more than one room (101, 102)."
