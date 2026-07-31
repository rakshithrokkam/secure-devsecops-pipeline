from app.app import create_app


def test_homepage(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Secure CI/CD Pipeline Demo" in response.data


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_login_with_seeded_user(client):
    response = client.post("/login", data={"username": "demo", "password": "demo-password"})
    assert b"Login successful" in response.data


def test_search_returns_user(client):
    response = client.get("/search?q=demo")
    assert response.status_code == 200
    assert b"demo" in response.data
