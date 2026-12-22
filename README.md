# intellect-mcp

Model Context Protocol (MCP) server for **INTellect** (`https://intellect.clubcode.fr`), providing full content, file, folder, QCM, upload, pull-request, and community management directly from any MCP-compatible AI client.

## Features

- **Flexible authentication modes** (no profile/password editing):
  - **Unauthenticated / Guest mode** (default when no credentials are set): automatically obtains a Guest session via `POST /api/auth/guest` for public read access (browse, search, read materials, download files, versions, annotations, etc.).
  - **Password login**: log in via environment variables (`INTELLECT_EMAIL` / `INTELLECT_PASSWORD` or `LOGIN` / `PASSWORD`) or dynamically at runtime via `auth_login(email, password)`.
  - **Email code login**: call `auth_request_code(email)` to receive an 8-character code by email, then `auth_verify_code(email, code)` to authenticate.
  - Automatically refreshes expired access tokens.
- **107 MCP tools** covering the entire content management surface:
  - **Auth & Discovery (11)**: `auth_status`, `auth_login`, `auth_request_code`, `auth_verify_code`, `auth_guest`, `auth_logout`, `get_health`, `get_home`, `get_popular`, `get_leaderboard`, `search`
  - **Browse & Directories (14)**: `browse_root`, `browse_path`, `get_directory`, `get_directory_children`, `get_directory_path`, `get_directory_tree`, `resolve_directory_paths`, `check_directory_download`, `download_directory_zip`, `set_directory_color`, `set_directory_icon`, `like_directory`, `favourite_directory`, `unfavourite_directory`
  - **Materials (14)**: `get_material`, `get_material_text_content`, `save_material_text_content`, `get_material_download_url`, `download_material_file`, `list_material_attachments`, `list_material_versions`, `get_material_version`, `get_material_version_download_url`, `like_material`, `favourite_material`, `unfavourite_material`, `record_material_view`, `recalculate_material_thumbnail`
  - **Uploads & QCM (14)**: `get_upload_config`, `upload_file` (auto direct multipart or presigned PUT), `upload_text_as_file`, `upload_batch_zip`, `list_my_uploads`, `get_upload_status`, `get_upload_preview`, `cancel_upload`, `create_upload_group`, `get_qcm_limits`, `stage_qcm`, `get_staged_qcm`, `parse_moodle_xml`, `export_moodle_xml`
  - **Pull Requests & High-Level File/Folder/QCM Management (23)**:
    - High-level single-call tools: `create_directory`, `edit_directory` (rename/update), `delete_directory`, `move_item`, `create_material` (auto-uploads local file or text), `edit_material` (rename/update/replace file), `delete_material`, `create_qcm` (stages JSON + opens PR)
    - Full PR workflow: `create_pull_request` (atomic multi-op batches with `$temp_id` support), `list_pull_requests`, `count_pull_requests`, `list_pull_requests_for_item`, `get_pull_request`, `get_pull_request_diff`, `get_pull_request_preview`, `approve_pull_request`, `reject_pull_request`, `cancel_pull_request`, `revert_pull_request`, plus PR comment CRUD
  - **Collections, Annotations, Comments, Flags, Notifications & Moderator Curation (31)**: full CRUD for collections, annotations, comments, flags, notifications, read-only personal library (`get_my_favourites`, `get_my_saved_library`, `get_recently_viewed`), and moderator featured/stats endpoints.
- **Portable**: zero hardcoded local paths; runs anywhere with `uv` / `uvx`.

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/)

## Quick Start

### Run directly with `uvx` (from GitHub)

```bash
# Unauthenticated Guest mode (read-only)
uvx --from git+https://github.com/Flotealy/intellectMCP.git intellect-mcp

# Authenticated mode via environment variables
INTELLECT_EMAIL="you@example.com" INTELLECT_PASSWORD="your-password" \
  uvx --from git+https://github.com/Flotealy/intellectMCP.git intellect-mcp
```

### Run locally from a clone

```bash
git clone https://github.com/Flotealy/intellectMCP.git
cd intellectMCP
uv sync

# Optional: copy .env.example to .env and fill in credentials
cp .env.example .env

uv run intellect-mcp
```

### Transport options

```bash
uv run intellect-mcp --transport stdio            # default (MCP clients)
uv run intellect-mcp --transport streamable-http  # HTTP transport
uv run intellect-mcp --transport sse              # SSE transport
```

## MCP Client Configuration

### Guest mode (no credentials required)

```json
{
  "mcpServers": {
    "intellect": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/Flotealy/intellectMCP.git",
        "intellect-mcp"
      ]
    }
  }
}
```

### Authenticated mode (password login)

```json
{
  "mcpServers": {
    "intellect": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/Flotealy/intellectMCP.git",
        "intellect-mcp"
      ],
      "env": {
        "INTELLECT_BASE_URL": "https://intellect.clubcode.fr",
        "INTELLECT_EMAIL": "you@example.com",
        "INTELLECT_PASSWORD": "your-password"
      }
    }
  }
}
```

> Both `INTELLECT_EMAIL`/`INTELLECT_PASSWORD` and `LOGIN`/`PASSWORD` environment variable pairs are supported. You can also omit credentials at startup and call `auth_login` later during a session.

### Local clone configuration (Claude Desktop / Cursor / Antigravity)

```json
{
  "mcpServers": {
    "intellect": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/intellectMCP",
        "run",
        "intellect-mcp"
      ]
    }
  }
}
```

Or via the Antigravity CLI (`agy`):

```bash
# From local clone (uses .env in that folder if present)
agy mcp add intellect -- uv --directory /path/to/intellectMCP run intellect-mcp

# Or directly via uvx (Guest mode)
agy mcp add intellect -- uvx --from git+https://github.com/Flotealy/intellectMCP.git intellect-mcp
```

## Development & Testing

```bash
uv sync
uv run ruff check src/ tests/
uv run pytest -v
```

Unit tests use `httpx.MockTransport` and never mutate the live server. Live integration tests (`tests/test_live_integration.py`) perform read-only checks in both Guest mode and (if `.env` is present) Password mode.
