import pytest
import time
import uuid
import json

from fastapi.testclient import TestClient
import sortirovka as server


@pytest.fixture
def klient(tmp_path, monkeypatch):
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

    with TestClient(server.app) as klient:
        yield klient


@pytest.fixture
def kluch(klient):
    dan = {
        "username": "arraytester",
        "password": "Test12345"
    }

    otvet = klient.post(
        "/api/auth/register", json=dan
    )
    assert otvet.status_code == 201

    otvet = klient.post(
        "/api/auth/login", json=dan
    )
    assert otvet.status_code == 200

    return otvet.json()["api_key"]


def zapros(klient, kluch, metod, put, dan=None):
    telo = ""
    if dan is not None:
        telo = json.dumps(dan, ensure_ascii=False, separators=(",", ":"))

    marshrut, _, parametry = put.partition("?")

    vremya = str(int(time.time() * 1000))
    nonce = str(uuid.uuid4())

    podpis = server.podpis(
        metod, marshrut, parametry, telo,
        vremya, nonce, kluch
    )

    zag = {
        "Authorization": "Bearer " + podpis,
        "X-Timestamp": vremya,
        "X-Nonce": nonce,
        "Content-Type": "application/json"
    }

    return klient.request(
        metod, put,
        content=telo,
        headers=zag
    )


def sozd_mas(klient, kluch):
    otvet = zapros(
        klient, kluch, "POST",
        "/api/arrays",
        {"values": [4, 1, 3]}
    )

    assert otvet.status_code == 201
    return otvet.json()["id"]


def test_reg(klient):
    otvet = klient.post(
        "/api/auth/register",
        json={
            "username": "autotester",
            "password": "Test12345"
        }
    )

    assert otvet.status_code == 201
    assert otvet.json()["username"] == "autotester"


def test_povt_reg(klient):
    dan = {
        "username": "autotester",
        "password": "Test12345"
    }

    klient.post("/api/auth/register", json=dan)
    otvet = klient.post("/api/auth/register", json=dan)

    assert otvet.status_code == 409


def test_pust_log(klient):
    otvet = klient.post(
        "/api/auth/register",
        json={
            "username": "",
            "password": "Test12345"
        }
    )

    assert otvet.status_code == 400


def test_kor_par(klient):
    otvet = klient.post(
        "/api/auth/register",
        json={
            "username": "autotester",
            "password": "12"
        }
    )

    assert otvet.status_code == 400


def test_vhod(klient):
    dan = {
        "username": "autotester",
        "password": "Test12345"
    }

    klient.post("/api/auth/register", json=dan)
    otvet = klient.post("/api/auth/login", json=dan)

    assert otvet.status_code == 200
    assert otvet.json()["api_key"]


def test_never_par(klient):
    klient.post(
        "/api/auth/register",
        json={
            "username": "autotester",
            "password": "Test12345"
        }
    )

    otvet = klient.post(
        "/api/auth/login",
        json={
            "username": "autotester",
            "password": "Wrong123"
        }
    )

    assert otvet.status_code == 401


def test_net_par(klient):
    otvet = klient.post(
        "/api/auth/login",
        json={"username": "autotester"}
    )

    assert otvet.status_code == 422


def test_sozd_mas(klient, kluch):
    otvet = zapros(
        klient, kluch, "POST",
        "/api/arrays",
        {"values": [4, 1, 3]}
    )

    assert otvet.status_code == 201
    assert otvet.json()["values"] == [4, 1, 3]
    assert otvet.json()["sorted"] is None


def test_pust_mas(klient, kluch):
    otvet = zapros(
        klient, kluch, "POST",
        "/api/arrays",
        {"values": []}
    )

    assert otvet.status_code == 400


def test_never_mas(klient, kluch):
    otvet = zapros(
        klient, kluch, "POST",
        "/api/arrays",
        {"values": ["abc"]}
    )

    assert otvet.status_code == 422


def test_gen_mas(klient, kluch):
    otvet = zapros(
        klient, kluch, "POST",
        "/api/arrays/generate",
        {
            "size": 5,
            "min_value": -2,
            "max_value": 2
        }
    )

    assert otvet.status_code == 201

    znach = otvet.json()["values"]

    assert len(znach) == 5
    for chislo in znach:
        assert -2 <= chislo <= 2


def test_never_razm(klient, kluch):
    otvet = zapros(
        klient, kluch, "POST",
        "/api/arrays/generate",
        {"size": 0}
    )

    assert otvet.status_code == 400


def test_pol_mas(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "GET",
        f"/api/arrays/{id_mas}"
    )

    assert otvet.status_code == 200
    assert otvet.json()["values"] == [4, 1, 3]


def test_net_mas(klient, kluch):
    otvet = zapros(
        klient, kluch, "GET",
        "/api/arrays/99999"
    )

    assert otvet.status_code == 404


def test_diap(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "GET",
        f"/api/arrays/{id_mas}/range?start=0&end=1"
    )

    assert otvet.status_code == 200
    assert otvet.json()["values"] == [4, 1]


def test_never_diap(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "GET",
        f"/api/arrays/{id_mas}/range?start=-1&end=2"
    )

    assert otvet.status_code == 400


def test_izm_mas(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "PATCH",
        f"/api/arrays/{id_mas}",
        {
            "values": [9],
            "position": "end"
        }
    )

    assert otvet.status_code == 200
    assert otvet.json()["values"] == [4, 1, 3, 9]


def test_sort_mas(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "POST",
        f"/api/arrays/{id_mas}/sort"
    )

    assert otvet.status_code == 200
    assert otvet.json()["source"] == [4, 1, 3]
    assert otvet.json()["sorted"] == [1, 3, 4]

    assert otvet.json()["steps"] == [
        [4, 1, 3],
        [4, 1, 3],
        [3, 1, 4],
        [1, 3, 4]
    ]


def test_udal_mas(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "DELETE",
        f"/api/arrays/{id_mas}"
    )

    assert otvet.status_code == 204

    otvet = zapros(
        klient, kluch, "GET",
        f"/api/arrays/{id_mas}"
    )

    assert otvet.status_code == 404


def test_pol_ist(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "POST",
        f"/api/arrays/{id_mas}/sort"
    )

    assert otvet.status_code == 200

    otvet = zapros(
        klient, kluch, "GET",
        "/api/history"
    )

    assert otvet.status_code == 200

    dan = otvet.json()

    assert dan["total"] == 2

    assert dan["history"][0]["dejstvie"] == "sozdanie"

    assert dan["history"][1]["dejstvie"] == "sortirovka"

    assert dan["history"][1]["output"] == [1, 3, 4]


def test_pust_ist(klient, kluch):
    otvet = zapros(
        klient, kluch, "GET",
        "/api/history"
    )

    assert otvet.status_code == 200
    assert otvet.json()["history"] == []
    assert otvet.json()["total"] == 0


def test_och_ist(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "DELETE",
        "/api/history"
    )

    assert otvet.status_code == 204

    otvet = zapros(
        klient, kluch, "GET",
        "/api/history"
    )

    assert otvet.status_code == 200
    assert otvet.json()["history"] == []
    assert otvet.json()["total"] == 0

    otvet = zapros(
        klient, kluch, "GET",
        f"/api/arrays/{id_mas}"
    )

    assert otvet.status_code == 200
    assert otvet.json()["values"] == [4, 1, 3]

def test_net_avt(klient):
    otvet = klient.get("/api/history")

    assert otvet.status_code == 401


def test_smena_par(klient, kluch):
    otvet = zapros(
        klient, kluch, "PATCH",
        "/api/auth/password",
        {
            "old_password": "Test12345",
            "new_password": "NewTest678"
        }
    )

    assert otvet.status_code == 200

    otvet = klient.post(
        "/api/auth/login",
        json={
            "username": "arraytester",
            "password": "NewTest678"
        }
    )

    assert otvet.status_code == 200


def test_smena_never_par(klient, kluch):
    otvet = zapros(
        klient, kluch, "PATCH",
        "/api/auth/password",
        {
            "old_password": "Wrong123",
            "new_password": "NewTest678"
        }
    )

    assert otvet.status_code == 400


def test_dostup(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    dan = {
        "username": "secondtester",
        "password": "Test67890"
    }

    otvet = klient.post(
        "/api/auth/register", json=dan
    )

    assert otvet.status_code == 201

    otvet = klient.post(
        "/api/auth/login", json=dan
    )

    assert otvet.status_code == 200

    kluch2 = otvet.json()["api_key"]

    otvet = zapros(
        klient, kluch2, "GET",
        f"/api/arrays/{id_mas}"
    )

    assert otvet.status_code == 404

    otvet = zapros(
        klient, kluch, "GET",
        f"/api/arrays/{id_mas}"
    )

    assert otvet.status_code == 200


def test_sohr_polz(klient, kluch):
    with open(
        server.file_polzovatelej,
        "r",
        encoding="utf-8"
    ) as fajl:
        polzovateli = json.load(fajl)

    assert len(polzovateli) == 1
    assert polzovateli[0]["username"] == "arraytester"


def test_sohr_mas(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    with open(
        server.file_massivov,
        "r",
        encoding="utf-8"
    ) as fajl:
        massivy = json.load(fajl)

    assert massivy[0]["id"] == id_mas
    assert massivy[0]["values"] == [4, 1, 3]


def test_sohr_sort(klient, kluch):
    id_mas = sozd_mas(klient, kluch)

    otvet = zapros(
        klient, kluch, "POST",
        f"/api/arrays/{id_mas}/sort"
    )

    assert otvet.status_code == 200

    with open(
        server.file_massivov,
        "r",
        encoding="utf-8"
    ) as fajl:
        massivy = json.load(fajl)

    assert massivy[0]["values"] == [4, 1, 3]
    assert massivy[0]["sorted"] == [1, 3, 4]


def test_sohr_ist(klient, kluch):
    sozd_mas(klient, kluch)

    with open(
        server.file_istorii,
        "r",
        encoding="utf-8"
    ) as fajl:
        istoriya = json.load(fajl)

    assert len(istoriya) == 1
    assert istoriya[0]["dejstvie"] == "sozdanie"
    assert istoriya[0]["input"] == [4, 1, 3]