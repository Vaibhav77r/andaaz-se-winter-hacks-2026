"""The EC2 variant only accepts the localhost tunnel and expected browser origins."""


def test_tunnel(isolated_app_env, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.config import get_settings

    _, settings, _ = isolated_app_env
    monkeypatch.setattr(settings, "ec2_hosted", True)
    monkeypatch.setattr(
        settings, "cors_origins", "http://127.0.0.1:8080,http://localhost:8080"
    )
    assert get_settings().ec2_hosted
    with TestClient(create_app(), base_url="http://127.0.0.1:8080") as client:
        assert client.get("/api/health").json()["ec2_hosted"] is True
        assert (
            client.get("/api/health", headers={"Host": "untrusted.invalid"}).status_code
            == 400
        )
        assert (
            client.get(
                "/api/health", headers={"Origin": "https://wrong.invalid"}
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/health", headers={"Sec-Fetch-Site": "cross-site"}
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/health", headers={"Origin": "http://127.0.0.1:8080"}
            ).status_code
            == 200
        )
