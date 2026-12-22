"""Authentication and discovery MCP tools for INTellect."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from intellect_mcp.client import IntellectClient


def register(mcp: MCPServer, client: IntellectClient) -> None:
    """Register authentication and discovery tools on the MCP server."""

    @mcp.tool()
    async def auth_status() -> dict[str, Any]:
        """Return the current INTellect session status without exposing secrets or raw tokens."""
        return client.status()

    @mcp.tool()
    async def auth_login(email: str, password: str) -> dict[str, Any]:
        """Authenticate with INTellect using email and password."""
        return await client.login(email, password)

    @mcp.tool()
    async def auth_request_code(email: str) -> dict[str, Any]:
        """Request an 8-character login verification code sent by email (POST /api/auth/request-code).

        Follow up with `auth_verify_code(email, code)` once the user receives the code.
        """
        return await client.request_login_code(email)

    @mcp.tool()
    async def auth_verify_code(email: str, code: str) -> dict[str, Any]:
        """Verify an email login code and start an authenticated session (POST /api/auth/verify-code).

        The code is normalized automatically (trimmed, uppercased, hyphens/spaces removed).
        """
        return await client.verify_login_code(email, code)

    @mcp.tool()
    async def auth_guest() -> dict[str, Any]:
        """Start an unauthenticated Guest session for read-only public access."""
        return await client.use_guest()

    @mcp.tool()
    async def auth_logout() -> dict[str, Any]:
        """Log out of the current INTellect session and clear stored cookies and tokens."""
        return await client.logout()

    @mcp.tool()
    async def get_health() -> Any:
        """Check INTellect API health status (GET /api/health)."""
        return await client.get("/health", skip_session=True)

    @mcp.tool()
    async def get_home() -> Any:
        """Fetch the INTellect home feed (GET /api/home/)."""
        return await client.get("/home/")

    @mcp.tool()
    async def get_popular(
        period: str = "today",
        limit: int = 20,
        offset: int = 0,
    ) -> Any:
        """Fetch popular items on INTellect (GET /api/home/popular).

        `period` must be 'today' or '14d' (default: 'today').
        """
        return await client.get(
            "/home/popular",
            params={
                "period": period,
                "limit": limit,
                "offset": offset,
            },
        )

    @mcp.tool()
    async def get_leaderboard(
        period: str = "month",
        academic_year: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> Any:
        """Fetch the INTellect contributor leaderboard (GET /api/leaderboard/).

        `period` must be 'month', 'semester', or 'all_time' (default: 'month').
        `academic_year` can be '1A', '2A', or '3A+'.
        """
        return await client.get(
            "/leaderboard/",
            params={
                "period": period,
                "academic_year": academic_year,
                "page": page,
                "limit": limit,
            },
        )

    @mcp.tool()
    async def search(
        query: str,
        page: int = 1,
        limit: int = 20,
        directory_id: str | None = None,
        type: str | None = None,
        kind: str | None = None,
        material_type: str | None = None,
        directory_type: str | None = None,
        status: str | None = None,
        recursive: bool = True,
    ) -> Any:
        """Search directories and materials on INTellect (GET /api/search)."""
        return await client.get(
            "/search",
            params={
                "query": query,
                "page": page,
                "limit": limit,
                "directory_id": directory_id,
                "type": type,
                "kind": kind,
                "material_type": material_type,
                "directory_type": directory_type,
                "status": status,
                "recursive": recursive,
            },
        )
