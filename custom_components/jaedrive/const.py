"""JaeDrive integration constants."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "jaedrive"

DEFAULT_BASE_URL: Final = "https://jaedrive.com"
CONF_BASE_URL: Final = "base_url"
CONF_TOKEN: Final = "token"
CONF_ACCOUNT_ID: Final = "account_id"
CONF_SCOPES: Final = "scopes"

SCOPE_LOCATION: Final = "location:read"
# Home in the car (phase 2): exposed entities become JaeDrive buttons and automation actions.
SCOPE_HOME: Final = "home:link"
# Text messages on the car screen (notify.py).
SCOPE_NOTIFY: Final = "car:notify"
CONF_EXPOSED: Final = "exposed_entities"
MAX_EXPOSED: Final = 50

# What the car may do with each domain. Covers open, close and stop; locks and alarms are read only,
# for safety. Same table as the cloud (server/src/lib/haHome.ts).
SWITCH_DOMAINS: Final = ("light", "switch", "input_boolean", "fan")
BUTTON_DOMAINS: Final = ("script", "scene", "button", "input_button")
COVER_DOMAINS: Final = ("cover",)
READ_DOMAINS: Final = ("sensor", "binary_sensor", "lock", "alarm_control_panel")
EXPOSABLE_DOMAINS: Final = SWITCH_DOMAINS + BUTTON_DOMAINS + COVER_DOMAINS + READ_DOMAINS

# Car operation -> cover service.
COVER_SERVICES: Final = {"open": "open_cover", "close": "close_cover", "stop": "stop_cover"}

# State changes of one entity reach the cloud at most this often (the last value wins).
HOME_MIN_INTERVAL: Final = 5.0
# Changes are batched for this long before a request.
HOME_FLUSH_DELAY: Final = 1.0
# A command that has not finished by then is reported as failed (the car gives up after 10 s).
HOME_COMMAND_TIMEOUT: Final = 8.0

# The SSE stream carries the updates; polling is only a fallback.
FALLBACK_INTERVAL: Final = timedelta(hours=1)
STREAM_BACKOFF_MIN: Final = 5
STREAM_BACKOFF_MAX: Final = 300
# No data (not even the ": ping" every 30 s) for this long = dead connection.
STREAM_READ_TIMEOUT: Final = 150

PLANS_URL: Final = "https://jaedrive.com/plans"
ISSUE_SUBSCRIPTION: Final = "subscription_expired"
SIGNAL_TRIP_ENDED: Final = "jaedrive_trip_ended_{}"

# Where the cards and the dashboard strategy (frontend/) are served.
FRONTEND_URL: Final = "/jaedrive_static"
