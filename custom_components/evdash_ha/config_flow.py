"""Config flow for evDash Kia/Hyundai."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_CAR_ID,
    CONF_CAR_NAME,
    CONF_MAX_CELLS,
    CONF_OTA_MANIFEST_URL,
    CONF_VIN,
    CONF_WEBHOOK_BATCH,
    CONF_WEBHOOK_TELEMETRY,
    DEFAULT_MAX_CELLS,
    DEFAULT_OTA_MANIFEST_URL,
    DEFAULT_WEBHOOK_BATCH,
    DEFAULT_WEBHOOK_TELEMETRY,
    DOMAIN,
)

CAR_ID_RE = re.compile(r"^[a-z0-9_]+$")


class EvDashConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for evDash Kia/Hyundai."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            car_id = user_input[CONF_CAR_ID].strip().lower()
            car_name = user_input[CONF_CAR_NAME].strip() or car_id.upper()
            vin = user_input.get(CONF_VIN, "").strip().upper()
            max_cells = int(user_input.get(CONF_MAX_CELLS, DEFAULT_MAX_CELLS))
            wh_tel = user_input.get(CONF_WEBHOOK_TELEMETRY, "").strip()
            wh_batch = user_input.get(CONF_WEBHOOK_BATCH, "").strip()
            ota_url = (
                user_input.get(CONF_OTA_MANIFEST_URL, "").strip()
                or DEFAULT_OTA_MANIFEST_URL
            )

            if not CAR_ID_RE.match(car_id):
                errors[CONF_CAR_ID] = "invalid_car_id"
            elif not wh_tel:
                errors[CONF_WEBHOOK_TELEMETRY] = "invalid_webhook"
            elif not wh_batch:
                errors[CONF_WEBHOOK_BATCH] = "invalid_webhook"
            else:
                await self.async_set_unique_id(f"{DOMAIN}_{car_id}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{car_name} ({car_id})",
                    data={
                        CONF_CAR_NAME: car_name,
                        CONF_CAR_ID: car_id,
                        CONF_VIN: vin,
                        CONF_MAX_CELLS: max_cells,
                        CONF_WEBHOOK_TELEMETRY: wh_tel,
                        CONF_WEBHOOK_BATCH: wh_batch,
                        CONF_OTA_MANIFEST_URL: ota_url,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_CAR_NAME, default="Kia EV9"): str,
                vol.Required(CONF_CAR_ID, default="ev9"): str,
                vol.Optional(CONF_VIN, default=""): str,
                vol.Required(CONF_MAX_CELLS, default=DEFAULT_MAX_CELLS): vol.All(
                    vol.Coerce(int), vol.Range(min=64, max=256)
                ),
                vol.Required(
                    CONF_WEBHOOK_TELEMETRY, default=DEFAULT_WEBHOOK_TELEMETRY
                ): str,
                vol.Required(CONF_WEBHOOK_BATCH, default=DEFAULT_WEBHOOK_BATCH): str,
                vol.Optional(
                    CONF_OTA_MANIFEST_URL, default=DEFAULT_OTA_MANIFEST_URL
                ): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow."""
        return EvDashOptionsFlow(config_entry)


class EvDashOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for evDash Kia/Hyundai."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage vehicle options."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_CAR_NAME: user_input[CONF_CAR_NAME].strip(),
                    CONF_VIN: user_input.get(CONF_VIN, "").strip().upper(),
                    CONF_MAX_CELLS: int(user_input[CONF_MAX_CELLS]),
                    CONF_OTA_MANIFEST_URL: (
                        user_input.get(CONF_OTA_MANIFEST_URL, "").strip()
                        or DEFAULT_OTA_MANIFEST_URL
                    ),
                },
            )

        cur_name = self._entry.options.get(
            CONF_CAR_NAME, self._entry.data.get(CONF_CAR_NAME, "")
        )
        cur_vin = self._entry.options.get(
            CONF_VIN, self._entry.data.get(CONF_VIN, "")
        )
        cur_cells = self._entry.options.get(
            CONF_MAX_CELLS, self._entry.data.get(CONF_MAX_CELLS, DEFAULT_MAX_CELLS)
        )
        cur_ota = self._entry.options.get(
            CONF_OTA_MANIFEST_URL,
            self._entry.data.get(CONF_OTA_MANIFEST_URL, DEFAULT_OTA_MANIFEST_URL),
        )

        schema = vol.Schema(
            {
                vol.Required(CONF_CAR_NAME, default=cur_name): str,
                vol.Optional(CONF_VIN, default=cur_vin): str,
                vol.Required(CONF_MAX_CELLS, default=cur_cells): vol.All(
                    vol.Coerce(int), vol.Range(min=64, max=256)
                ),
                vol.Optional(CONF_OTA_MANIFEST_URL, default=cur_ota): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
