# evDash Kia/Hyundai — Home Assistant Custom Integration

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.6%2B-blue.svg)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

🇨🇿 [Čeština](README.md) | 🇬🇧 **English**

Custom (HACS-compatible) **Home Assistant** integration that receives live OBD2 and GPS telemetry from **M5Stack CoreS3** (and optionally via BLE bridge from the **evDash Kia/Hyundai Android / Android Auto** app) directly over local webhooks — **no cloud, no account required, multi-vehicle routing by VIN**.

---

## Home Assistant Screenshots (Kia EV9c)

### Vehicle Overview, Charging & Temperatures
![EV9c vehicle overview in Home Assistant](docs/screenshots/en/ev9c-overview-en.png)

### Live OBD2 Telemetry (M5Stack + vLinker)
![EV9c live OBD2 sensors](docs/screenshots/en/ev9c-live-obd2-en.png)

### All 152 Battery Cell Voltages & Module Temperatures
![EV9c battery cells](docs/screenshots/en/ev9c-cells-en.png)

### Trip Profile (Consumption, Speed & Elevation)
![EV9c trip profile chart](docs/screenshots/en/ev9c-trip-chart-en.png)

---

## Android App (evDash Kia/Hyundai) & Android Auto

![evDash Kia/Hyundai Android app](docs/screenshots/en/android-app-en.png)

- **Download (Google Play – Internal Testing):** https://play.google.com/apps/internaltest/4700700751167789477
  *(The app is currently distributed via **Google Play Internal Testing**. To request access for your Google account, please open an [issue on GitHub](https://github.com/vorcak/evdash-ha-integration/issues).)*
- **Native Android Auto support:** installing from Google Play enables the app in Android Auto automatically without developer mode.
- **Key features:**
  - Direct Home Assistant OAuth2 login with real-time WebSocket updates
  - Direct live telemetry from **M5Stack CoreS3** over **BLE** and local **Wi-Fi UDP** (works even when HA is offline)
  - **BLE→HA bridge** over mobile data (4G/5G) from both the phone app and **Android Auto** (automatic WireGuard VPN, offline re-queueing, and `M5→HA` status pill)
  - Built-in per-app **WireGuard VPN** tunnel for secure remote access to your home HA server
  - Multi-vehicle dashboard (`EV9b`, `EV9c`, `EV6`), full cell voltage bar chart + Δ mV (0V cells filtered out), 20m trip charts with net energy (regen subtracted), OpenStreetMap routes, and quick lock/climate/charging controls

---

## Features

- **Local Push Webhooks (no cloud):**
  - `POST /api/webhook/evdash_telemetry` — live single-record updates
  - `POST /api/webhook/evdash_batch` — offline batch upload (`{"batch": [...]}`)
- **Multi-Car Support:** automatically routes incoming records by **VIN** (or `carId`), including strict **M5-only `last_vin` fallback** (`deviceId == "cores3-ha"`) to keep routing packets to the last known M5 vehicle when VIN cannot be read from OBD.
- **45+ Entities per Vehicle:** SoC, SoH, HV voltage/current/power, **all individual cell voltages + delta mV** (0V cells are never published), module & heater temperatures, 12V auxiliary battery, 4-wheel TPMS pressures and temperatures, net consumption (subtracting regeneration), range/odometer, motor RPMs, cumulative energy, charging/ignition states, DTC codes + clear button.
- **Routes & 20m Trip Charts:** automatically stores the daily route (`sensor.trasa_evdash_<id>`) and the last 30 trips with 20m samples (`sensor.<id>_vybrana_jazda` + `select.<id>_vybrana_jazda`), ready for both the **evDash Kia/Hyundai** mobile app and Lovelace dashboards.
- **Sync Verification for M5Stack SD Backup:** global `sensor.evdash_sync_verify` (including `last_vin` attribute) checked by the firmware before pruning verified SD backup rows.
- **Persistent Across Restarts:** trips and latest telemetry are persisted in `.storage`.

---

## Required Hardware

To collect live vehicle telemetry and GPS data into Home Assistant, you need:

| Component | Recommended Model | Notes |
| --- | --- | --- |
| **Controller with display** | **M5Stack CoreS3** *(ESP32-S3)* | 2" touch screen, 2.4 GHz Wi-Fi, BLE 5.0, microSD slot |
| **GPS module** | **M5Stack GPS Unit v2.1 (ATGM336H-6N)** | Connect via Grove cable to **Port C (UART)** — firmware auto-detects pins (`17/18` or `43/44`) and baud rate (`9600 / 38400 / 115200`) |
| **OBD2 adapter (BLE)** | **vLinker MC+ BLE**, **vLinker FD+ BLE**, or **Vgate iCar Pro BLE 4.0** | Supported GATT profiles: `18F0`, `E781`, `FFF0` + generic fallback |
| **microSD card** *(recommended)* | 4–32 GB formatted as **FAT32** | Offline queue during Wi-Fi outages, 24h verified backup, CSV trip log |
| **In-car power** | USB-C adapter (5 V / 1–2 A) | Permanent or ignition-switched power |
| **Android phone** *(optional)* | **evDash Kia/Hyundai** app | Live BLE/UDP view, Android Auto, BLE→HA bridge over mobile data |

> **Important:** ESP32-S3 supports **Bluetooth Low Energy (BLE 4.0 / 5.0)** only. Older inexpensive **ELM327 adapters with Bluetooth Classic (BT 2.0/3.0)** will *not* work with M5Stack CoreS3.

### Wiring
1. Plug the **OBD2 adapter** into the vehicle's diagnostic port (OBD-II).
2. Connect the **M5Stack GPS Unit v2.1** using the included Grove cable to **Port C** on the M5Stack CoreS3 *(external port power is enabled automatically by the firmware)*.
3. Insert the **FAT32 microSD card** into the M5Stack CoreS3 slot.
4. Power the **M5Stack CoreS3** via USB-C in the car (on first boot it pairs with the nearest BLE OBD2 adapter; manual re-pairing is available on screen 3 via **Pair OBD**).

---

## Installation

### Option 1: HACS (recommended)

1. Open **HACS** in Home Assistant.
2. Click **⋮ → Custom repositories** in the top-right corner.
3. Paste this repository URL:
   ```text
   https://github.com/vorcak/evdash-ha-integration
   ```
4. Select category **Integration** and click **Add**.
5. Find **evDash Kia/Hyundai**, click **Download**, and **restart Home Assistant**.

### Option 2: Manual Installation

1. Copy `custom_components/evdash_ha` into `/config/custom_components/evdash_ha` in your Home Assistant config directory.
2. Restart Home Assistant.

---

## Vehicle Setup in Home Assistant

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **evDash Kia/Hyundai**.
3. Fill in the fields:
   - **Vehicle Name:** e.g. `Kia EV9`
   - **Vehicle ID:** lowercase letters, digits, underscore, e.g. `ev9` *(creates `sensor.evdash_ev9_*` entities)*
   - **Vehicle VIN (optional):** leave blank for a single car; enter the 17-character VIN when routing multiple cars
   - **Maximum cell count:** e.g. `152` (Kia EV9) or `192` (Kia EV6)
   - **Live telemetry webhook ID:** default `evdash_telemetry`
   - **Batch telemetry webhook ID:** default `evdash_batch`
4. To add another vehicle, simply add the integration again with a different **Vehicle ID** and its **VIN**.

---

## Connecting M5Stack CoreS3 (Wi-Fi Setup Portal & Webhooks)

The public firmware (starting with `2026.12.25-2`, build `109`) contains **no hardcoded credentials** — configure everything without compiling, and settings persist across all future OTA updates in NVS:

### Method 1: Built-in Web Setup Portal (recommended)
1. On first boot (or anytime by tapping **`WiFi Setup`** on screen 4), M5Stack starts an open Wi-Fi hotspot named **`evDash-M5-Setup`**.
2. Connect your phone and open **`http://192.168.4.1`** *(opens automatically on most phones)*.
3. Enter up to **3 Wi-Fi networks** (home Wi-Fi, phone hotspot, etc.), your **Home Assistant URL** (`http://<HA_IP>:8123`), optional **HA Long-Lived Token** (for `sensor.evdash_sync_verify` SD backup verification), and optional **WireGuard VPN**.
4. Tap **Save & Reboot** — settings are saved to NVS and the device reboots.

### Method 2: `/config.json` on the microSD Card
1. Copy [`firmware/config.example.json`](firmware/config.example.json) to the root of your FAT32 microSD card as `/config.json` and fill in your values.
2. On boot, M5Stack imports the file automatically and saves it to NVS.

### Webhook Endpoints Used
- `POST http://<HA_IP>:8123/api/webhook/evdash_telemetry`
- `POST http://<HA_IP>:8123/api/webhook/evdash_batch`
- `GET  http://<HA_IP>:8123/api/states/sensor.evdash_sync_verify`

### Quick Test via `curl`

```bash
curl -X POST "http://<HA_IP>:8123/api/webhook/evdash_telemetry" \
  -H "Content-Type: application/json" \
  -d '{
    "vin": "YOUR_VEHICLE_VIN",
    "socPerc": 78.5,
    "sohPerc": 99.2,
    "batPowerKw": -10.8,
    "batVoltage": 612.4,
    "batPowerAmp": -17.6,
    "batMinC": 21,
    "batMaxC": 23,
    "speedKmh": 0,
    "gear": "P/N",
    "odoKm": 12450,
    "tripKm": 14.25,
    "chargingOn": true,
    "ignitionOn": true,
    "batCellMinV": 4.02,
    "batCellMaxV": 4.04,
    "cells": "4.02,4.03,4.04,4.03,4.02,4.03,4.04,4.03",
    "tireFL_bar": 2.6,
    "tireFR_bar": 2.6,
    "tireRL_bar": 2.6,
    "tireRR_bar": 2.6
  }'
```

Expected response: `{"status": "ok", "car_id": "ev9"}`.

---

## Created Entities (for `car_id = ev9`)

| Entity | Description |
| --- | --- |
| `sensor.evdash_ev9_soc` | Battery State of Charge (%) |
| `sensor.evdash_ev9_soh` | Battery State of Health (%) |
| `sensor.evdash_ev9_vykon_baterie` | Battery power (kW; negative = charging/regen) |
| `sensor.evdash_ev9_proud_baterie` | HV battery current (A) |
| `sensor.evdash_ev9_napeti_baterie` | HV battery voltage (V) |
| `sensor.evdash_ev9_rozdil_clanku` | Voltage delta between highest and lowest cell (mV) |
| `sensor.evdash_ev9_clanky_baterie` | Cell count + attributes `cells`, `mod_temps`, `min_v`, `max_v`, `diff_mv` |
| `sensor.evdash_ev9_clanek_min_v` / `_max_v` | Min / max cell voltage (V) |
| `sensor.evdash_ev9_teplota_baterie_min` / `_max` | Min / max battery temperature (°C) |
| `sensor.evdash_ev9_ohrev_baterie` / `_vstupni_voda_baterie` | Heater and inlet coolant temperature (°C) |
| `sensor.evdash_ev9_napeti_12v` / `_12v_soc` / `_12v_proud` | 12V auxiliary battery (V, %, A) |
| `sensor.evdash_ev9_okamzita_spotreba` / `_prumerna_spotreba_cesty` | Instant / average trip consumption (kWh/100 km) |
| `sensor.evdash_ev9_ujeta_vzdalenost_cesty` / `_odometr` | Trip distance (km) and odometer (km) |
| `sensor.evdash_ev9_rychlost` / `_zarazeno` | Speed (km/h) and gear selector (`P/N`, `D`, `R`) |
| `sensor.evdash_ev9_pneu_{pl,pp,zl,zp}_{tlak,teplota}` | 4-wheel TPMS pressures (bar) & temperatures (°C) |
| `sensor.evdash_ev9_dtc_zaznam` | Active DTC fault codes (`dtc_count` attribute) |
| `button.evdash_ev9_vymazat_dtc` | Clears stored DTC entries |
| `binary_sensor.evdash_ev9_nabijeni` | Charging active |
| `binary_sensor.evdash_ev9_zapalovani` | Ignition / OBD link active |
| `device_tracker.evdash_ev9_car` | Vehicle GPS location (`altitude`, `speed_kmh`, `satellites`) |
| `sensor.trasa_evdash_ev9` | Daily route (`useky`, `body` attributes) |
| `select.ev9_vybrana_jazda` | Stored trip selector (last 30 trips) |
| `sensor.ev9_vybrana_jazda` | Selected trip details with 20m `points` |
| `sensor.evdash_sync_verify` | Global sync verification sensor for M5Stack SD backup pruning |

> **Note:** Entity IDs intentionally keep their original Czech slugs (`_vykon_baterie`, `_napeti_12v`, etc.) for 100% compatibility with the **evDash Kia/Hyundai Android / Android Auto** app and M5Stack CoreS3 firmware.

---

## Automatic Updates (Upstream Channel)

Whenever a new version is released, all users automatically receive one-click update notifications:

1. **Home Assistant Integration (`evdash_ha`) via HACS:**
   - Every new [GitHub Release](https://github.com/vorcak/evdash-ha-integration/releases) automatically appears in **HACS** for all installed instances.
2. **M5Stack CoreS3 Firmware via `update.evdash_m5_firmware`:**
   - Starting with `v1.1.0`, the integration exposes a native **`update.evdash_m5_firmware`** entity that polls the upstream OTA manifest every 6 hours:
     ```text
     https://raw.githubusercontent.com/vorcak/evdash-ha-integration/main/firmware/version.json
     ```
   - Clicking **Install** in Home Assistant downloads the firmware binary, **verifies file size and SHA-256 checksum**, and atomically stages it into `/config/www/ota/` so your M5Stack CoreS3 can update over your local network.
   - *(You can override the OTA manifest URL anytime under Settings → Devices & Services → evDash Kia/Hyundai → Configure.)*
   - *(Note: only secret-free builds are published to `firmware/` — see [`firmware/README.md`](firmware/README.md).)*
3. **Android App (`evDash Kia/Hyundai`):**
   - Updates are delivered automatically through **Google Play** (Internal Testing).

---

## Manual OTA Mirror for M5Stack CoreS3 (Optional)

To serve firmware OTA updates locally from Home Assistant, place both files in `/config/www/ota/`:
- `ha_firmware.bin` — compiled PlatformIO firmware binary
- `version.json` — manifest:

```json
{
  "version": "2026.12.25-1",
  "build": 108,
  "size": 1274128,
  "sha256": "<sha256-hash-of-ha_firmware.bin>",
  "url": "http://<HA_IP>:8123/local/ota/ha_firmware.bin",
  "notes": "Release notes"
}
```

The manifest is then served at `http://<HA_IP>:8123/local/ota/version.json`.

---

## Guides & Examples

- [Step-by-step English installation guide](docs/INSTALL_EN.md)
- [Český návod krok za krokem](docs/INSTALL_CS.md)
- [Example Lovelace Dashboard (YAML)](docs/LOVELACE_DASHBOARD.yaml)
