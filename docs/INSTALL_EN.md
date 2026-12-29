# Step-by-Step Installation Guide (evDash Kia/Hyundai)

🇨🇿 [Český návod](INSTALL_CS.md) | 🇬🇧 **English**

This guide covers installing the **evDash Kia/Hyundai** custom integration into Home Assistant, testing the webhook, and connecting an **M5Stack CoreS3** and the **evDash Kia/Hyundai** Android app.

---

## 0. Required Hardware Checklist

- [ ] **M5Stack CoreS3** (ESP32-S3, 2.4 GHz Wi-Fi + BLE 5.0)
- [ ] **M5Stack GPS Unit v2.1 (ATGM336H-6N)** + Grove cable into **Port C (UART)**
- [ ] **BLE OBD2 adapter** — **vLinker MC+ BLE**, **vLinker FD+ BLE**, or **Vgate iCar Pro BLE 4.0** *(classic BT 2.0/3.0 ELM327 adapters do not work with ESP32-S3)*
- [ ] **microSD card (FAT32)** for offline queue, 24h verified backup, and CSV trip log
- [ ] **In-car USB-C power** (5 V / 1–2 A)
- [ ] *(Optional)* Android phone with the **evDash Kia/Hyundai** app (Android Auto + BLE→HA bridge)

---

## 1. Install in Home Assistant

### Via HACS (recommended)
1. Open **HACS** in Home Assistant.
2. Click **⋮ → Custom repositories** in the top-right corner.
3. Add repository URL `https://github.com/vorcak/evdash-ha-integration`, select category **Integration**, and click **Add**.
4. Find **evDash Kia/Hyundai** → **Download**.
5. **Restart Home Assistant** (*Developer Tools → Restart*).

### Manual Installation (without HACS)
1. Download the repository ZIP from GitHub and extract it.
2. Copy `custom_components/evdash_ha` into `/config/custom_components/evdash_ha` (via Samba, SSH, or Studio Code Server).
3. Restart Home Assistant.

---

## 2. Add Your Vehicle

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **evDash Kia/Hyundai**.
3. Enter:
   - **Vehicle Name:** e.g. `Kia EV9`
   - **Vehicle ID:** lowercase slug, e.g. `ev9` (no spaces or accents)
   - **VIN:** optional (recommended when sending data from multiple cars to the same HA instance)
   - **Maximum cell count:** `152` for EV9, `192` for EV6 (or match your vehicle)
4. Click **Submit**. Home Assistant creates the **evDash Kia EV9** device with all entities.

---

## 3. Test the Webhook

In PowerShell or terminal, send a test POST request (replace `<HA_IP>` with your Home Assistant IP address):

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://<HA_IP>:8123/api/webhook/evdash_telemetry" `
  -ContentType "application/json" `
  -Body '{"socPerc":80.5,"sohPerc":99.0,"batPowerKw":12.4,"speedKmh":52,"tripKm":3.2,"gpsLat":50.087,"gpsLon":14.421}'
```

Open **Developer Tools → States** and search for `sensor.evdash_ev9_soc` — it should display `80.5 %`.

---

## 4. Connect M5Stack CoreS3 & Android App

- **M5Stack CoreS3:** sends live records to `http://<HA_IP>:8123/api/webhook/evdash_telemetry` and offline batches to `http://<HA_IP>:8123/api/webhook/evdash_batch`. Before pruning SD backup rows, it verifies `sensor.evdash_sync_verify`.
- **evDash Kia/Hyundai Android app:** connects via OAuth2 directly to your Home Assistant (locally or over WireGuard VPN) and reads these exact entity IDs (`sensor.evdash_<id>_*`, `sensor.trasa_evdash_<id>`, `sensor.<id>_vybrana_jazda`, `device_tracker.evdash_<id>_car`).
  - **Google Play link (Internal Testing):** https://play.google.com/apps/internaltest/4700700751167789477 *(installing from Google Play enables Android Auto automatically; to request tester access, open an [issue on GitHub](https://github.com/vorcak/evdash-ha-integration/issues)).*
- **Multiple vehicles:** if you use more than one vehicle (e.g. `ev9b`, `ev9c`, `ev6`), add the **evDash Kia/Hyundai** integration once for each vehicle with its own `car_id` and `vin`.

---

## 5. Example Lovelace Dashboard

A starter dashboard YAML is available in [`docs/LOVELACE_DASHBOARD.yaml`](LOVELACE_DASHBOARD.yaml) — replace `ev9` with your `car_id` and paste it into a manual Lovelace view or card.
