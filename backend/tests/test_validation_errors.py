from types import SimpleNamespace

import httpx

from api.app import create_app

OVERLONG_PASSWORD = "s3cret-" + "x" * 66


async def test_a_rejected_login_does_not_echo_the_password() -> None:
    app = create_app()
    app.state.clients = SimpleNamespace()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://api") as http:
        response = await http.post(
            "/auth/login", json={"email": "owner@example.com", "password": OVERLONG_PASSWORD}
        )

    assert response.status_code == 422
    assert OVERLONG_PASSWORD not in response.text
    [error] = response.json()["detail"]
    assert error["loc"] == ["body", "password"]
    assert "input" not in error and "ctx" not in error
