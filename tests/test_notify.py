"""Text messages on the car screen."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.jaedrive.api import JaeDriveError, JaeDriveRateLimited, JaeDriveScopeMissing, JaeDriveSubscriptionExpired
from custom_components.jaedrive.const import CONF_SCOPES, DOMAIN, SCOPE_NOTIFY

from .conftest import VEHICLE_ID

ENTITY = "notify.jaedrive_message"


async def _setup(hass: HomeAssistant, config_entry: MockConfigEntry, scopes: list[str]) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data={**config_entry.data, CONF_SCOPES: scopes},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _send(hass: HomeAssistant, **data: str) -> None:
    await hass.services.async_call("notify", "send_message", {"entity_id": ENTITY, **data}, blocking=True)


async def test_no_permission_no_entity(hass: HomeAssistant, config_entry, mock_api) -> None:
    await _setup(hass, config_entry, ["vehicles:read", "home:link"])
    assert hass.states.get(ENTITY) is None


async def test_message_reaches_the_cloud(hass: HomeAssistant, config_entry, mock_api) -> None:
    await _setup(hass, config_entry, ["vehicles:read", SCOPE_NOTIFY])
    assert hass.states.get(ENTITY) is not None
    await _send(hass, message="The washing machine is done", title="Home")
    mock_api.send_message.assert_awaited_once_with(VEHICLE_ID, "The washing machine is done", "Home")


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (JaeDriveScopeMissing("x"), "message_not_allowed"),
        (JaeDriveSubscriptionExpired({}), "message_subscription"),
        (JaeDriveRateLimited("x"), "message_too_many"),
        (JaeDriveError("x"), "message_failed"),
    ],
)
async def test_errors_are_explained(hass: HomeAssistant, config_entry, mock_api, error, key) -> None:
    await _setup(hass, config_entry, ["vehicles:read", SCOPE_NOTIFY])
    mock_api.send_message.side_effect = error
    with pytest.raises(HomeAssistantError) as err:
        await _send(hass, message="Hi")
    assert err.value.translation_key == key
