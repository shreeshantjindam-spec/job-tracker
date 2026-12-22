import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # use a temporary database
    import main
    importlib.reload(main)
    return TestClient(main.app)


def login(client, name):
    user = {"username": name, "password": "practice1234"}
    client.post("/register", json=user)
    token = client.post("/login", json=user).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_login_required(client):
    assert client.get("/applications").status_code in (401, 403)


def test_users_cannot_touch_each_others_data(client):
    alice = login(client, "alice")
    bob = login(client, "bob")
    job = {"company": "Acme", "role": "Intern"}
    app_id = client.post("/applications", json=job, headers=alice).json()["id"]

    assert client.get("/applications", headers=bob).json() == []
    change = {"status": "rejected"}
    assert client.patch(f"/applications/{app_id}", json=change, headers=bob).status_code == 404
    assert client.delete(f"/applications/{app_id}", headers=bob).status_code == 404
    assert len(client.get("/applications", headers=alice).json()) == 1