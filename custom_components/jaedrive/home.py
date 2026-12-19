"""Home in the car: exposed entities go to the JaeDrive car app, commands come back from it.

Flow (cloud/HOME_ASSISTANT_INTEGRATION.md §8 in the JaeDrive repository):
- the user picks the entities in the integration options (nothing is exposed by default);
- the whole list goes to the cloud at start-up and whenever it changes (PUT);
- state changes go only while a car is listening (`home_watch` event on the stream), at most one
  every HOME_MIN_INTERVAL seconds per entity, the last value wins (PATCH);
- a `command` event runs the matching service and reports the outcome.

Only entity id, name, domain, device class, state, unit and last change leave Home Assistant:
attributes can hold personal data.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import Context, Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from .api import JaeDriveApi, JaeDriveAuthError, JaeDriveError, JaeDriveScopeMissing, JaeDriveSubscriptionExpired
from .const import (
    CONF_EXPOSED,
    CONF_SCOPES,
    HOME_COMMAND_TIMEOUT,
    HOME_FLUSH_DELAY,
    HOME_MIN_INTERVAL,
    MAX_EXPOSED,
    COVER_DOMAINS,
    COVER_SERVICES,
    SCOPE_HOME,
    SWITCH_DOMAINS,
)

if TYPE_CHECKING:
    from .coordinator import JaeDriveConfigEntry

_LOGGER = logging.getLogger(__name__)


def service_for(entity_id: str, op: str) -> tuple[str, str] | None:
    """Service that carries out `op` on the entity, None if the car may not do it."""
    domain = entity_id.split(".", 1)[0]
    if domain in SWITCH_DOMAINS and op in ("turn_on", "turn_off", "toggle"):
        return domain, op
    if domain in ("script", "scene") and op == "press":
        return domain, "turn_on"
    if domain in ("button", "input_button") and op == "press":
        return domain, "press"
    if domain in COVER_DOMAINS and op in COVER_SERVICES:
        return domain, COVER_SERVICES[op]
    return None


def entity_payload(entity_id: str, state: State | None) -> dict[str, Any]:
    """An entity as the cloud receives it."""
    if state is None:
        return {"entityId": entity_id, "name": entity_id, "deviceClass": None, "state": "unavailable", "unit": None, "changedAt": None}
    return {
        "entityId": entity_id,
        "name": state.name,
        "deviceClass": state.attributes.get("device_class"),
        "state": state.state,
        "unit": state.attributes.get("unit_of_measurement"),
        "changedAt": state.last_changed.isoformat(),
    }


class HomeLink:
    """Exposed entities and commands for one JaeDrive account."""

    def __init__(self, hass: HomeAssistant, entry: JaeDriveConfigEntry, api: JaeDriveApi) -> None:
        self.hass = hass
        self.entry = entry
        self.api = api
        self.exposed: list[str] = list(entry.options.get(CONF_EXPOSED, []))[:MAX_EXPOSED]
        self.watching = False
        self._pending: dict[str, dict[str, Any]] = {}
        self._last_sent: dict[str, float] = {}
        self._unsubs: list[Callable[[], None]] = []
        self._cancel_flush: Callable[[], None] | None = None

    @property
    def has_scope(self) -> bool:
        return SCOPE_HOME in self.entry.data.get(CONF_SCOPES, [])

    async def async_start(self) -> None:
        if not self.has_scope:
            # Entities picked with a token from before "home in the car": ask for the new permission.
            if self.exposed:
                self.entry.async_start_reauth(self.hass)
            return
        if self.exposed:
            self._unsubs.append(async_track_state_change_event(self.hass, self.exposed, self._on_state_change))
        # Always, even with an empty list: it removes what was exposed before from the car.
        await self._send_all()

    async def async_options_updated(self) -> None:
        """New exposed list from the options: track it and send it."""
        exposed = list(self.entry.options.get(CONF_EXPOSED, []))[:MAX_EXPOSED]
        if exposed == self.exposed:
            return
        self.async_stop()
        self.exposed = exposed
        await self.async_start()

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._cancel_pending_flush()
        self._pending.clear()

    # --- states -------------------------------------------------------------------------

    def set_watching(self, active: bool) -> None:
        """A car started or stopped listening (or the stream dropped)."""
        if active == self.watching:
            return
        self.watching = active
        if not active:
            self._cancel_pending_flush()
            self._pending.clear()
            return
        if self.has_scope:
            # Fresh states for the car that just connected.
            self.entry.async_create_background_task(self.hass, self._send_all(), "jaedrive_home_send_all")

    async def _send_all(self) -> None:
        entities = [entity_payload(eid, self.hass.states.get(eid)) for eid in self.exposed]
        try:
            await self.api.put_entities(entities)
        except JaeDriveScopeMissing:
            self.entry.async_start_reauth(self.hass)
            return
        except (JaeDriveSubscriptionExpired, JaeDriveAuthError):
            return  # the coordinator already reports both
        except JaeDriveError as err:
            _LOGGER.debug("JaeDrive: exposed entities not sent: %s", err)
            return
        now = time.monotonic()
        for eid in self.exposed:
            self._last_sent[eid] = now

    @callback
    def _on_state_change(self, event: Event[EventStateChangedData]) -> None:
        if not self.watching:
            return
        eid = event.data["entity_id"]
        self._pending[eid] = entity_payload(eid, event.data["new_state"])
        self._schedule_flush(HOME_FLUSH_DELAY)

    def _schedule_flush(self, delay: float) -> None:
        if self._cancel_flush is not None:
            return
        self._cancel_flush = async_call_later(self.hass, delay, self._flush_cb)

    def _cancel_pending_flush(self) -> None:
        if self._cancel_flush is not None:
            self._cancel_flush()
            self._cancel_flush = None

    @callback
    def _flush_cb(self, _now: Any) -> None:
        self._cancel_flush = None
        self.entry.async_create_background_task(self.hass, self._flush(), "jaedrive_home_flush")

    async def _flush(self) -> None:
        if not self.watching or not self._pending:
            return
        now = time.monotonic()
        ready = [eid for eid in self._pending if now - self._last_sent.get(eid, 0) >= HOME_MIN_INTERVAL]
        batch = [self._pending.pop(eid) for eid in ready]
        for eid in ready:
            self._last_sent[eid] = now
        if self._pending:
            wait = min(HOME_MIN_INTERVAL - (now - self._last_sent.get(eid, 0)) for eid in self._pending)
            self._schedule_flush(max(wait, HOME_FLUSH_DELAY))
        if not batch:
            return
        try:
            await self.api.patch_entities(batch)
        except JaeDriveError as err:
            _LOGGER.debug("JaeDrive: state changes not sent: %s", err)

    # --- commands -----------------------------------------------------------------------

    def handle_command(self, payload: dict[str, Any]) -> None:
        self.entry.async_create_background_task(self.hass, self._run_command(payload), "jaedrive_home_command")

    async def _run_command(self, payload: dict[str, Any]) -> None:
        command_id = str(payload.get("id") or "")
        entity_id = str(payload.get("entityId") or "")
        op = str(payload.get("op") or "")
        if not command_id:
            return
        # The cloud checks it too; here because this is the house that decides (§8.7).
        service = service_for(entity_id, op) if entity_id in self.exposed else None
        if service is None:
            await self._report(command_id, False, "not_allowed")
            return
        try:
            async with asyncio.timeout(HOME_COMMAND_TIMEOUT):
                await self.hass.services.async_call(
                    service[0], service[1], {"entity_id": entity_id}, blocking=True, context=Context()
                )
        except TimeoutError:
            await self._report(command_id, False, "timeout")
            return
        except HomeAssistantError as err:
            await self._report(command_id, False, str(err) or type(err).__name__)
            return
        await self._report(command_id, True)

    async def _report(self, command_id: str, ok: bool, error: str | None = None) -> None:
        try:
            await self.api.command_result(command_id, ok, error)
        except JaeDriveError as err:
            _LOGGER.debug("JaeDrive: command result not sent: %s", err)

