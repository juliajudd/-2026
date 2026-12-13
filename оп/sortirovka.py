from typing import List, Optional
from datetime import datetime
import hashlib
import hmac
import time
from threading import Lock
import secrets
import random
import json
import os
import re
from fastapi import FastAPI, HTTPException, Response, Header, Request, Depends
from pydantic import BaseModel

app = FastAPI(title="Пирамидальная сортировка")
file_polzovatelej = "users.json"
file_massivov = "arrays.json"
file_istorii = "history.json"

def zagruzka(filename):
    if not os.path.exists(filename):
        return []
    with open(filename, "r", encoding="utf-8") as f:
        return json.load(f)


def sohr(filename, data):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def new_id(spisok):
    maks = 0
    for element in spisok:
        if element["id"] > maks:
            maks = element["id"]
    return maks + 1


def hesh(tekst):
    return hashlib.sha256(tekst.encode()).hexdigest()

def podpis(method, path, query, body, vremya, nonce, api_key):
    params = [method.upper(), path, query, body, vremya, nonce]
    stroka = json.dumps(params, ensure_ascii=False, separators=(",", ":"))
    return hashlib.md5((stroka + api_key).encode("utf-8")).hexdigest()


ispolzovannye_nonce = {}
nonce_lock = Lock()


async def prov_token(request: Request, authorization: Optional[str] = Header(None),
                     vremya: Optional[str] = Header(None, alias="X-Timestamp"),
                     nonce: Optional[str] = Header(None, alias="X-Nonce")):
    if not authorization or not authorization.startswith("Bearer ") or not vremya or not nonce:
        raise HTTPException(status_code=401, detail="Нет подписи, времени или nonce")
    token = authorization[7:]
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        raise HTTPException(status_code=401, detail="Некорректная подпись")
    try:
        ts = int(vremya) / 1000
    except (ValueError, OverflowError):
        raise HTTPException(status_code=401, detail="Некорректное время")
    now = time.time()
    if abs(now - ts) > 300 or len(nonce) > 128:
        raise HTTPException(status_code=401, detail="Запрос просрочен или некорректен")
    try:
        body = (await request.body()).decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Тело запроса должно быть в UTF-8")
    for polzovatel in zagruzka(file_polzovatelej):
        api_key = polzovatel.get("api_key")
        if not api_key:
            continue
        expected = podpis(request.method, request.url.path, request.url.query,
                          body, vremya, nonce, api_key)
        if hmac.compare_digest(expected, token):
            with nonce_lock:
                for key, expires in list(ispolzovannye_nonce.items()):
                    if expires < now:
                        del ispolzovannye_nonce[key]
                key = (polzovatel["id"], nonce)
                if key in ispolzovannye_nonce:
                    raise HTTPException(status_code=401, detail="Повторный запрос")
                ispolzovannye_nonce[key] = ts + 300
            return polzovatel
    raise HTTPException(status_code=401, detail="Подпись недействительна")


def zapis_v_history(user_id, dejstvie, vhod, vyhod):
    istoriya = zagruzka(file_istorii)
    istoriya.append({
        "id": new_id(istoriya),
        "user_id": user_id,
        "dejstvie": dejstvie,
        "input": vhod,
        "output": vyhod,
        "vremya": datetime.now().isoformat()
    })
    sohr(file_istorii, istoriya)


def find_massiv(array_id, user_id):
    massivy = zagruzka(file_massivov)
    for massiv in massivy:
        if massiv["id"] == array_id and massiv["user_id"] == user_id:
            return massivy, massiv
    raise HTTPException(status_code=404, detail="Массив не найден")

class dannyereg(BaseModel):
    username: str
    password: str


class dannyevhoda(BaseModel):
    username: str
    password: str


class newparol(BaseModel):
    old_password: str
    new_password: str


class sozdanmassiv(BaseModel):
    values: List[int]


class izmenemassiv(BaseModel):
    values: List[int]
    position: str = "end"
    index: Optional[int] = None


class genmassiv(BaseModel):
    size: int
    min_value: int = 0
    max_value: int = 100

def prosej(a, koren, razmer):
    while True:
        naibolshij = koren
        levyj = 2 * koren + 1
        pravyj = 2 * koren + 2

        if levyj < razmer and a[levyj] > a[naibolshij]:
            naibolshij = levyj
        if pravyj < razmer and a[pravyj] > a[naibolshij]:
            naibolshij = pravyj

        if naibolshij == koren:
            break

        a[koren], a[naibolshij] = a[naibolshij], a[koren]
        koren = naibolshij


def piramid_sort(znacheniya):
    a = list(znacheniya)
    n = len(a)
    shagi = [list(a)]

    i = n // 2 - 1
    while i >= 0:
        prosej(a, i, n)
        i -= 1

    shagi.append(list(a))

    konec = n - 1
    while konec > 0:
        a[0], a[konec] = a[konec], a[0]
        prosej(a, 0, konec)
        shagi.append(list(a))
        konec -= 1

    return a, shagi


@app.post("/api/auth/register", status_code=201)
def reg(data: dannyereg):
    if not data.username.strip():
        raise HTTPException(status_code=400, detail="Логин не должен быть пустым")
    if len(data.password) < 4:
        raise HTTPException(status_code=400, detail="Пароль должен быть не короче 4 символов")

    polzovateli = zagruzka(file_polzovatelej)
    for polzovatel in polzovateli:
        if polzovatel["username"] == data.username:
            raise HTTPException(status_code=409, detail="Пользователь уже существует")

    novyj_polzovatel = {
        "id": new_id(polzovateli),
        "username": data.username,
        "password_hash": hesh(data.password),
        "api_key": None
    }
    polzovateli.append(novyj_polzovatel)
    sohr(file_polzovatelej, polzovateli)

    return {"id": novyj_polzovatel["id"], "username": novyj_polzovatel["username"],
            "message": "Регистрация прошла успешно"}


@app.post("/api/auth/login")
def vhod(data: dannyevhoda):
    polzovateli = zagruzka(file_polzovatelej)
    for polzovatel in polzovateli:
        if polzovatel["username"] == data.username and polzovatel["password_hash"] == hesh(data.password):
            api_key = secrets.token_hex(32)
            polzovatel["api_key"] = api_key
            polzovatel.pop("token_hash", None)
            sohr(file_polzovatelej, polzovateli)
            return {"message": "Успешная авторизация", "api_key": api_key, "signature_algorithm": "MD5"}

    raise HTTPException(status_code=401, detail="Неверный логин или пароль")


@app.patch("/api/auth/password")
def smena_parol(data: newparol, polzovatel: dict = Depends(prov_token)):
    tekushchij = polzovatel

    if tekushchij["password_hash"] != hesh(data.old_password):
        raise HTTPException(status_code=400, detail="Старый пароль неверный")
    if len(data.new_password) < 4:
        raise HTTPException(status_code=400, detail="Новый пароль должен быть не короче 4 символов")
    if data.old_password == data.new_password:
        raise HTTPException(status_code=400, detail="Новый пароль совпадает со старым")

    polzovateli = zagruzka(file_polzovatelej)
    for polzovatel in polzovateli:
        if polzovatel["id"] == tekushchij["id"]:
            polzovatel["password_hash"] = hesh(data.new_password)
            polzovatel["api_key"] = None
    sohr(file_polzovatelej, polzovateli)

    return {"message": "Пароль изменён, авторизуйтесь заново"}

@app.get("/api/history")
def get_history(polzovatel: dict = Depends(prov_token)):
    istoriya = zagruzka(file_istorii)
    istoriya_polzovatelya = [z for z in istoriya if z["user_id"] == polzovatel["id"]]
    return {"history": istoriya_polzovatelya, "total": len(istoriya_polzovatelya)}

@app.delete("/api/history", status_code=204)
def del_history(polzovatel: dict = Depends(prov_token)):
    istoriya = zagruzka(file_istorii)
    novaya_istoriya = [z for z in istoriya if z["user_id"] != polzovatel["id"]]
    sohr(file_istorii, novaya_istoriya)
    return Response(status_code=204)

@app.post("/api/arrays", status_code=201)
def new_massiv(data: sozdanmassiv, polzovatel: dict = Depends(prov_token)):
    if not data.values:
        raise HTTPException(status_code=400, detail="Массив не должен быть пустым")

    massivy = zagruzka(file_massivov)
    massiv = {"id": new_id(massivy), "user_id": polzovatel["id"], "values": data.values, "sorted": None}
    massivy.append(massiv)
    sohr(file_massivov, massivy)

    zapis_v_history(polzovatel["id"], "sozdanie", data.values, massiv["id"])
    return massiv


@app.post("/api/arrays/generate", status_code=201)
def gen_massiv(data: genmassiv, polzovatel: dict = Depends(prov_token)):
    if data.size < 1 or data.size > 1000:
        raise HTTPException(status_code=400, detail="Размер массива должен быть от 1 до 1000")
    if data.min_value > data.max_value:
        raise HTTPException(status_code=400, detail="min_value больше max_value")

    znacheniya = [random.randint(data.min_value, data.max_value) for _ in range(data.size)]

    massivy = zagruzka(file_massivov)
    massiv = {"id": new_id(massivy), "user_id": polzovatel["id"], "values": znacheniya, "sorted": None}
    massivy.append(massiv)
    sohr(file_massivov, massivy)

    zapis_v_history(polzovatel["id"], "generaciya", data.size, znacheniya)
    return massiv


@app.get("/api/arrays/{array_id}")
def get_massiv(array_id: int, polzovatel: dict = Depends(prov_token)):
    massivy, massiv = find_massiv(array_id, polzovatel["id"])
    return massiv


@app.get("/api/arrays/{array_id}/range")
def get_diapazon(array_id: int, start: int, end: int,
                 polzovatel: dict = Depends(prov_token)):
    massivy, massiv = find_massiv(array_id, polzovatel["id"])
    znacheniya = massiv["values"]

    if start < 0 or end >= len(znacheniya) or start > end:
        raise HTTPException(status_code=400, detail="Некорректный диапазон индексов")

    return {"id": array_id, "start": start, "end": end, "values": znacheniya[start:end + 1]}


@app.patch("/api/arrays/{array_id}")
def izmen_massiv(array_id: int, data: izmenemassiv, polzovatel: dict = Depends(prov_token)):
    massivy, massiv = find_massiv(array_id, polzovatel["id"])
    znacheniya = massiv["values"]

    if not data.values:
        raise HTTPException(status_code=400, detail="Нет элементов для добавления")

    if data.position == "start":
        massiv["values"] = data.values + znacheniya
    elif data.position == "end":
        massiv["values"] = znacheniya + data.values
    elif data.position == "after":
        if data.index is None or data.index < 0 or data.index >= len(znacheniya):
            raise HTTPException(status_code=400, detail="Некорректный индекс")
        poziciya = data.index + 1
        massiv["values"] = znacheniya[:poziciya] + data.values + znacheniya[poziciya:]
    else:
        raise HTTPException(status_code=400, detail="Некорректное значение position")

    massiv["sorted"] = None
    sohr(file_massivov, massivy)

    zapis_v_history(polzovatel["id"], "izmenenie", data.values, massiv["values"])
    return massiv


@app.delete("/api/arrays/{array_id}", status_code=204)
def del_massiv(array_id: int, polzovatel: dict = Depends(prov_token)):
    massivy, massiv = find_massiv(array_id, polzovatel["id"])
    massivy.remove(massiv)
    sohr(file_massivov, massivy)

    zapis_v_history(polzovatel["id"], "udalenie", array_id, None)
    return Response(status_code=204)


@app.post("/api/arrays/{array_id}/sort")
def sort_massiv(array_id: int, polzovatel: dict = Depends(prov_token)):
    massivy, massiv = find_massiv(array_id, polzovatel["id"])

    rezultat, shagi = piramid_sort(massiv["values"])
    massiv["sorted"] = rezultat
    sohr(file_massivov, massivy)

    zapis_v_history(polzovatel["id"], "sortirovka", massiv["values"], rezultat)
    return {"id": array_id, "source": massiv["values"], "sorted": rezultat, "steps": shagi}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
