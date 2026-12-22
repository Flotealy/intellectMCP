"""Async HTTP client and authentication manager for the INTellect API."""

from __future__ import annotations

import asyncio
import hashlib
import mimetypes
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

DEFAULT_BASE_URL = "https://intellect.clubcode.fr"
# Files larger than this threshold (bytes) use the presigned upload flow instead of direct multipart.
PRESIGNED_UPLOAD_THRESHOLD = 10 * 1024 * 1024  # 10 MiB


class IntellectAPIError(Exception):
    """Raised when the INTellect API returns an error response."""

    def __init__(
        self,
        status_code: int,
        message: str,
        *,
        error_code: str | None = None,
        details: Any = None,
    ) -> None:
        self.status_code = status_code
        self.message = message
        self.error_code = error_code
        self.details = details
        prefix = f"HTTP {status_code}"
        if error_code:
            prefix += f" [{error_code}]"
        super().__init__(f"{prefix}: {message}")


@dataclass
class SessionState:
    """In-memory session metadata (never stores raw passwords)."""

    mode: str = "none"  # "none" | "guest" | "authenticated"
    access_token: str | None = None
    user: dict[str, Any] | None = field(default=None)

    @property
    def is_authenticated(self) -> bool:
        return self.mode == "authenticated" and bool(self.access_token)

    @property
    def is_guest(self) -> bool:
        return self.mode == "guest" and bool(self.access_token)


class IntellectClient:
    """Async client for INTellect supporting Guest (unauthenticated) and Password login."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        email: str | None = None,
        password: str | None = None,
        timeout: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        resolved_base = (
            base_url
            or os.environ.get("INTELLECT_BASE_URL")
            or DEFAULT_BASE_URL
        ).rstrip("/")
        if resolved_base.endswith("/api"):
            self.origin_url = resolved_base[:-4]
            self.api_base_url = resolved_base
        else:
            self.origin_url = resolved_base
            self.api_base_url = f"{resolved_base}/api"

        self._configured_email = (
            email
            if email is not None
            else (os.environ.get("INTELLECT_EMAIL") or os.environ.get("LOGIN") or "").strip()
            or None
        )
        self._configured_password = (
            password
            if password is not None
            else (os.environ.get("INTELLECT_PASSWORD") or os.environ.get("PASSWORD") or "").strip()
            or None
        )

        self._timeout = timeout
        self._transport = transport
        self._http: httpx.AsyncClient | None = None
        self._auth_lock = asyncio.Lock()
        self.session = SessionState()

    def _get_http(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                base_url=self.api_base_url,
                timeout=self._timeout,
                follow_redirects=True,
                transport=self._transport,
                headers={"User-Agent": "intellect-mcp/0.1.0"},
            )
        return self._http

    async def aclose(self) -> None:
        if self._http is not None and not self._http.is_closed:
            await self._http.aclose()
        self._http = None

    # ------------------------------------------------------------------
    # Authentication (Guest, Email+Password, and Email OTP code)
    # ------------------------------------------------------------------

    def status(self) -> dict[str, Any]:
        """Return safe session status without exposing secrets or raw tokens."""
        user_summary = None
        if self.session.user:
            user_summary = {
                k: self.session.user.get(k)
                for k in ("id", "email", "display_name", "role")
                if k in self.session.user
            }
        return {
            "base_url": self.origin_url,
            "mode": self.session.mode,
            "authenticated": self.session.is_authenticated,
            "guest": self.session.is_guest,
            "has_configured_credentials": bool(
                self._configured_email and self._configured_password
            ),
            "user": user_summary,
        }

    async def login(self, email: str, password: str) -> dict[str, Any]:
        """Authenticate using email + password (POST /api/auth/login)."""
        if not email or not password:
            raise IntellectAPIError(400, "Both email and password are required.")

        async with self._auth_lock:
            http = self._get_http()
            http.cookies.clear()
            resp = await http.post(
                "/auth/login",
                json={"email": email, "password": password},
            )
            data = self._parse_json_or_raise(resp)
            token = data.get("access_token")
            if not token:
                raise IntellectAPIError(500, "Login response did not include an access_token.")
            self.session = SessionState(
                mode="authenticated",
                access_token=token,
                user=data.get("user"),
            )
            # Remember credentials in memory for automatic re-login if refresh token expires.
            self._configured_email = email
            self._configured_password = password
            return self.status()

    async def request_login_code(self, email: str) -> dict[str, Any]:
        """Request an 8-character login code sent by email (POST /api/auth/request-code)."""
        cleaned_email = email.strip()
        if not cleaned_email:
            raise IntellectAPIError(400, "Email is required.")

        http = self._get_http()
        resp = await http.post("/auth/request-code", json={"email": cleaned_email})
        return self._parse_json_or_raise(resp)

    async def verify_login_code(self, email: str, code: str) -> dict[str, Any]:
        """Verify an email login code and start an authenticated session (POST /api/auth/verify-code)."""
        cleaned_email = email.strip()
        normalized_code = code.strip().upper().replace("-", "").replace(" ", "")
        if not cleaned_email or not normalized_code:
            raise IntellectAPIError(400, "Both email and verification code are required.")

        async with self._auth_lock:
            http = self._get_http()
            http.cookies.clear()
            resp = await http.post(
                "/auth/verify-code",
                json={"email": cleaned_email, "code": normalized_code},
            )
            data = self._parse_json_or_raise(resp)
            token = data.get("access_token")
            if not token:
                raise IntellectAPIError(
                    500, "Verify-code response did not include an access_token."
                )
            self.session = SessionState(
                mode="authenticated",
                access_token=token,
                user=data.get("user"),
            )
            self._configured_email = cleaned_email
            self._configured_password = None
            return self.status()

    async def use_guest(self) -> dict[str, Any]:
        """Start an unauthenticated Guest session (POST /api/auth/guest)."""
        async with self._auth_lock:
            await self._start_guest_locked()
            return self.status()

    async def _start_guest_locked(self) -> None:
        http = self._get_http()
        http.cookies.clear()
        resp = await http.post("/auth/guest")
        data = self._parse_json_or_raise(resp)
        token = data.get("access_token")
        if not token:
            raise IntellectAPIError(500, "Guest session response did not include an access_token.")
        self.session = SessionState(
            mode="guest",
            access_token=token,
            user=data.get("user"),
        )

    async def logout(self) -> dict[str, Any]:
        """Log out current session and clear cookies/tokens."""
        async with self._auth_lock:
            http = self._get_http()
            if self.session.access_token:
                try:
                    await http.post(
                        "/auth/logout",
                        headers={"Authorization": f"Bearer {self.session.access_token}"},
                    )
                except httpx.HTTPError:
                    pass
            http.cookies.clear()
            self.session = SessionState()
            return self.status()

    async def ensure_session(self) -> None:
        """Lazily initialize a session (password login if configured, else guest)."""
        if self.session.access_token:
            return
        async with self._auth_lock:
            if self.session.access_token:
                return
            if self._configured_email and self._configured_password:
                http = self._get_http()
                http.cookies.clear()
                resp = await http.post(
                    "/auth/login",
                    json={
                        "email": self._configured_email,
                        "password": self._configured_password,
                    },
                )
                data = self._parse_json_or_raise(resp)
                token = data.get("access_token")
                if not token:
                    raise IntellectAPIError(500, "Login response did not include an access_token.")
                self.session = SessionState(
                    mode="authenticated",
                    access_token=token,
                    user=data.get("user"),
                )
            else:
                await self._start_guest_locked()

    async def _refresh_or_reauth(self) -> bool:
        """Attempt token refresh via /auth/refresh, falling back to re-login or guest."""
        async with self._auth_lock:
            http = self._get_http()
            prev_mode = self.session.mode
            try:
                resp = await http.post("/auth/refresh")
                if resp.status_code == 200:
                    data = resp.json()
                    token = data.get("access_token")
                    if token:
                        self.session.access_token = token
                        if "user" in data:
                            self.session.user = data["user"]
                        return True
            except (httpx.HTTPError, ValueError):
                pass  # Fall through to full re-login / guest session below.

            if prev_mode == "authenticated" and self._configured_email and self._configured_password:
                http.cookies.clear()
                resp = await http.post(
                    "/auth/login",
                    json={
                        "email": self._configured_email,
                        "password": self._configured_password,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    token = data.get("access_token")
                    if token:
                        self.session = SessionState(
                            mode="authenticated",
                            access_token=token,
                            user=data.get("user"),
                        )
                        return True
                return False

            if prev_mode in ("guest", "none"):
                try:
                    await self._start_guest_locked()
                    return True
                except (httpx.HTTPError, IntellectAPIError, ValueError):
                    return False

            return False

    # ------------------------------------------------------------------
    # Core HTTP request helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _clean_params(params: dict[str, Any] | None) -> dict[str, Any] | None:
        if not params:
            return None
        return {k: v for k, v in params.items() if v is not None}

    @staticmethod
    def _raise_for_response(resp: httpx.Response) -> None:
        error_code: str | None = None
        details: Any = None
        message = resp.reason_phrase or "Request failed"
        try:
            body = resp.json()
            if isinstance(body, dict):
                error_code = body.get("error_code")
                message = (
                    body.get("error_message")
                    or (body.get("detail") if isinstance(body.get("detail"), str) else None)
                    or message
                )
                details = body.get("detail") if not isinstance(body.get("detail"), str) else body
            else:
                details = body
                message = str(body)
        except ValueError:
            text = resp.text.strip()
            if text:
                message = text[:500]
        raise IntellectAPIError(
            resp.status_code,
            message,
            error_code=error_code,
            details=details,
        )

    def _parse_json_or_raise(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            self._raise_for_response(resp)
        if resp.status_code == 204 or not resp.content:
            return {"ok": True}
        content_type = resp.headers.get("content-type", "")
        if "json" in content_type:
            return resp.json()
        return {"text": resp.text}

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        content: bytes | str | None = None,
        files: Any = None,
        headers: dict[str, str] | None = None,
        require_auth: bool = False,
        skip_session: bool = False,
        raw: bool = False,
    ) -> Any:
        """Perform an API request with automatic session init and 401 refresh."""
        if not skip_session:
            await self.ensure_session()

        if require_auth and not self.session.is_authenticated:
            raise IntellectAPIError(
                401,
                "This operation requires an authenticated user account. "
                "Call `auth_login` (email + password) or `auth_request_code` + `auth_verify_code` "
                "(email code), or set INTELLECT_EMAIL and INTELLECT_PASSWORD in the environment.",
            )

        http = self._get_http()
        cleaned_params = self._clean_params(params)

        for attempt in range(2):
            req_headers = dict(headers or {})
            if not skip_session and self.session.access_token:
                req_headers.setdefault(
                    "Authorization", f"Bearer {self.session.access_token}"
                )

            resp = await http.request(
                method,
                path,
                params=cleaned_params,
                json=json,
                content=content,
                files=files,
                headers=req_headers,
            )

            if resp.status_code == 401 and not skip_session and attempt == 0:
                refreshed = await self._refresh_or_reauth()
                if refreshed:
                    continue

            if raw:
                if resp.status_code >= 400:
                    self._raise_for_response(resp)
                return resp

            return self._parse_json_or_raise(resp)

        raise IntellectAPIError(401, "Authentication failed after retry.")

    async def get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        require_auth: bool = False,
        skip_session: bool = False,
    ) -> Any:
        return await self.request(
            "GET",
            path,
            params=params,
            require_auth=require_auth,
            skip_session=skip_session,
        )

    async def post(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        content: bytes | str | None = None,
        files: Any = None,
        headers: dict[str, str] | None = None,
        require_auth: bool = False,
        skip_session: bool = False,
    ) -> Any:
        return await self.request(
            "POST",
            path,
            params=params,
            json=json,
            content=content,
            files=files,
            headers=headers,
            require_auth=require_auth,
            skip_session=skip_session,
        )

    async def put(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        require_auth: bool = False,
    ) -> Any:
        return await self.request(
            "PUT", path, params=params, json=json, require_auth=require_auth
        )

    async def patch(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        require_auth: bool = False,
    ) -> Any:
        return await self.request(
            "PATCH", path, params=params, json=json, require_auth=require_auth
        )

    async def delete(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        require_auth: bool = False,
    ) -> Any:
        return await self.request(
            "DELETE", path, params=params, require_auth=require_auth
        )

    async def get_raw(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        require_auth: bool = False,
    ) -> httpx.Response:
        return await self.request(
            "GET", path, params=params, require_auth=require_auth, raw=True
        )

    # ------------------------------------------------------------------
    # Upload helpers (supports both direct multipart and presigned PUT)
    # ------------------------------------------------------------------

    async def upload_bytes(
        self,
        data: bytes,
        filename: str,
        *,
        mime_type: str | None = None,
        force_presigned: bool = False,
    ) -> dict[str, Any]:
        """Upload raw bytes to INTellect and return normalized upload metadata."""
        guessed_mime = (
            mime_type
            or mimetypes.guess_type(filename)[0]
            or "application/octet-stream"
        )
        sha256_hex = hashlib.sha256(data).hexdigest()
        size = len(data)

        if force_presigned or size > PRESIGNED_UPLOAD_THRESHOLD:
            init_resp = await self.post(
                "/upload/init",
                json={
                    "filename": filename,
                    "size": size,
                    "mime_type": guessed_mime,
                    "sha256": sha256_hex,
                },
                require_auth=True,
            )
            presigned_url = init_resp.get("presigned_url") or init_resp.get("url")
            upload_id = init_resp.get("upload_id")
            quarantine_key = init_resp.get("quarantine_key") or init_resp.get("file_key")
            if not presigned_url or not upload_id or not quarantine_key:
                raise IntellectAPIError(
                    500,
                    f"Unexpected /upload/init response: {init_resp}",
                )
            async with httpx.AsyncClient(timeout=max(self._timeout, 300.0)) as put_client:
                put_resp = await put_client.put(
                    presigned_url,
                    content=data,
                    headers={"Content-Type": guessed_mime},
                )
                if put_resp.status_code >= 400:
                    raise IntellectAPIError(
                        put_resp.status_code,
                        f"Presigned PUT failed: {put_resp.text[:300]}",
                    )
            complete_resp = await self.post(
                "/upload/complete",
                json={
                    "quarantine_key": quarantine_key,
                    "upload_id": upload_id,
                },
                require_auth=True,
            )
            file_key = complete_resp.get("file_key") or quarantine_key
            return {
                "file_key": file_key,
                "file_name": filename,
                "file_size": size,
                "file_mime_type": guessed_mime,
                "content_sha256": sha256_hex,
                "upload_response": complete_resp,
            }

        resp = await self.post(
            "/upload",
            files={"file": (filename, data, guessed_mime)},
            require_auth=True,
        )
        file_key = resp.get("file_key") or resp.get("key")
        return {
            "file_key": file_key,
            "file_name": resp.get("file_name") or filename,
            "file_size": resp.get("file_size") or size,
            "file_mime_type": resp.get("file_mime_type") or guessed_mime,
            "content_sha256": resp.get("content_sha256") or resp.get("sha256") or sha256_hex,
            "upload_response": resp,
        }

    async def upload_local_file(
        self,
        file_path: str | Path,
        *,
        filename: str | None = None,
        mime_type: str | None = None,
        force_presigned: bool = False,
    ) -> dict[str, Any]:
        """Read a local file and upload it to INTellect."""
        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Local file not found: {path}")
        data = path.read_bytes()
        return await self.upload_bytes(
            data,
            filename or path.name,
            mime_type=mime_type,
            force_presigned=force_presigned,
        )
