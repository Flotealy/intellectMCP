"""Live read-only integration tests against https://intellect.clubcode.fr.

Tests both unauthenticated Guest mode and authenticated Password mode (if .env credentials exist).
Never performs mutating operations on the live server.
"""

from __future__ import annotations

import os

import pytest
from dotenv import load_dotenv

from intellect_mcp.client import IntellectClient

load_dotenv()


@pytest.mark.asyncio
async def test_live_guest_mode_reads() -> None:
    """Verify unauthenticated Guest mode can browse, search, and read config."""
    client = IntellectClient(email="", password="")
    try:
        health = await client.get("/health", skip_session=True)
        assert isinstance(health, dict)

        root = await client.get("/browse")
        assert client.session.mode == "guest"
        assert "directories" in root
        assert len(root["directories"]) > 0

        first_dir = root["directories"][0]
        dir_detail = await client.get(f"/directories/{first_dir['id']}")
        assert dir_detail["id"] == first_dir["id"]

        search_res = await client.get("/search", params={"query": "maths", "limit": 5})
        assert isinstance(search_res, dict)

        qcm_limits = await client.get("/qcm/limits", skip_session=True)
        assert isinstance(qcm_limits, dict)

        leaderboard = await client.get("/leaderboard/", params={"period": "month", "limit": 5})
        assert "items" in leaderboard

        popular = await client.get("/home/popular", params={"period": "today", "limit": 5})
        assert isinstance(popular, (dict, list))
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_live_authenticated_password_mode_reads() -> None:
    """Verify password login via .env credentials works for authenticated read endpoints."""
    email = os.environ.get("INTELLECT_EMAIL") or os.environ.get("LOGIN")
    password = os.environ.get("INTELLECT_PASSWORD") or os.environ.get("PASSWORD")
    if not email or not password:
        pytest.skip("No INTELLECT_EMAIL/INTELLECT_PASSWORD or LOGIN/PASSWORD in environment")

    client = IntellectClient(email=email, password=password)
    try:
        st = await client.login(email, password)
        assert st["authenticated"] is True
        assert st["mode"] == "authenticated"
        assert st["user"] is not None

        collections = await client.get("/collections", require_auth=True)
        assert isinstance(collections, list)

        my_uploads = await client.get("/upload/mine", params={"limit": 5}, require_auth=True)
        assert isinstance(my_uploads, dict)

        pr_counts = await client.get("/pull-requests/counts")
        assert isinstance(pr_counts, dict)

        # Verify logout clears session cleanly
        st_out = await client.logout()
        assert st_out["mode"] == "none"
    finally:
        await client.aclose()
