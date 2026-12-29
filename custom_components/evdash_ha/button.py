"""Button entity for clearing stored DTC codes in evDash Kia/Hyundai."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_CAR_ID, DOMAIN
from .coordinator import EvDashVehicleStore


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up evDash Kia/Hyundai clear-DTC button."""
    car_id = entry.data[CONF_CAR_ID]
    store: EvDashVehicleStore = hass.data[DOMAIN]["vehicles"][car_id]
    async_add_entities([EvDashClearDtcButton(store)])


class EvDashClearDtcButton(ButtonEntity):
    """Button that clears stored DTC entries for the vehicle."""

    _attr_has_entity_name = False
    _attr_icon = "mdi:eraser"

    def __init__(self, store: EvDashVehicleStore) -> None:
        self._store = store
        self.entity_id = f"button.evdash_{store.car_id}_vymazat_dtc"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_vymazat_dtc"
        self._attr_name = f"evDash {store.car_name} vymazat DTC"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, store.car_id)},
            name=f"evDash {store.car_name}",
            manufacturer="evDash Kia/Hyundai",
            model="M5Stack CoreS3 OBD2",
        )

    async def async_press(self) -> None:
        self._store.clear_dtc()
