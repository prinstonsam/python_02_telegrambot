import pytest


@pytest.mark.asyncio
async def test_register_login_me_flow(client):
    r = await client.post(
        "/auth/register",
        json={"email": "ivanov@email.com", "password": "qwerty1"},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["email"] == "ivanov@email.com"
    assert data["role"] == "user"
    assert "id" in data
    assert "password_hash" not in data

    r = await client.post(
        "/auth/login",
        data={"username": "ivanov@email.com", "password": "qwerty1"},
    )
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    assert token

    r = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["email"] == "ivanov@email.com"


@pytest.mark.asyncio
async def test_register_duplicate_returns_409(client):
    payload = {"email": "petrov@email.com", "password": "qwerty1"}
    r1 = await client.post("/auth/register", json=payload)
    assert r1.status_code == 201
    r2 = await client.post("/auth/register", json=payload)
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401(client):
    await client.post(
        "/auth/register",
        json={"email": "sidorov@email.com", "password": "qwerty1"},
    )
    r = await client.post(
        "/auth/login",
        data={"username": "sidorov@email.com", "password": "WRONG"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_without_token_returns_401(client):
    r = await client.get("/auth/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_with_invalid_token_returns_401(client):
    r = await client.get(
        "/auth/me", headers={"Authorization": "Bearer not.a.real.jwt"}
    )
    assert r.status_code == 401
