"""Materials, text content, downloads, attachments, versions, and engagement MCP tools."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from intellect_mcp.client import IntellectClient


def register(mcp: MCPServer, client: IntellectClient) -> None:
    """Register material management and engagement tools on the MCP server."""

    @mcp.tool()
    async def get_material(material_id: str) -> Any:
        """Fetch metadata and details for a material by its ID."""
        return await client.get(f"/materials/{material_id}")

    @mcp.tool()
    async def get_material_text_content(material_id: str) -> dict[str, Any]:
        """Fetch the raw text/markdown content of a text-based material."""
        resp = await client.get_raw(f"/materials/{material_id}/text-content")
        return {
            "material_id": material_id,
            "content": resp.text,
            "content_type": resp.headers.get("content-type"),
        }

    @mcp.tool()
    async def save_material_text_content(material_id: str, content: str) -> Any:
        """Save or update the raw text/markdown content of a material (requires auth)."""
        return await client.post(
            f"/materials/{material_id}/text-content",
            content=content.encode("utf-8"),
            headers={"Content-Type": "text/plain; charset=utf-8"},
            require_auth=True,
        )

    @mcp.tool()
    async def get_material_download_url(
        material_id: str, count: int | None = None
    ) -> Any:
        """Get a download URL for a material, optionally specifying a count parameter."""
        return await client.get(
            f"/materials/{material_id}/download-url",
            params={"count": count},
        )

    @mcp.tool()
    async def download_material_file(material_id: str, save_path: str) -> dict[str, Any]:
        """Download a material's file binary and save it to a local path."""
        resp = await client.get_raw(f"/materials/{material_id}/file")
        dest = Path(save_path).expanduser().resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        return {
            "saved_to": str(dest),
            "size_bytes": len(resp.content),
            "content_type": resp.headers.get("content-type"),
        }

    @mcp.tool()
    async def list_material_attachments(material_id: str) -> Any:
        """List attachments associated with a material."""
        return await client.get(f"/materials/{material_id}/attachments")

    @mcp.tool()
    async def list_material_versions(material_id: str) -> Any:
        """List all version history entries for a material."""
        return await client.get(f"/materials/{material_id}/versions")

    @mcp.tool()
    async def get_material_version(material_id: str, version_number: int) -> Any:
        """Get metadata for a specific version of a material."""
        return await client.get(
            f"/materials/{material_id}/versions/{version_number}"
        )

    @mcp.tool()
    async def get_material_version_download_url(
        material_id: str,
        version_number: int,
        count: int | None = None,
    ) -> Any:
        """Get a download URL for a specific version of a material."""
        return await client.get(
            f"/materials/{material_id}/versions/{version_number}/download-url",
            params={"count": count},
        )

    @mcp.tool()
    async def like_material(material_id: str) -> Any:
        """Toggle or add a like on a material (requires auth)."""
        return await client.post(
            f"/materials/{material_id}/like",
            require_auth=True,
        )

    @mcp.tool()
    async def favourite_material(material_id: str) -> Any:
        """Add a material to the current user's favourites (requires auth)."""
        return await client.put(
            f"/materials/{material_id}/favourite",
            require_auth=True,
        )

    @mcp.tool()
    async def unfavourite_material(material_id: str) -> Any:
        """Remove a material from the current user's favourites (requires auth)."""
        return await client.delete(
            f"/materials/{material_id}/favourite",
            require_auth=True,
        )

    @mcp.tool()
    async def record_material_view(material_id: str) -> Any:
        """Record a view event on a material."""
        return await client.post(f"/materials/{material_id}/view")

    @mcp.tool()
    async def recalculate_material_thumbnail(material_id: str) -> Any:
        """Trigger thumbnail recalculation for a material (requires auth)."""
        return await client.post(
            f"/materials/{material_id}/recalculate-thumbnail",
            require_auth=True,
        )
