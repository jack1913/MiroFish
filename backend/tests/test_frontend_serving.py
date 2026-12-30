import pytest

from app import create_app
from app.config import Config


def client_for(monkeypatch, dist):
    monkeypatch.setattr(Config, "FRONTEND_DIST", str(dist))
    return create_app().test_client()


@pytest.fixture
def client(monkeypatch, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<title>app</title>")
    (dist / "assets" / "app.js").write_text("run()")
    (tmp_path / "secret.txt").write_text("secret")
    return client_for(monkeypatch, dist)


def test_serves_pages_assets_and_client_routes(client):
    assert b"app" in client.get("/").data
    assert client.get("/assets/app.js").data == b"run()"
    # Reloading a page the frontend router owns.
    assert b"app" in client.get("/simulation/sim_123/start").data


def test_unknown_api_path_is_not_the_app(client):
    assert client.get("/api/unknown").status_code == 404
    assert client.get("/health").get_json()["status"] == "ok"


def test_files_outside_the_build_are_not_served(client):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"):
        assert b"secret" not in client.get(path).data


def test_without_a_build_only_the_api_is_served(monkeypatch, tmp_path):
    client = client_for(monkeypatch, tmp_path / "missing")

    assert client.get("/").status_code == 404
    assert client.get("/health").status_code == 200


@pytest.mark.parametrize("path", ["/api/simulation/list", "/api/simulation/sim_1/export"])
def test_other_websites_cannot_read_the_api(client, path):
    response = client.get(path, headers={"Origin": "https://example.com"})

    assert "Access-Control-Allow-Origin" not in response.headers


def test_a_separately_hosted_frontend_can_be_allowed(monkeypatch, tmp_path):
    monkeypatch.setattr(Config, "CORS_ORIGINS", ["https://app.example.com"])
    client = client_for(monkeypatch, tmp_path)

    def allowed(origin):
        headers = client.get("/api/simulation/list", headers={"Origin": origin}).headers
        return headers.get("Access-Control-Allow-Origin")

    assert allowed("https://app.example.com") == "https://app.example.com"
    assert allowed("https://example.com") is None
