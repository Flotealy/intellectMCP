"""Community, personal library, annotations, comments, flags, notifications, and moderator MCP tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from intellect_mcp.client import IntellectClient


def _compact(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of `data` excluding keys whose values are None."""
    return {k: v for k, v in data.items() if v is not None}


def register(mcp: MCPServer, client: IntellectClient) -> None:
    """Register community, library, and moderator curation tools on `mcp`."""

    # ------------------------------------------------------------------
    # Collections
    # ------------------------------------------------------------------

    @mcp.tool()
    async def list_collections(
        target_type: str | None = None,
        target_id: str | None = None,
    ) -> Any:
        """List the authenticated user's collections, optionally filtered by target item."""
        return await client.get(
            "/collections",
            params={"target_type": target_type, "target_id": target_id},
            require_auth=True,
        )

    @mcp.tool()
    async def create_collection(name: str) -> Any:
        """Create a new personal collection."""
        return await client.post(
            "/collections",
            json={"name": name},
            require_auth=True,
        )

    @mcp.tool()
    async def get_collection(collection_id: str) -> Any:
        """Get a personal collection and its items by ID."""
        return await client.get(
            f"/collections/{collection_id}",
            require_auth=True,
        )

    @mcp.tool()
    async def rename_collection(collection_id: str, name: str) -> Any:
        """Rename a personal collection."""
        return await client.patch(
            f"/collections/{collection_id}",
            json={"name": name},
            require_auth=True,
        )

    @mcp.tool()
    async def delete_collection(collection_id: str) -> Any:
        """Delete a personal collection."""
        return await client.delete(
            f"/collections/{collection_id}",
            require_auth=True,
        )

    @mcp.tool()
    async def add_collection_item(
        collection_id: str,
        target_type: str,
        target_id: str,
    ) -> Any:
        """Add a directory or material to a personal collection."""
        return await client.post(
            f"/collections/{collection_id}/items",
            json={"target_type": target_type, "target_id": target_id},
            require_auth=True,
        )

    @mcp.tool()
    async def remove_collection_item(
        collection_id: str,
        target_type: str,
        target_id: str,
    ) -> Any:
        """Remove a directory or material from a personal collection."""
        return await client.delete(
            f"/collections/{collection_id}/items/{target_type}/{target_id}",
            require_auth=True,
        )

    # ------------------------------------------------------------------
    # Personal read-only library
    # ------------------------------------------------------------------

    @mcp.tool()
    async def get_my_favourites() -> Any:
        """Retrieve the authenticated user's favourite items."""
        return await client.get("/users/me/favourites", require_auth=True)

    @mcp.tool()
    async def get_my_saved_library() -> Any:
        """Retrieve the authenticated user's saved library."""
        return await client.get("/users/me/saved", require_auth=True)

    @mcp.tool()
    async def get_recently_viewed() -> Any:
        """Retrieve the authenticated user's recently viewed items."""
        return await client.get("/users/me/recently-viewed", require_auth=True)

    # ------------------------------------------------------------------
    # Annotations
    # ------------------------------------------------------------------

    @mcp.tool()
    async def list_annotations(
        material_id: str,
        limit: int = 50,
        cursor: str | None = None,
        version: int | None = None,
        doc_page: int | None = None,
    ) -> Any:
        """List annotations on a material with cursor pagination and optional version/page filters."""
        return await client.get(
            f"/materials/{material_id}/annotations",
            params={
                "limit": limit,
                "cursor": cursor,
                "version": version,
                "docPage": doc_page,
            },
        )

    @mcp.tool()
    async def add_annotation(
        material_id: str,
        body: str,
        selection_text: str | None = None,
        position_data: dict[str, Any] | None = None,
        page: int | None = None,
        reply_to_id: str | None = None,
    ) -> Any:
        """Add an annotation (or reply) to a material."""
        payload = _compact(
            {
                "body": body,
                "selection_text": selection_text,
                "position_data": position_data,
                "page": page,
                "reply_to_id": reply_to_id,
            }
        )
        return await client.post(
            f"/materials/{material_id}/annotations",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def edit_annotation(annotation_id: str, body: str) -> Any:
        """Edit an existing annotation's body."""
        return await client.patch(
            f"/annotations/{annotation_id}",
            json={"body": body},
            require_auth=True,
        )

    @mcp.tool()
    async def delete_annotation(annotation_id: str) -> Any:
        """Delete an annotation."""
        return await client.delete(
            f"/annotations/{annotation_id}",
            require_auth=True,
        )

    # ------------------------------------------------------------------
    # Comments
    # ------------------------------------------------------------------

    @mcp.tool()
    async def list_comments(
        target_type: str,
        target_id: str,
        page: int = 1,
        limit: int = 20,
    ) -> Any:
        """List comments on a target directory or material."""
        return await client.get(
            "/comments",
            params={
                "targetType": target_type,
                "targetId": target_id,
                "page": page,
                "limit": limit,
            },
        )

    @mcp.tool()
    async def add_comment(
        target_type: str,
        target_id: str,
        body: str,
    ) -> Any:
        """Post a comment on a directory or material."""
        return await client.post(
            "/comments",
            json={
                "target_type": target_type,
                "target_id": target_id,
                "body": body,
            },
            require_auth=True,
        )

    @mcp.tool()
    async def edit_comment(comment_id: str, body: str) -> Any:
        """Edit an existing comment."""
        return await client.patch(
            f"/comments/{comment_id}",
            json={"body": body},
            require_auth=True,
        )

    @mcp.tool()
    async def delete_comment(comment_id: str) -> Any:
        """Delete a comment."""
        return await client.delete(
            f"/comments/{comment_id}",
            require_auth=True,
        )

    # ------------------------------------------------------------------
    # Flags
    # ------------------------------------------------------------------

    @mcp.tool()
    async def list_flags(
        status: str | None = None,
        target_type: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> Any:
        """List content moderation flags with optional status and target type filters."""
        return await client.get(
            "/flags",
            params={
                "status": status,
                "targetType": target_type,
                "page": page,
                "limit": limit,
            },
            require_auth=True,
        )

    @mcp.tool()
    async def create_flag(
        target_type: str,
        target_id: str,
        reason: str,
        description: str | None = None,
    ) -> Any:
        """Flag a piece of content for moderation review."""
        payload = _compact(
            {
                "target_type": target_type,
                "target_id": target_id,
                "reason": reason,
                "description": description,
            }
        )
        return await client.post("/flags", json=payload, require_auth=True)

    @mcp.tool()
    async def update_flag(flag_id: str, status: str) -> Any:
        """Update the status of a moderation flag."""
        return await client.patch(
            f"/flags/{flag_id}",
            json={"status": status},
            require_auth=True,
        )

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    @mcp.tool()
    async def list_notifications(
        read: bool | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> Any:
        """List the authenticated user's notifications."""
        return await client.get(
            "/notifications",
            params={"read": read, "page": page, "limit": limit},
            require_auth=True,
        )

    @mcp.tool()
    async def get_unread_notifications_count() -> Any:
        """Get the count of unread notifications for the authenticated user."""
        return await client.get("/notifications/unread-count", require_auth=True)

    @mcp.tool()
    async def mark_notification_read(notification_id: str) -> Any:
        """Mark a single notification as read."""
        return await client.patch(
            f"/notifications/{notification_id}/read",
            require_auth=True,
        )

    @mcp.tool()
    async def mark_all_notifications_read() -> Any:
        """Mark all notifications as read."""
        return await client.post("/notifications/read-all", require_auth=True)

    # ------------------------------------------------------------------
    # Moderator content curation
    # ------------------------------------------------------------------

    @mcp.tool()
    async def moderator_list_directories() -> Any:
        """List directories for moderator management."""
        return await client.get("/moderator/directories", require_auth=True)

    @mcp.tool()
    async def moderator_list_featured() -> Any:
        """List featured items configured by moderators."""
        return await client.get("/moderator/featured", require_auth=True)

    @mcp.tool()
    async def moderator_create_featured(
        start_at: str,
        end_at: str,
        material_id: str | None = None,
        directory_id: str | None = None,
        title: str | None = None,
        description: str | None = None,
        priority: int = 0,
    ) -> Any:
        """Create a featured item entry (moderator)."""
        payload = _compact(
            {
                "start_at": start_at,
                "end_at": end_at,
                "material_id": material_id,
                "directory_id": directory_id,
                "title": title,
                "description": description,
                "priority": priority,
            }
        )
        return await client.post(
            "/moderator/featured",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def moderator_update_featured(
        featured_id: str,
        start_at: str | None = None,
        end_at: str | None = None,
        material_id: str | None = None,
        directory_id: str | None = None,
        title: str | None = None,
        description: str | None = None,
        priority: int | None = None,
    ) -> Any:
        """Update an existing featured item entry (moderator)."""
        payload = _compact(
            {
                "start_at": start_at,
                "end_at": end_at,
                "material_id": material_id,
                "directory_id": directory_id,
                "title": title,
                "description": description,
                "priority": priority,
            }
        )
        return await client.patch(
            f"/moderator/featured/{featured_id}",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def moderator_delete_featured(featured_id: str) -> Any:
        """Delete a featured item entry (moderator)."""
        return await client.delete(
            f"/moderator/featured/{featured_id}",
            require_auth=True,
        )

    @mcp.tool()
    async def moderator_get_stats() -> Any:
        """Retrieve moderator statistics."""
        return await client.get("/moderator/stats", require_auth=True)
