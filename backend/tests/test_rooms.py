from conftest import room


def test_starts_with_ten_rooms_including_101_to_103(client):
    numbers = [r["number"] for r in client.get("/api/rooms").json()]
    assert len(numbers) == 10
    assert {"101", "102", "103"} <= set(numbers)


def test_checkout_makes_room_dirty_with_a_cleaning_task(client):
    response = client.post("/api/rooms/101/check-out")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "dirty"
    assert data["guest_name"] is None
    assert [t["kind"] for t in data["tasks"]] == ["cleaning"]


def test_completing_the_cleaning_task_makes_room_ready(client):
    task = client.post("/api/rooms/101/check-out").json()["tasks"][0]

    response = client.post(f"/api/tasks/{task['id']}/complete")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["tasks"] == []


def test_only_occupied_rooms_can_be_checked_out(client):
    response = client.post("/api/rooms/104/check-out")  # 104 starts ready

    assert response.status_code == 409
    assert response.json()["detail"] == "Room 104 is ready. Only occupied rooms can be checked out."


def test_assigning_an_unknown_cleaner_is_rejected(client):
    task = room(client, "103")["tasks"][0]

    response = client.patch(f"/api/tasks/{task['id']}", json={"assignee": "Nobody"})

    assert response.status_code == 422
    assert "isn't one of our cleaners" in response.json()["detail"]


def test_rooms_with_a_guest_arriving_today_come_first(client):
    rooms = client.get("/api/rooms").json()
    arriving = [r["number"] for r in rooms if r["arriving_today"]]

    assert arriving == ["103", "104", "204"]
    assert [r["number"] for r in rooms[:3]] == arriving
