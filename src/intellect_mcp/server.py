"""INTellect MCP server entrypoint."""

from __future__ import annotations

import argparse
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from intellect_mcp.client import IntellectClient
from intellect_mcp.tools import (
    auth_discovery,
    browse,
    community,
    materials,
    pull_requests,
    uploads_qcm,
)

INSTRUCTIONS = """\
MCP server for INTellect (https://intellect.clubcode.fr), the collaborative course and exam archive.

Authentication modes:
- Works out of the box in unauthenticated Guest mode (read-only public access via /api/auth/guest).
- For write operations (creating/editing/renaming/moving/deleting folders, materials, QCMs, uploads, PRs, collections, annotations, comments), authenticate either:
  1. With email + password using `auth_login` (or INTELLECT_EMAIL / INTELLECT_PASSWORD env vars), OR
  2. With an email verification code using `auth_request_code(email)` followed by `auth_verify_code(email, code)`.
- Profile editing and password management are intentionally not exposed.

Content management workflow:
- Use `browse_root`, `browse_path`, `get_directory_tree`, and `search` to explore folders and materials.
- Use high-level tools (`create_directory`, `edit_directory`, `delete_directory`, `move_item`, `create_material`, `edit_material`, `delete_material`, `create_qcm`) for single-step file/folder/QCM operations, or `create_pull_request` for multi-operation atomic batches (supporting `$temp_id` references between ops).
"""


def create_server(client: IntellectClient | None = None) -> tuple[MCPServer, IntellectClient]:
    """Create and configure the INTellect MCPServer with all tool modules registered."""
    api_client = client or IntellectClient()

    @asynccontextmanager
    async def lifespan(_server: MCPServer) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await api_client.aclose()

    mcp = MCPServer(
        name="intellect-mcp",
        instructions=INSTRUCTIONS,
        version="0.1.0",
        lifespan=lifespan,
    )

    auth_discovery.register(mcp, api_client)
    browse.register(mcp, api_client)
    materials.register(mcp, api_client)
    uploads_qcm.register(mcp, api_client)
    pull_requests.register(mcp, api_client)
    community.register(mcp, api_client)

    return mcp, api_client


def main() -> None:
    """CLI entrypoint for `intellect-mcp` (portable across any environment)."""
    # Load .env from current working directory if present (never required, no hardcoded paths).
    load_dotenv()

    parser = argparse.ArgumentParser(
        prog="intellect-mcp",
        description="Run the INTellect MCP server.",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="MCP transport to use (default: stdio).",
    )
    args = parser.parse_args()

    mcp, _ = create_server()
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
