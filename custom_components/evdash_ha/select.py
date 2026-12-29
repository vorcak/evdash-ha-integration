"""Select entity for choosing stored evDash Kia/Hyundai trips."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_CAR_ID, DOMAIN, SIGNAL_VEHICLE_UPDATE
from .coordinator import EvDashVehicleStore


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up evDash Kia/Hyundai trip selector."""
    car_id = entry.data[CONF_CAR_ID]
    store: EvDashVehicleStore = hass.data[DOMAIN]["vehicles"][car_id]
    async_add_entities([EvDashTripSelect(store)])


class EvDashTripSelect(SelectEntity):
    """Select which stored trip is exposed in sensor.<car_id>_vybrana_jazda."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_icon = "mdi:format-list-bulleted"

    def __init__(self, store: EvDashVehicleStore) -> None:
        self._store = store
        self.entity_id = f"select.{store.car_id}_vybrana_jazda"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_vybrana_jazda_select"
        self._attr_name = f"{store.car_name} výběr jízdy"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, store.car_id)},
            name=f"evDash {store.car_name}",
            manufacturer="evDash Kia/Hyundai",
            model="M5Stack CoreS3 OBD2",
        )

    @property
    def options(self) -> list[str]:
        return self._store.get_trip_labels() or ["Žádné jízdy"]

    @property
    def current_option(self) -> str | None:
        trip = self._store.get_selected_trip()
        if trip is None:
            return "Žádné jízdy"
        return str(trip.get("label", ""))

    async def async_select_option(self, option: str) -> None:
        if option != "Žádné jízdy":
            self._store.select_trip(option)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_VEHICLE_UPDATE.format(self._store.car_id),
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
