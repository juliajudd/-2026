import pytest
import time
import uuid
import json

from fastapi.testclient import TestClient
import sortirovka as server


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        server, "file_polzovatelej",
        str(tmp_path / "users.json")
    )

    monkeypatch.setattr(
        server, "file_massivov",
        str(tmp_path / "arrays.json")
    )

    monkeypatch.setattr(
        server, "file_istorii",
        str(tmp_path / "history.json")
    )

    monkeypatch.setattr(
        server, "ispolzovannye_nonce", {}
    )

    with TestClient(server.app) as client:
        yield client


@pytest.fixture
def api_key(client):
    data = {
        "username": "arraytester",
        "password": "Test12345"
    }

    response = client.post(
        "/api/auth/register", json=data
    )
    assert response.status_code == 201

    response = client.post(
        "/api/auth/login", json=data
    )
    assert response.status_code == 200

    return response.json()["api_key"]



def api_request(client, api_key, method, path, data=None):
    body = "" if data is None else json.dumps(
        data, ensure_ascii=False, separators=(",", ":")
    )

    route, _, query = path.partition("?")

    timestamp = str(int(time.time() * 1000))
    nonce = str(uuid.uuid4())

    signature = server.podpis(
        method, route, query, body,
        timestamp, nonce, api_key
    )

    headers = {
        "Authorization": "Bearer " + signature,
        "X-Timestamp": timestamp,
        "X-Nonce": nonce,
        "Content-Type": "application/json"
    }

    return client.request(
        method, path,
        content=body,
        headers=headers
    )


def create_array(client, api_key):
    response = api_request(
        client, api_key, "POST",
        "/api/arrays",
        {"values": [4, 1, 3]}
    )

    assert response.status_code == 201
    return response.json()["id"]



def test_registration(client):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "autotester",
            "password": "Test12345"
        }
    )

    assert response.status_code == 201
    assert response.json()["username"] == "autotester"


def test_duplicate_registration(client):
    data = {
        "username": "autotester",
        "password": "Test12345"
    }

    client.post("/api/auth/register", json=data)
    response = client.post("/api/auth/register", json=data)

    assert response.status_code == 409



def test_empty_username(client):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "",
            "password": "Test12345"
        }
    )

    assert response.status_code == 400


def test_short_password(client):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "autotester",
            "password": "12"
        }
    )

    assert response.status_code == 400



def test_login(client):
    data = {
        "username": "autotester",
        "password": "Test12345"
    }

    client.post("/api/auth/register", json=data)
    response = client.post("/api/auth/login", json=data)

    assert response.status_code == 200
    assert response.json()["api_key"]


def test_wrong_password(client):
    client.post(
        "/api/auth/register",
        json={
            "username": "autotester",
            "password": "Test12345"
        }
    )

    response = client.post(
        "/api/auth/login",
        json={
            "username": "autotester",
            "password": "Wrong123"
        }
    )

    assert response.status_code == 401



def test_missing_password(client):
    response = client.post(
        "/api/auth/login",
        json={"username": "autotester"}
    )

    assert response.status_code == 422



def test_create_array(client, api_key):
    response = api_request(
        client, api_key, "POST",
        "/api/arrays",
        {"values": [4, 1, 3]}
    )

    assert response.status_code == 201
    assert response.json()["values"] == [4, 1, 3]
    assert response.json()["sorted"] is None



def test_empty_array(client, api_key):
    response = api_request(
        client, api_key, "POST",
        "/api/arrays",
        {"values": []}
    )

    assert response.status_code == 400



def test_invalid_array(client, api_key):
    response = api_request(
        client, api_key, "POST",
        "/api/arrays",
        {"values": ["abc"]}
    )

    assert response.status_code == 422



def test_generate_array(client, api_key):
    response = api_request(
        client, api_key, "POST",
        "/api/arrays/generate",
        {
            "size": 5,
            "min_value": -2,
            "max_value": 2
        }
    )

    assert response.status_code == 201

    values = response.json()["values"]

    assert len(values) == 5
    assert all(-2 <= x <= 2 for x in values)



def test_generate_invalid_size(client, api_key):
    response = api_request(
        client, api_key, "POST",
        "/api/arrays/generate",
        {"size": 0}
    )

    assert response.status_code == 400



def test_get_array(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "GET",
        f"/api/arrays/{array_id}"
    )

    assert response.status_code == 200
    assert response.json()["values"] == [4, 1, 3]



def test_array_not_found(client, api_key):
    response = api_request(
        client, api_key, "GET",
        "/api/arrays/99999"
    )

    assert response.status_code == 404



def test_array_range(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "GET",
        f"/api/arrays/{array_id}/range?start=0&end=1"
    )

    assert response.status_code == 200
    assert response.json()["values"] == [4, 1]



def test_invalid_range(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "GET",
        f"/api/arrays/{array_id}/range?start=-1&end=2"
    )

    assert response.status_code == 400



def test_modify_array(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "PATCH",
        f"/api/arrays/{array_id}",
        {
            "values": [9],
            "position": "end"
        }
    )

    assert response.status_code == 200
    assert response.json()["values"] == [4, 1, 3, 9]



def test_sort_array(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "POST",
        f"/api/arrays/{array_id}/sort"
    )

    assert response.status_code == 200
    assert response.json()["source"] == [4, 1, 3]
    assert response.json()["sorted"] == [1, 3, 4]

    assert response.json()["steps"] == [
        [4, 1, 3],
        [4, 1, 3],
        [3, 1, 4],
        [1, 3, 4]
    ]


def test_delete_array(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "DELETE",
        f"/api/arrays/{array_id}"
    )

    assert response.status_code == 204

    response = api_request(
        client, api_key, "GET",
        f"/api/arrays/{array_id}"
    )

    assert response.status_code == 404


def test_get_history(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "POST",
        f"/api/arrays/{array_id}/sort"
    )

    assert response.status_code == 200

    response = api_request(
        client, api_key, "GET",
        "/api/history"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2

    assert data["history"][0]["dejstvie"] == "sozdanie"

    assert data["history"][1]["dejstvie"] == "sortirovka"

    assert data["history"][1]["output"] == [1, 3, 4]



def test_empty_history(client, api_key):
    response = api_request(
        client, api_key, "GET",
        "/api/history"
    )

    assert response.status_code == 200
    assert response.json()["history"] == []
    assert response.json()["total"] == 0


def test_delete_history(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "DELETE",
        "/api/history"
    )

    assert response.status_code == 204

    response = api_request(
        client, api_key, "GET",
        "/api/history"
    )

    assert response.status_code == 200
    assert response.json()["history"] == []
    assert response.json()["total"] == 0

    response = api_request(
        client, api_key, "GET",
        f"/api/arrays/{array_id}"
    )

    assert response.status_code == 200
    assert response.json()["values"] == [4, 1, 3]

def test_missing_authorization(client):
    response = client.get("/api/history")

    assert response.status_code == 401



def test_change_password(client, api_key):
    response = api_request(
        client, api_key, "PATCH",
        "/api/auth/password",
        {
            "old_password": "Test12345",
            "new_password": "NewTest678"
        }
    )

    assert response.status_code == 200

    response = client.post(
        "/api/auth/login",
        json={
            "username": "arraytester",
            "password": "NewTest678"
        }
    )

    assert response.status_code == 200



def test_change_wrong_password(client, api_key):
    response = api_request(
        client, api_key, "PATCH",
        "/api/auth/password",
        {
            "old_password": "Wrong123",
            "new_password": "NewTest678"
        }
    )

    assert response.status_code == 400


def test_access_isolation(client, api_key):
    array_id = create_array(client, api_key)

    data = {
        "username": "secondtester",
        "password": "Test67890"
    }

    response = client.post(
        "/api/auth/register", json=data
    )

    assert response.status_code == 201

    response = client.post(
        "/api/auth/login", json=data
    )

    assert response.status_code == 200

    second_key = response.json()["api_key"]

    response = api_request(
        client, second_key, "GET",
        f"/api/arrays/{array_id}"
    )

    assert response.status_code == 404

    response = api_request(
        client, api_key, "GET",
        f"/api/arrays/{array_id}"
    )

    assert response.status_code == 200


def test_user_saved(client, api_key):
    with open(
        server.file_polzovatelej,
        "r",
        encoding="utf-8"
    ) as file:
        users = json.load(file)

    assert len(users) == 1
    assert users[0]["username"] == "arraytester"



def test_array_saved(client, api_key):
    array_id = create_array(client, api_key)

    with open(
        server.file_massivov,
        "r",
        encoding="utf-8"
    ) as file:
        arrays = json.load(file)

    assert arrays[0]["id"] == array_id
    assert arrays[0]["values"] == [4, 1, 3]



def test_sorted_array_saved(client, api_key):
    array_id = create_array(client, api_key)

    response = api_request(
        client, api_key, "POST",
        f"/api/arrays/{array_id}/sort"
    )

    assert response.status_code == 200

    with open(
        server.file_massivov,
        "r",
        encoding="utf-8"
    ) as file:
        arrays = json.load(file)

    assert arrays[0]["values"] == [4, 1, 3]
    assert arrays[0]["sorted"] == [1, 3, 4]



def test_history_saved(client, api_key):
    create_array(client, api_key)

    with open(
        server.file_istorii,
        "r",
        encoding="utf-8"
    ) as file:
        history = json.load(file)

    assert len(history) == 1
    assert history[0]["dejstvie"] == "sozdanie"
    assert history[0]["input"] == [4, 1, 3]