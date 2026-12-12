import json
from pathlib import Path

from conftest import room

SAMPLE_EVENTS = Path(__file__).resolve().parents[2] / "events.jsonl"  # the sample from the brief


def test_sample_updates_from_the_brief(client):
    events = [json.loads(line) for line in SAMPLE_EVENTS.read_text().splitlines() if line.strip()]

    response = client.post("/api/booking-events", json=events)

    assert response.status_code == 200
    assert [r["outcome"] for r in response.json()] == ["applied", "duplicate", "applied", "stale"]
    room_101 = room(client, "101")
    assert room_101["status"] == "dirty"
    assert len([t for t in room_101["tasks"] if t["kind"] == "cleaning"]) == 1
    assert room(client, "102")["status"] == "occupied"


def test_late_checkout_after_staff_checkout_adds_no_second_task(client):
    client.post("/api/rooms/101/check-out")

    client.post(
        "/api/booking-events",
        json={"event_id": "late", "type": "checkout", "room": "101", "occurred_at": "2020-01-01T10:00:00Z"},
    )

    assert len(room(client, "101")["tasks"]) == 1


def test_update_for_an_unknown_room_is_rejected(client):
    response = client.post(
        "/api/booking-events",
        json={"event_id": "x", "type": "checkout", "room": "999", "occurred_at": "2027-01-10T10:00:00Z"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Room 999 doesn't exist."
