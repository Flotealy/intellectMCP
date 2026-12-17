"""Pull Request lifecycle and high-level file/folder/QCM management MCP tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from intellect_mcp.client import IntellectClient


def _compact(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of `data` excluding keys whose values are None."""
    return {k: v for k, v in data.items() if v is not None}


def register(mcp: MCPServer, client: IntellectClient) -> None:
    """Register pull request and high-level content-mutation tools on `mcp`."""

    async def _submit_pr(
        title: str,
        operations: list[dict[str, Any]],
        description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        payload: dict[str, Any] = {
            "title": title,
            "operations": operations,
            "is_anonymous": is_anonymous,
        }
        if description is not None:
            payload["description"] = description
        return await client.post("/pull-requests", json=payload, require_auth=True)

    # ------------------------------------------------------------------
    # A) Full Pull Request lifecycle tools
    # ------------------------------------------------------------------

    @mcp.tool()
    async def create_pull_request(
        title: str,
        operations: list[dict[str, Any]],
        description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Create a pull request containing one or more raw content operations."""
        return await _submit_pr(
            title=title,
            operations=operations,
            description=description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def list_pull_requests(
        status: str | None = None,
        type: str | None = None,
        author_id: str | None = None,
        search: str | None = None,
        op_type: str | None = None,
        sort: str = "newest",
        page: int = 1,
        limit: int = 20,
    ) -> Any:
        """List pull requests with optional filtering, sorting, and pagination."""
        return await client.get(
            "/pull-requests",
            params={
                "status": status,
                "type": type,
                "author_id": author_id,
                "search": search,
                "op_type": op_type,
                "sort": sort,
                "page": page,
                "limit": limit,
            },
        )

    @mcp.tool()
    async def count_pull_requests() -> Any:
        """Get pull request counts grouped by status."""
        return await client.get("/pull-requests/counts")

    @mcp.tool()
    async def list_pull_requests_for_item(
        target_type: str,
        target_id: str,
        page: int = 1,
        limit: int = 20,
    ) -> Any:
        """List pull requests targeting a specific directory or material."""
        return await client.get(
            "/pull-requests/for-item",
            params={
                "targetType": target_type,
                "targetId": target_id,
                "page": page,
                "limit": limit,
            },
        )

    @mcp.tool()
    async def get_pull_request(pr_id: str) -> Any:
        """Retrieve details of a single pull request by ID."""
        return await client.get(f"/pull-requests/{pr_id}")

    @mcp.tool()
    async def get_pull_request_diff(pr_id: str) -> Any:
        """Retrieve the structured diff of a pull request."""
        return await client.get(f"/pull-requests/{pr_id}/diff")

    @mcp.tool()
    async def get_pull_request_preview(pr_id: str, op_index: int = 0) -> Any:
        """Retrieve a preview for a specific operation index within a pull request."""
        return await client.get(
            f"/pull-requests/{pr_id}/preview",
            params={"opIndex": op_index},
        )

    @mcp.tool()
    async def approve_pull_request(pr_id: str) -> Any:
        """Approve a pull request (requires authenticated account / permissions)."""
        return await client.post(
            f"/pull-requests/{pr_id}/approve",
            require_auth=True,
        )

    @mcp.tool()
    async def reject_pull_request(pr_id: str, reason: str) -> Any:
        """Reject a pull request with a reason (minimum 10 characters required by API)."""
        return await client.post(
            f"/pull-requests/{pr_id}/reject",
            json={"reason": reason},
            require_auth=True,
        )

    @mcp.tool()
    async def cancel_pull_request(pr_id: str) -> Any:
        """Cancel a pull request you authored."""
        return await client.post(
            f"/pull-requests/{pr_id}/cancel",
            require_auth=True,
        )

    @mcp.tool()
    async def revert_pull_request(pr_id: str) -> Any:
        """Revert an approved/merged pull request."""
        return await client.post(
            f"/pull-requests/{pr_id}/revert",
            require_auth=True,
        )

    @mcp.tool()
    async def list_pull_request_comments(pr_id: str) -> Any:
        """List discussion comments on a pull request."""
        return await client.get(f"/pull-requests/{pr_id}/comments")

    @mcp.tool()
    async def create_pull_request_comment(
        pr_id: str,
        body: str,
        parent_id: str | None = None,
    ) -> Any:
        """Post a comment (or reply) on a pull request."""
        payload: dict[str, Any] = {"body": body}
        if parent_id is not None:
            payload["parent_id"] = parent_id
        return await client.post(
            f"/pull-requests/{pr_id}/comments",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def update_pull_request_comment(comment_id: str, body: str) -> Any:
        """Edit an existing pull request comment."""
        return await client.patch(
            f"/pr-comments/{comment_id}",
            json={"body": body},
            require_auth=True,
        )

    @mcp.tool()
    async def delete_pull_request_comment(comment_id: str) -> Any:
        """Delete a pull request comment."""
        return await client.delete(
            f"/pr-comments/{comment_id}",
            require_auth=True,
        )

    # ------------------------------------------------------------------
    # B) High-level ergonomic file/folder/QCM management tools
    # ------------------------------------------------------------------

    @mcp.tool()
    async def create_directory(
        name: str,
        parent_id: str | None = None,
        directory_type: str = "folder",
        description: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Create a new directory/folder by submitting a `create_directory` pull request."""
        op = _compact(
            {
                "op": "create_directory",
                "name": name,
                "parent_id": parent_id,
                "type": directory_type,
                "description": description,
                "tags": tags,
                "metadata": metadata,
            }
        )
        return await _submit_pr(
            title=pr_title or f"Create directory {name}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def edit_directory(
        directory_id: str,
        name: str | None = None,
        directory_type: str | None = None,
        description: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Rename or update metadata/description/tags/type of a directory via a pull request."""
        op = _compact(
            {
                "op": "edit_directory",
                "directory_id": directory_id,
                "name": name,
                "type": directory_type,
                "description": description,
                "tags": tags,
                "metadata": metadata,
            }
        )
        return await _submit_pr(
            title=pr_title or f"Edit directory {name or directory_id}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def delete_directory(
        directory_id: str,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Delete a directory by submitting a `delete_directory` pull request."""
        op: dict[str, Any] = {
            "op": "delete_directory",
            "directory_id": directory_id,
        }
        return await _submit_pr(
            title=pr_title or f"Delete directory {directory_id}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def move_item(
        target_type: str,
        target_id: str,
        new_parent_id: str | None = None,
        target_name: str | None = None,
        target_title: str | None = None,
        target_material_type: str | None = None,
        version_lock: int | None = None,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Move a directory or material to a new parent directory (or root if `new_parent_id` is None)."""
        op: dict[str, Any] = {
            "op": "move_item",
            "target_type": target_type,
            "target_id": target_id,
            "new_parent_id": new_parent_id,
        }
        op.update(
            _compact(
                {
                    "target_name": target_name,
                    "target_title": target_title,
                    "target_material_type": target_material_type,
                    "version_lock": version_lock,
                }
            )
        )
        label = target_name or target_title or target_id
        return await _submit_pr(
            title=pr_title or f"Move {target_type} {label}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def create_material(
        title: str,
        material_type: str = "document",
        directory_id: str | None = None,
        description: str | None = None,
        tags: list[str] | None = None,
        file_path: str | None = None,
        text_content: str | None = None,
        file_name: str | None = None,
        file_mime_type: str | None = None,
        file_key: str | None = None,
        file_size: int | None = None,
        content_sha256: str | None = None,
        metadata: dict[str, Any] | None = None,
        parent_material_id: str | None = None,
        attachments: list[dict[str, Any]] | None = None,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Create a new material via pull request, automatically uploading `file_path` or `text_content` if given."""
        if file_key is None:
            if file_path is not None:
                uploaded = await client.upload_local_file(
                    file_path,
                    filename=file_name,
                    mime_type=file_mime_type,
                )
                file_key = uploaded["file_key"]
                file_name = file_name or uploaded["file_name"]
                file_mime_type = file_mime_type or uploaded["file_mime_type"]
                file_size = file_size if file_size is not None else uploaded["file_size"]
                content_sha256 = content_sha256 or uploaded["content_sha256"]
            elif text_content is not None:
                uploaded = await client.upload_bytes(
                    text_content.encode("utf-8"),
                    file_name or f"{title}.md",
                    mime_type=file_mime_type or "text/markdown",
                )
                file_key = uploaded["file_key"]
                file_name = uploaded["file_name"]
                file_mime_type = uploaded["file_mime_type"]
                file_size = file_size if file_size is not None else uploaded["file_size"]
                content_sha256 = content_sha256 or uploaded["content_sha256"]

        op = _compact(
            {
                "op": "create_material",
                "title": title,
                "type": material_type,
                "directory_id": directory_id,
                "description": description,
                "tags": tags,
                "file_key": file_key,
                "file_name": file_name,
                "file_size": file_size,
                "file_mime_type": file_mime_type,
                "content_sha256": content_sha256,
                "metadata": metadata,
                "parent_material_id": parent_material_id,
                "attachments": attachments,
            }
        )
        return await _submit_pr(
            title=pr_title or f"Create material {title}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def edit_material(
        material_id: str,
        title: str | None = None,
        material_type: str | None = None,
        description: str | None = None,
        tags: list[str] | None = None,
        file_path: str | None = None,
        text_content: str | None = None,
        file_name: str | None = None,
        file_mime_type: str | None = None,
        file_key: str | None = None,
        file_size: int | None = None,
        content_sha256: str | None = None,
        diff_summary: str | None = None,
        metadata: dict[str, Any] | None = None,
        version_lock: int | None = None,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Edit an existing material (rename, update metadata, or replace file) via pull request."""
        if file_key is None:
            if file_path is not None:
                uploaded = await client.upload_local_file(
                    file_path,
                    filename=file_name,
                    mime_type=file_mime_type,
                )
                file_key = uploaded["file_key"]
                file_name = file_name or uploaded["file_name"]
                file_mime_type = file_mime_type or uploaded["file_mime_type"]
                file_size = file_size if file_size is not None else uploaded["file_size"]
                content_sha256 = content_sha256 or uploaded["content_sha256"]
            elif text_content is not None:
                uploaded = await client.upload_bytes(
                    text_content.encode("utf-8"),
                    file_name or f"{title or material_id}.md",
                    mime_type=file_mime_type or "text/markdown",
                )
                file_key = uploaded["file_key"]
                file_name = uploaded["file_name"]
                file_mime_type = uploaded["file_mime_type"]
                file_size = file_size if file_size is not None else uploaded["file_size"]
                content_sha256 = content_sha256 or uploaded["content_sha256"]

        op = _compact(
            {
                "op": "edit_material",
                "material_id": material_id,
                "title": title,
                "type": material_type,
                "description": description,
                "tags": tags,
                "file_key": file_key,
                "file_name": file_name,
                "file_size": file_size,
                "file_mime_type": file_mime_type,
                "content_sha256": content_sha256,
                "diff_summary": diff_summary,
                "metadata": metadata,
                "version_lock": version_lock,
            }
        )
        return await _submit_pr(
            title=pr_title or f"Edit material {title or material_id}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def delete_material(
        material_id: str,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Delete a material by submitting a `delete_material` pull request."""
        op: dict[str, Any] = {
            "op": "delete_material",
            "material_id": material_id,
        }
        return await _submit_pr(
            title=pr_title or f"Delete material {material_id}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )

    @mcp.tool()
    async def create_qcm(
        title: str,
        qcm_data: dict[str, Any],
        directory_id: str | None = None,
        description: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        pr_title: str | None = None,
        pr_description: str | None = None,
        is_anonymous: bool = False,
    ) -> Any:
        """Stage a QCM JSON payload via `/qcm/stage` and submit a `create_material` pull request."""
        staged = await client.post(
            "/qcm/stage",
            json={"data": qcm_data},
            require_auth=True,
        )
        file_key = staged.get("file_key")
        sha256 = staged.get("sha256") or staged.get("content_sha256")
        file_size = staged.get("file_size")

        op = _compact(
            {
                "op": "create_material",
                "title": title,
                "type": "qcm",
                "directory_id": directory_id,
                "description": description,
                "tags": tags,
                "file_key": file_key,
                "file_name": f"{title}.qcm.json",
                "file_size": file_size,
                "file_mime_type": "application/json",
                "content_sha256": sha256,
                "metadata": metadata,
            }
        )
        return await _submit_pr(
            title=pr_title or f"Create QCM {title}",
            operations=[op],
            description=pr_description,
            is_anonymous=is_anonymous,
        )
