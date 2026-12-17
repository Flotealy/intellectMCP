"""Directory browsing, tree inspection, download, and interaction MCP tools for INTellect."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote

from mcp.server.mcpserver import MCPServer

from intellect_mcp.client import IntellectClient


def register(mcp: MCPServer, client: IntellectClient) -> None:
    """Register directory browsing and interaction tools on the MCP server."""

    @mcp.tool()
    async def browse_root() -> Any:
        """Browse the root of the INTellect archive (GET /api/browse)."""
        return await client.get("/browse")

    @mcp.tool()
    async def browse_path(path: str) -> Any:
        """Browse a directory or material by its slug path (GET /api/browse/{path})."""
        encoded = quote(path.lstrip("/"), safe="/")
        if not encoded:
            return await client.get("/browse")
        return await client.get(f"/browse/{encoded}")

    @mcp.tool()
    async def get_directory(directory_id: str) -> Any:
        """Get metadata for a directory by ID (GET /api/directories/{directory_id})."""
        return await client.get(f"/directories/{directory_id}")

    @mcp.tool()
    async def get_directory_children(directory_id: str) -> Any:
        """List immediate child directories and materials of a directory."""
        return await client.get(f"/directories/{directory_id}/children")

    @mcp.tool()
    async def get_directory_path(directory_id: str) -> Any:
        """Get the ancestor breadcrumb path for a directory."""
        return await client.get(f"/directories/{directory_id}/path")

    @mcp.tool()
    async def get_directory_tree(directory_id: str) -> Any:
        """Get the recursive subtree rooted at a directory."""
        return await client.get(f"/directories/{directory_id}/tree")

    @mcp.tool()
    async def resolve_directory_paths(
        directory_ids: list[str] | None = None,
        material_ids: list[str] | None = None,
    ) -> Any:
        """Resolve human-readable paths for batches of directory and/or material IDs."""
        return await client.post(
            "/directories/resolve-paths",
            json={
                "directory_ids": directory_ids or [],
                "material_ids": material_ids or [],
            },
        )

    @mcp.tool()
    async def check_directory_download(directory_id: str) -> Any:
        """Check download availability and size information for a directory ZIP archive."""
        return await client.get(f"/directories/{directory_id}/download/check")

    @mcp.tool()
    async def download_directory_zip(directory_id: str, save_path: str) -> dict[str, Any]:
        """Download a directory as a ZIP archive and save it to `save_path`."""
        resp = await client.get_raw(f"/directories/{directory_id}/download")
        dest = Path(save_path).expanduser().resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        return {
            "saved_to": str(dest),
            "size_bytes": len(resp.content),
            "content_type": resp.headers.get("content-type"),
        }

    @mcp.tool()
    async def set_directory_color(directory_id: str, color: str | None) -> Any:
        """Set or clear a directory's display color (requires authentication)."""
        return await client.patch(
            f"/directories/{directory_id}/color",
            json={"color": color},
            require_auth=True,
        )

    @mcp.tool()
    async def set_directory_icon(directory_id: str, icon: str | None) -> Any:
        """Set or clear a directory's display icon (requires authentication)."""
        return await client.patch(
            f"/directories/{directory_id}/icon",
            json={"icon": icon},
            require_auth=True,
        )

    @mcp.tool()
    async def like_directory(directory_id: str) -> Any:
        """Toggle like on a directory (requires authentication)."""
        return await client.post(
            f"/directories/{directory_id}/like",
            require_auth=True,
        )

    @mcp.tool()
    async def favourite_directory(directory_id: str) -> Any:
        """Add a directory to favourites (requires authentication)."""
        return await client.put(
            f"/directories/{directory_id}/favourite",
            require_auth=True,
        )

    @mcp.tool()
    async def unfavourite_directory(directory_id: str) -> Any:
        """Remove a directory from favourites (requires authentication)."""
        return await client.delete(
            f"/directories/{directory_id}/favourite",
            require_auth=True,
        )
