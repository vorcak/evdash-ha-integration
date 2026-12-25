# Public M5Stack CoreS3 OTA Channel

This directory hosts the **public, secret-free** M5Stack CoreS3 OTA updates published by the repository author:

- `version.json` — OTA manifest polled by Home Assistant entity `update.evdash_m5_firmware`
- `ha_firmware.bin` — compiled secret-free firmware binary verified by SHA-256

## How updates work for users
1. The `evdash_ha` Home Assistant integration polls `https://raw.githubusercontent.com/vorcak/evdash-ha-integration/main/firmware/version.json` every 6 hours (via `update.evdash_m5_firmware`).
2. When a new version is published, Home Assistant shows a native **Update** notification with release notes.
3. Clicking **Install** in Home Assistant downloads `ha_firmware.bin`, **verifies file size and SHA-256 checksum**, and atomically writes both files into `/config/www/ota/` so the user's M5Stack CoreS3 installs it over the local network.

## Security rule
**Never commit personal firmware binaries with hardcoded Wi-Fi passwords, Home Assistant tokens, or WireGuard keys.**
Public firmware builds must load user-specific settings from `/config.json` on the FAT32 microSD card (see [`config.example.json`](config.example.json)).
