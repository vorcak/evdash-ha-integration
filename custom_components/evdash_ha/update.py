"""Firmware OTA update entity for evDash M5Stack CoreS3."""

from __future__ import annotations

from datetime import timedelta
import hashlib
import json
import logging
import os
from typing import Any

from aiohttp import ClientTimeout

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.network import get_url

from .const import DEFAULT_OTA_MANIFEST_URL, DOMAIN, SIGNAL_OTA_UPDATE

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(hours=6)
OTA_LOCAL_DIR = "/config/www/ota"
OTA_LOCAL_BIN = f"{OTA_LOCAL_DIR}/ha_firmware.bin"
OTA_LOCAL_MANIFEST = f"{OTA_LOCAL_DIR}/version.json"


def _read_local_manifest() -> dict[str, Any] | None:
    try:
        with open(OTA_LOCAL_MANIFEST, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _write_local_ota_files(bin_bytes: bytes, manifest: dict[str, Any]) -> None:
    os.makedirs(OTA_LOCAL_DIR, exist_ok=True)
    bin_tmp = OTA_LOCAL_BIN + ".tmp"
    man_tmp = OTA_LOCAL_MANIFEST + ".tmp"
    with open(bin_tmp, "wb") as f:
        f.write(bin_bytes)
    with open(man_tmp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    os.replace(bin_tmp, OTA_LOCAL_BIN)
    os.replace(man_tmp, OTA_LOCAL_MANIFEST)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the single global M5Stack CoreS3 firmware update entity."""
    data = hass.data.setdefault(DOMAIN, {})
    if data.get("update_created"):
        return
    data["update_created"] = True
    async_add_entities([EvDashM5FirmwareUpdateEntity(hass)], update_before_add=True)


class EvDashM5FirmwareUpdateEntity(UpdateEntity):
    """Checks upstream GitHub OTA manifest and stages verified firmware in /config/www/ota."""

    _attr_has_entity_name = False
    _attr_should_poll = True
    _attr_title = "evDash M5Stack CoreS3 Firmware"
    _attr_release_url = "https://github.com/vorcak/evdash-ha-integration/releases"
    _attr_supported_features = (
        UpdateEntityFeature.INSTALL | UpdateEntityFeature.RELEASE_NOTES
    )
    _attr_icon = "mdi:chip"

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.entity_id = "update.evdash_m5_firmware"
        self._attr_unique_id = f"{DOMAIN}_m5_firmware_update"
        self._attr_name = "evDash M5Stack CoreS3 Firmware"

        self._installed_version: str | None = None
        self._installed_build: int = 0
        self._latest_version: str | None = None
        self._latest_build: int = 0
        self._latest_sha256: str = ""
        self._latest_size: int = 0
        self._latest_url: str = ""
        self._latest_notes: str = ""
        self._last_error: str | None = None

    @property
    def _manifest_url(self) -> str:
        return (
            self.hass.data.get(DOMAIN, {}).get("ota_manifest_url")
            or DEFAULT_OTA_MANIFEST_URL
        )

    @property
    def installed_version(self) -> str | None:
        return self._installed_version

    @property
    def latest_version(self) -> str | None:
        return self._latest_version

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "manifest_url": self._manifest_url,
            "installed_build": self._installed_build,
            "latest_build": self._latest_build,
            "firmware_size": self._latest_size,
            "sha256": self._latest_sha256,
            "last_error": self._last_error,
            "local_mirror_path": OTA_LOCAL_DIR,
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_OTA_UPDATE,
                self._handle_config_update,
            )
        )

    @callback
    def _handle_config_update(self) -> None:
        self.hass.async_create_task(self.async_update_ha_state(force_refresh=True))

    async def async_update(self) -> None:
        """Fetch local and upstream OTA manifests."""
        local = await self.hass.async_add_executor_job(_read_local_manifest)
        if local:
            self._installed_version = str(local.get("version") or "") or None
            try:
                self._installed_build = int(local.get("build") or 0)
            except (TypeError, ValueError):
                self._installed_build = 0

        if not self._installed_version:
            vehicles = self.hass.data.get(DOMAIN, {}).get("vehicles", {})
            for store in vehicles.values():
                fw_ver = store.data.get("fwVersion")
                if fw_ver:
                    self._installed_version = str(fw_ver)
                    try:
                        self._installed_build = int(store.data.get("fwBuild") or 0)
                    except (TypeError, ValueError):
                        self._installed_build = 0
                    break

        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                self._manifest_url, timeout=ClientTimeout(total=15)
            ) as resp:
                if resp.status == 404:
                    _LOGGER.debug(
                        "evDash public OTA manifest not published yet (%s returned 404)",
                        self._manifest_url,
                    )
                    self._last_error = None
                    return
                if resp.status != 200:
                    self._last_error = f"HTTP {resp.status}"
                    _LOGGER.warning(
                        "Failed to fetch evDash OTA manifest from %s: HTTP %s",
                        self._manifest_url,
                        resp.status,
                    )
                    return
                remote = await resp.json(content_type=None)
        except Exception as exc:  # noqa: BLE001
            self._last_error = str(exc)
            _LOGGER.warning("Error checking evDash OTA manifest: %s", exc)
            return

        if not isinstance(remote, dict):
            self._last_error = "Invalid manifest JSON"
            return

        r_ver = str(remote.get("version") or "").strip()
        r_sha = str(remote.get("sha256") or "").strip().lower()
        r_url = str(remote.get("url") or "").strip()
        r_notes = str(remote.get("notes") or "").strip()
        try:
            r_build = int(remote.get("build") or 0)
            r_size = int(remote.get("size") or 0)
        except (TypeError, ValueError):
            self._last_error = "Invalid build/size in manifest"
            return

        if not r_ver or len(r_sha) != 64 or not r_url:
            self._last_error = "Incomplete OTA manifest"
            return

        self._latest_version = r_ver
        self._latest_build = r_build
        self._latest_sha256 = r_sha
        self._latest_size = r_size
        self._latest_url = r_url
        self._latest_notes = r_notes
        self._last_error = None

    async def async_release_notes(self) -> str | None:
        if not self._latest_version:
            return None
        kb = round(self._latest_size / 1024.0, 1) if self._latest_size else 0
        lines = [
            f"**Version:** `{self._latest_version}` (build `{self._latest_build}`)",
        ]
        if kb > 0:
            lines.append(f"**Size:** {kb} KB")
        if self._latest_notes:
            lines.append("")
            lines.append(self._latest_notes)
        lines.append("")
        lines.append(
            "After installing, Home Assistant mirrors the verified binary to `/config/www/ota/` "
            "so your M5Stack CoreS3 can download and flash it over your local network."
        )
        return "\n".join(lines)

    async def async_install(
        self, version: str | None, backup: bool, **kwargs: Any
    ) -> None:
        """Download firmware binary, verify SHA-256, and stage into /config/www/ota/."""
        if not self._latest_url or not (
            self._latest_url.startswith("https://")
            or self._latest_url.startswith("http://")
        ):
            raise HomeAssistantError("Invalid OTA firmware download URL.")
        if len(self._latest_sha256) != 64:
            raise HomeAssistantError("Missing or invalid SHA-256 checksum in manifest.")

        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                self._latest_url, timeout=ClientTimeout(total=120)
            ) as resp:
                if resp.status != 200:
                    raise HomeAssistantError(
                        f"Firmware download failed with HTTP {resp.status}."
                    )
                bin_bytes = await resp.read()
        except HomeAssistantError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HomeAssistantError(f"Firmware download error: {exc}") from exc

        if self._latest_size > 0 and len(bin_bytes) != self._latest_size:
            raise HomeAssistantError(
                f"Firmware size mismatch (expected {self._latest_size} B, got {len(bin_bytes)} B)."
            )

        actual_sha = hashlib.sha256(bin_bytes).hexdigest().lower()
        if actual_sha != self._latest_sha256.lower():
            raise HomeAssistantError(
                f"SHA-256 verification failed (expected {self._latest_sha256}, got {actual_sha})."
            )

        try:
            base_url = get_url(self.hass, allow_external=False, allow_cloud=False)
        except Exception:  # noqa: BLE001
            base_url = get_url(self.hass)

        local_manifest = {
            "version": self._latest_version,
            "build": self._latest_build,
            "size": len(bin_bytes),
            "sha256": actual_sha,
            "url": f"{base_url.rstrip('/')}/local/ota/ha_firmware.bin",
            "notes": self._latest_notes,
        }

        await self.hass.async_add_executor_job(
            _write_local_ota_files, bin_bytes, local_manifest
        )

        self._installed_version = self._latest_version
        self._installed_build = self._latest_build
        self._last_error = None
        self.async_write_ha_state()
        _LOGGER.info(
            "Staged verified evDash M5Stack firmware %s (build %s) into %s",
            self._latest_version,
            self._latest_build,
            OTA_LOCAL_DIR,
        )
