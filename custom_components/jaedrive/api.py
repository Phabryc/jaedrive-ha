"""JaeDrive cloud client: guided link, car state, SSE stream and home entities for the car."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
import json
from typing import Any

import aiohttp

from .const import STREAM_READ_TIMEOUT


class JaeDriveError(Exception):
    """Generic error (network, unexpected response)."""


class JaeDriveAuthError(JaeDriveError):
    """Invalid or revoked token (401): a new link is needed."""


class JaeDriveScopeMissing(JaeDriveError):
    """The token was authorized without the permission needed (403 SCOPE_MISSING): reauth needed."""


class JaeDriveRateLimited(JaeDriveError):
    """Too many requests (429)."""


class JaeDriveSubscriptionExpired(JaeDriveError):
    """Cloud subscription not active (402): the token is still valid."""

    def __init__(self, subscription: dict[str, Any]) -> None:
        super().__init__("subscription expired")
        self.subscription = subscription


async def link_start(session: aiohttp.ClientSession, base_url: str, instance_name: str) -> dict[str, Any]:
    """Open a link request; returns the deviceCode and the link for the user."""
    try:
        async with session.post(
            f"{base_url}/api/ha/link/start",
            json={"instanceName": instance_name},
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status != 200:
                raise JaeDriveError(f"link start: HTTP {resp.status}")
            return await resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        raise JaeDriveError(str(err)) from err


async def link_poll(session: aiohttp.ClientSession, base_url: str, device_code: str) -> dict[str, Any]:
    """One poll request: status = pending | approved | denied | expired | consumed | invalid."""
    try:
        async with session.post(
            f"{base_url}/api/ha/link/poll",
            json={"deviceCode": device_code},
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status == 404:
                return {"status": "invalid"}
            if resp.status == 429:
                return {"status": "pending"}
            if resp.status != 200:
                raise JaeDriveError(f"link poll: HTTP {resp.status}")
            return await resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        raise JaeDriveError(str(err)) from err


class JaeDriveApi:
    """Calls authenticated with the jdh_ token."""

    def __init__(self, session: aiohttp.ClientSession, base_url: str, token: str) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"}

    async def get_state(self) -> dict[str, Any]:
        """Full state of every car."""
        return await self._get_json("/api/ha/v1/state")

    async def get_subscription(self) -> dict[str, Any]:
        """Subscription state: answers even when the subscription has expired."""
        return await self._get_json("/api/ha/v1/subscription")

    async def put_entities(self, entities: list[dict[str, Any]]) -> dict[str, Any]:
        """Whole exposed list with current states: replaces the previous one in the cloud."""
        return await self._send("PUT", "/api/ha/v1/entities", {"entities": entities})

    async def patch_entities(self, entities: list[dict[str, Any]]) -> dict[str, Any]:
        """State changes of exposed entities."""
        return await self._send("PATCH", "/api/ha/v1/entities", {"entities": entities})

    async def command_result(self, command_id: str, ok: bool, error: str | None = None) -> None:
        """Outcome of a command received on the stream."""
        body: dict[str, Any] = {"ok": ok}
        if error:
            body["error"] = error[:200]
        await self._send("POST", f"/api/ha/v1/commands/{command_id}/result", body)

    async def send_message(self, vehicle_id: str, message: str, title: str | None = None) -> dict[str, Any]:
        """Text shown on the car screen; `delivered` tells if the car was listening."""
        # The cloud shortens the text to what the screen shows; the cut here only keeps it accepted.
        body: dict[str, Any] = {"vehicleId": vehicle_id, "message": message[:1000]}
        if title:
            body["title"] = title[:200]
        return await self._send("POST", "/api/ha/v1/messages", body)

    async def _send(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            async with self._session.request(
                method,
                f"{self._base_url}{path}",
                headers=self._headers,
                json=body,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status == 401:
                    raise JaeDriveAuthError("token rejected")
                if resp.status == 402:
                    data = await resp.json(content_type=None)
                    raise JaeDriveSubscriptionExpired(data.get("subscription") or {})
                if resp.status == 403:
                    data = await resp.json(content_type=None)
                    if data.get("error") == "SCOPE_MISSING":
                        raise JaeDriveScopeMissing(f"{path}: permission not granted")
                    raise JaeDriveError(f"{path}: HTTP 403 {data.get('error')}")
                if resp.status == 429:
                    raise JaeDriveRateLimited(f"{path}: HTTP 429")
                if resp.status == 204:
                    return {}
                if resp.status != 200:
                    raise JaeDriveError(f"{path}: HTTP {resp.status}")
                return await resp.json()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise JaeDriveError(str(err)) from err

    async def _get_json(self, path: str) -> dict[str, Any]:
        try:
            async with self._session.get(
                f"{self._base_url}{path}",
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status == 401:
                    raise JaeDriveAuthError("token rejected")
                if resp.status == 402:
                    body = await resp.json(content_type=None)
                    raise JaeDriveSubscriptionExpired(body.get("subscription") or {})
                if resp.status != 200:
                    raise JaeDriveError(f"{path}: HTTP {resp.status}")
                return await resp.json()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise JaeDriveError(str(err)) from err

    async def events(self) -> AsyncIterator[tuple[str, Any]]:
        """Read the SSE stream and yield (event, data) while the connection holds.

        Minimal parser: `event:` and `data:` lines, empty line = end of event, `:` = comment
        (the server keepalive). A silence longer than STREAM_READ_TIMEOUT closes it.
        """
        try:
            async with self._session.get(
                f"{self._base_url}/api/ha/v1/events",
                headers={**self._headers, "Accept": "text/event-stream"},
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=20, sock_read=STREAM_READ_TIMEOUT),
            ) as resp:
                if resp.status == 401:
                    raise JaeDriveAuthError("token rejected")
                if resp.status != 200:
                    raise JaeDriveError(f"events: HTTP {resp.status}")
                event = "message"
                data_lines: list[str] = []
                async for raw in resp.content:
                    line = raw.decode("utf-8").rstrip("\r\n")
                    if not line:
                        if data_lines:
                            try:
                                payload = json.loads("\n".join(data_lines))
                            except ValueError:
                                payload = None
                            yield event, payload
                        event, data_lines = "message", []
                        continue
                    if line.startswith(":"):
                        continue
                    field, _, value = line.partition(":")
                    value = value.removeprefix(" ")
                    if field == "event":
                        event = value
                    elif field == "data":
                        data_lines.append(value)
        except (aiohttp.ClientError, TimeoutError, asyncio.IncompleteReadError) as err:
            raise JaeDriveError(str(err)) from err
