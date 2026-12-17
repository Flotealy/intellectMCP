"""File uploads and QCM (quiz) staging / Moodle XML MCP tools."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from intellect_mcp.client import IntellectClient


def register(mcp: MCPServer, client: IntellectClient) -> None:
    """Register upload and QCM tools on the MCP server."""

    @mcp.tool()
    async def get_upload_config() -> Any:
        """Fetch server upload configuration and size/MIME limits."""
        return await client.get("/upload/config", skip_session=True)

    @mcp.tool()
    async def upload_file(
        file_path: str,
        filename: str | None = None,
        mime_type: str | None = None,
        force_presigned: bool = False,
    ) -> dict[str, Any]:
        """Upload a local file to INTellect (automatically uses presigned PUT for large files)."""
        return await client.upload_local_file(
            file_path,
            filename=filename,
            mime_type=mime_type,
            force_presigned=force_presigned,
        )

    @mcp.tool()
    async def upload_text_as_file(
        content: str,
        filename: str,
        mime_type: str = "text/markdown",
    ) -> dict[str, Any]:
        """Upload in-memory UTF-8 text content as a file to INTellect."""
        return await client.upload_bytes(
            content.encode("utf-8"),
            filename,
            mime_type=mime_type,
        )

    @mcp.tool()
    async def upload_batch_zip(
        zip_path: str,
        upload_id: str | None = None,
    ) -> Any:
        """Upload a local ZIP archive for batch processing (requires auth)."""
        path = Path(zip_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Local ZIP file not found: {path}")
        data = path.read_bytes()
        headers = {"X-Upload-ID": upload_id} if upload_id else None
        return await client.post(
            "/upload/batch-zip",
            files={"file": (path.name, data, "application/zip")},
            headers=headers,
            require_auth=True,
        )

    @mcp.tool()
    async def list_my_uploads(page: int = 1, limit: int = 20) -> Any:
        """List uploads belonging to the authenticated user (requires auth)."""
        return await client.get(
            "/upload/mine",
            params={"page": page, "limit": limit},
            require_auth=True,
        )

    @mcp.tool()
    async def get_upload_status(file_key: str) -> Any:
        """Check the processing/virus-scan status of an uploaded file (requires auth)."""
        return await client.get(
            f"/upload/status/{file_key}",
            require_auth=True,
        )

    @mcp.tool()
    async def get_upload_preview(file_key: str) -> Any:
        """Get a preview for a staged/uploaded file by its file_key (requires auth)."""
        return await client.get(
            "/upload/preview",
            params={"file_key": file_key},
            require_auth=True,
        )

    @mcp.tool()
    async def cancel_upload(upload_id: str) -> Any:
        """Cancel an in-progress or pending upload by its upload ID (requires auth)."""
        return await client.delete(
            f"/upload/{upload_id}",
            require_auth=True,
        )

    @mcp.tool()
    async def create_upload_group(file_count: int) -> Any:
        """Create a new upload group for coordinating multi-file uploads (requires auth)."""
        return await client.post(
            "/upload/groups",
            json={"file_count": file_count},
            require_auth=True,
        )

    @mcp.tool()
    async def get_qcm_limits() -> Any:
        """Fetch server limits for QCM (quiz) creation and staging."""
        return await client.get("/qcm/limits", skip_session=True)

    @mcp.tool()
    async def stage_qcm(data: dict[str, Any]) -> Any:
        """Stage a QCM JSON payload for inclusion in a pull request (requires auth)."""
        return await client.post(
            "/qcm/stage",
            json={"data": data},
            require_auth=True,
        )

    @mcp.tool()
    async def get_staged_qcm(file_key: str) -> Any:
        """Retrieve a previously staged QCM by its file_key (requires auth)."""
        return await client.get(
            "/qcm/staged",
            params={"file_key": file_key},
            require_auth=True,
        )

    @mcp.tool()
    async def parse_moodle_xml(
        xml_path: str | None = None,
        xml_content: str | None = None,
        filename: str = "quiz.xml",
    ) -> Any:
        """Parse a Moodle XML quiz from a local file path or raw XML string (requires auth)."""
        if xml_path is not None:
            path = Path(xml_path).expanduser().resolve()
            if not path.is_file():
                raise FileNotFoundError(f"Local XML file not found: {path}")
            data = path.read_bytes()
            name = path.name
        elif xml_content is not None:
            data = xml_content.encode("utf-8")
            name = filename
        else:
            raise ValueError("Either xml_path or xml_content must be provided.")

        return await client.post(
            "/qcm/parse-moodle",
            files={"file": (name, data, "application/xml")},
            require_auth=True,
        )

    @mcp.tool()
    async def export_moodle_xml(
        material_id: str,
        save_path: str | None = None,
    ) -> dict[str, Any]:
        """Export a QCM material as Moodle XML, returning the XML or saving it to disk."""
        resp = await client.get_raw(f"/qcm/export-moodle/{material_id}")
        if save_path is not None:
            dest = Path(save_path).expanduser().resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
            return {
                "saved_to": str(dest),
                "size_bytes": len(resp.content),
            }
        return {
            "material_id": material_id,
            "xml": resp.text,
        }
