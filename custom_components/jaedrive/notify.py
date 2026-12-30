"""Text messages on the car screen, as a notify entity per car.

Text only: nothing on the car can be controlled. The entity exists only if "messages in the car" was
granted on the JaeDrive website. A message waits up to two minutes for the car, then it is discarded.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import JaeDriveError, JaeDriveRateLimited, JaeDriveScopeMissing, JaeDriveSubscriptionExpired
from .const import CONF_SCOPES, DOMAIN, SCOPE_NOTIFY
from .coordinator import JaeDriveConfigEntry
from .entity import JaeDriveVehicleEntity, track_vehicles

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JaeDriveConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    if SCOPE_NOTIFY not in entry.data.get(CONF_SCOPES, []):
        return
    coordinator = entry.runtime_data

    def build(vehicle_id: str, vehicle: dict[str, Any]) -> list[JaeDriveMessage]:
        return [JaeDriveMessage(coordinator, vehicle_id, "message")]

    entry.async_on_unload(track_vehicles(coordinator, async_add_entities, build))


class JaeDriveMessage(JaeDriveVehicleEntity, NotifyEntity):
    _platform_domain = "notify"
    _attr_translation_key = "message"
    _attr_supported_features = NotifyEntityFeature.TITLE

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        try:
            await self.coordinator.api.send_message(self.vehicle_id, message, title)
        except JaeDriveScopeMissing as err:
            raise _error("message_not_allowed") from err
        except JaeDriveSubscriptionExpired as err:
            raise _error("message_subscription") from err
        except JaeDriveRateLimited as err:
            raise _error("message_too_many") from err
        except JaeDriveError as err:
            raise _error("message_failed", error=str(err)) from err


def _error(key: str, **placeholders: str) -> HomeAssistantError:
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key, translation_placeholders=placeholders or None)
