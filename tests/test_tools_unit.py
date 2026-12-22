"""Unit tests for MCP tool registration and high-level PR/file/QCM workflows (mocked)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from intellect_mcp.client import IntellectClient
from intellect_mcp.server import create_server


def _extract_result(call_result: Any) -> Any:
    """Extract structured or JSON-text result from MCPServer.call_tool output."""
    if isinstance(call_result, tuple):
        # mcp 2.x may return (content_blocks, structured_dict)
        if len(call_result) == 2 and isinstance(call_result[1], (dict, list)):
            return call_result[1]
        blocks = call_result[0]
    elif hasattr(call_result, "structuredContent") and call_result.structuredContent is not None:
        return call_result.structuredContent
    elif hasattr(call_result, "content"):
        blocks = call_result.content
    else:
        return call_result

    if isinstance(blocks, list) and blocks:
        text = getattr(blocks[0], "text", None)
        if isinstance(text, str):
            try:
                return json.loads(text)
            except ValueError:
                return text
    return blocks


@pytest.mark.asyncio
async def test_all_tools_registered_and_no_profile_or_password_tools() -> None:
    mcp, client = create_server(
        IntellectClient(base_url="https://example.test", email="", password="")
    )
    try:
        tools = await mcp.list_tools()
        names = {t.name for t in tools}
        assert len(tools) >= 100
        assert len(names) == len(tools)

        # Ensure forbidden profile/password tools are NOT exposed
        forbidden_substrings = ("password", "magic_link", "patch_me", "delete_me", "onboard")
        for name in names:
            for bad in forbidden_substrings:
                assert bad not in name, f"Unexpected tool exposed: {name}"

        # Ensure key file/folder/QCM/auth tools ARE exposed
        expected = {
            "auth_status",
            "auth_login",
            "auth_request_code",
            "auth_verify_code",
            "auth_guest",
            "auth_logout",
            "browse_root",
            "browse_path",
            "search",
            "create_directory",
            "edit_directory",
            "delete_directory",
            "move_item",
            "create_material",
            "edit_material",
            "delete_material",
            "create_qcm",
            "create_pull_request",
            "upload_file",
            "stage_qcm",
            "parse_moodle_xml",
            "export_moodle_xml",
        }
        assert expected.issubset(names)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_high_level_directory_material_and_qcm_pr_payloads(tmp_path: Path) -> None:
    recorded: list[tuple[str, str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/auth/login":
            return httpx.Response(
                200,
                json={"access_token": "tok", "user": {"id": "u1", "role": "student"}},
            )
        if request.url.path == "/api/upload":
            recorded.append(("POST", "/api/upload", "multipart"))
            return httpx.Response(
                200,
                json={
                    "file_key": "uploads/abc.md",
                    "file_name": "notes.md",
                    "file_size": 12,
                    "file_mime_type": "text/markdown",
                    "content_sha256": "deadbeef",
                },
            )
        if request.url.path == "/api/qcm/stage":
            body = json.loads(request.content)
            recorded.append(("POST", "/api/qcm/stage", body))
            return httpx.Response(
                200,
                json={"file_key": "qcm/staged-1.json", "sha256": "cafebabe", "file_size": 128},
            )
        if request.url.path == "/api/pull-requests":
            body = json.loads(request.content)
            recorded.append(("POST", "/api/pull-requests", body))
            return httpx.Response(201, json={"id": "pr-1", "title": body["title"], "status": "open"})
        return httpx.Response(404)

    client = IntellectClient(
        base_url="https://example.test",
        email="user@example.test",
        password="pw",
        transport=httpx.MockTransport(handler),
    )
    mcp, _ = create_server(client)
    try:
        # 1. Create directory
        r_dir = _extract_result(
            await mcp.call_tool("create_directory", {"name": "Maths", "parent_id": None})
        )
        assert r_dir["id"] == "pr-1"
        assert recorded[-1][2]["operations"][0]["op"] == "create_directory"
        assert recorded[-1][2]["operations"][0]["name"] == "Maths"

        # 2. Rename/edit directory
        await mcp.call_tool("edit_directory", {"directory_id": "d-1", "name": "Maths L3"})
        assert recorded[-1][2]["operations"][0] == {
            "op": "edit_directory",
            "directory_id": "d-1",
            "name": "Maths L3",
        }

        # 3. Move item
        await mcp.call_tool(
            "move_item",
            {"target_type": "material", "target_id": "m-1", "new_parent_id": "d-2"},
        )
        assert recorded[-1][2]["operations"][0]["op"] == "move_item"
        assert recorded[-1][2]["operations"][0]["new_parent_id"] == "d-2"

        # 4. Create material from local file
        sample = tmp_path / "notes.md"
        sample.write_text("# Hello world", encoding="utf-8")
        await mcp.call_tool(
            "create_material",
            {"title": "Lecture 1", "directory_id": "d-1", "file_path": str(sample)},
        )
        assert recorded[-2][1] == "/api/upload"
        mat_op = recorded[-1][2]["operations"][0]
        assert mat_op["op"] == "create_material"
        assert mat_op["file_key"] == "uploads/abc.md"
        assert mat_op["title"] == "Lecture 1"

        # 5. Create QCM (stages JSON then submits PR)
        qcm_payload = {"title": "Quiz 1", "questions": [{"question": "2+2?", "choices": ["3", "4"]}]}
        await mcp.call_tool(
            "create_qcm",
            {"title": "Quiz 1", "qcm_data": qcm_payload, "directory_id": "d-1"},
        )
        assert recorded[-2][1] == "/api/qcm/stage"
        qcm_op = recorded[-1][2]["operations"][0]
        assert qcm_op["op"] == "create_material"
        assert qcm_op["type"] == "qcm"
        assert qcm_op["file_key"] == "qcm/staged-1.json"
        assert qcm_op["content_sha256"] == "cafebabe"
    finally:
        await client.aclose()
