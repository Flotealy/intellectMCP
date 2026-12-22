"""Unit tests for IntellectClient auth flows (Guest, Password login, Refresh, Errors)."""

from __future__ import annotations

import json

import httpx
import pytest

from intellect_mcp.client import IntellectAPIError, IntellectClient


@pytest.mark.asyncio
async def test_lazy_guest_session_when_no_credentials() -> None:
    calls: list[tuple[str, str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, request.headers.get("authorization")))
        if request.url.path == "/api/auth/guest":
            return httpx.Response(
                200,
                json={
                    "access_token": "guest-tok-1",
                    "user": {"id": "g-1", "role": "guest", "display_name": "Guest"},
                },
            )
        if request.url.path == "/api/browse":
            assert request.headers.get("authorization") == "Bearer guest-tok-1"
            return httpx.Response(200, json={"directories": [], "materials": []})
        return httpx.Response(404)

    client = IntellectClient(
        base_url="https://example.test",
        email="",
        password="",
        transport=httpx.MockTransport(handler),
    )
    try:
        res = await client.get("/browse")
        assert res == {"directories": [], "materials": []}
        assert client.session.mode == "guest"
        assert not client.session.is_authenticated
        assert client.session.is_guest
        assert calls[0][1] == "/api/auth/guest"
        assert calls[1][1] == "/api/browse"

        # Protected write operations should fail locally with a helpful message in guest mode
        with pytest.raises(IntellectAPIError) as exc_info:
            await client.post("/pull-requests", json={"title": "Test", "operations": []}, require_auth=True)
        assert exc_info.value.status_code == 401
        assert "auth_login" in exc_info.value.message
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_password_login_and_auto_refresh_on_401() -> None:
    token_version = {"n": 1}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/auth/login":
            body = json.loads(request.content)
            assert body == {"email": "alice@example.test", "password": "secret"}
            return httpx.Response(
                200,
                json={
                    "access_token": "tok-v1",
                    "user": {"id": "u-1", "email": "alice@example.test", "role": "student"},
                },
            )
        if request.url.path == "/api/auth/refresh":
            token_version["n"] = 2
            return httpx.Response(200, json={"access_token": "tok-v2"})
        if request.url.path == "/api/collections":
            auth = request.headers.get("authorization")
            if auth == "Bearer tok-v1":
                return httpx.Response(401, json={"detail": "Token expired"})
            if auth == "Bearer tok-v2":
                return httpx.Response(200, json=[{"id": "c-1", "name": "Exams"}])
        return httpx.Response(404)

    client = IntellectClient(
        base_url="https://example.test",
        email="alice@example.test",
        password="secret",
        transport=httpx.MockTransport(handler),
    )
    try:
        data = await client.get("/collections", require_auth=True)
        assert data == [{"id": "c-1", "name": "Exams"}]
        assert token_version["n"] == 2
        st = client.status()
        assert st["authenticated"] is True
        assert st["mode"] == "authenticated"
        assert "secret" not in json.dumps(st)
        assert "tok-v2" not in json.dumps(st)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_switch_between_login_guest_and_logout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/auth/login":
            return httpx.Response(
                200,
                json={"access_token": "user-tok", "user": {"id": "u-1", "role": "student"}},
            )
        if request.url.path == "/api/auth/guest":
            return httpx.Response(
                200,
                json={"access_token": "guest-tok", "user": {"id": "g-1", "role": "guest"}},
            )
        if request.url.path == "/api/auth/logout":
            return httpx.Response(204)
        return httpx.Response(404)

    client = IntellectClient(
        base_url="https://example.test",
        email="",
        password="",
        transport=httpx.MockTransport(handler),
    )
    try:
        st_login = await client.login("u@example.test", "pw")
        assert st_login["mode"] == "authenticated"

        st_guest = await client.use_guest()
        assert st_guest["mode"] == "guest"

        st_out = await client.logout()
        assert st_out["mode"] == "none"
        assert st_out["authenticated"] is False
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_email_code_login_flow() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/auth/request-code":
            body = json.loads(request.content)
            assert body == {"email": "bob@example.test"}
            return httpx.Response(200, json={"message": "Code sent"})
        if request.url.path == "/api/auth/verify-code":
            body = json.loads(request.content)
            assert body == {"email": "bob@example.test", "code": "AB23CD45"}
            return httpx.Response(
                200,
                json={
                    "access_token": "otp-tok-1",
                    "user": {"id": "u-2", "email": "bob@example.test", "role": "student"},
                },
            )
        return httpx.Response(404)

    client = IntellectClient(
        base_url="https://example.test",
        email="",
        password="",
        transport=httpx.MockTransport(handler),
    )
    try:
        req = await client.request_login_code("  bob@example.test ")
        assert req == {"message": "Code sent"}

        st = await client.verify_login_code("bob@example.test", " ab23-cd45 ")
        assert st["authenticated"] is True
        assert st["mode"] == "authenticated"
        assert st["user"]["email"] == "bob@example.test"
    finally:
        await client.aclose()
