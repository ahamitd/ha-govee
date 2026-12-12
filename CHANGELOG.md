# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-12-12

### Added
- **Direct Home Assistant Integration (No MQTT):** Connects directly to Govee OpenAPI v1 without requiring Mosquitto or external add-ons.
- **UI Config Flow & Options Flow:** Configure Govee API Key, optional Govee Email/Password (for room names), polling interval, virtual group filtering, and scene loading from the Home Assistant UI.
- **Turkish & English Translations:** Full `tr` and `en` UI localization.
- **Crash-Proof Architecture:**
  - Automatically skips virtual/ghost cloud groups (`GeneralGroup`, `SameModeGroup`, `BaseGroup`, `DreamViewScenic`, `ScenicGroup`).
  - Gracefully handles `400` / `devices not exist` / `null` responses from `/device/scenes` and `/device/diy-scenes` without crashing the integration.
- **Full Dynamic Device Capabilities:**
  - `light`: On/Off, Brightness (1–100 ↔ 0–255), RGB Color, Color Temperature (Kelvin), and Effect list (Preset Scenes, `[DIY]` Scenes, `[Snapshot]`).
  - `select`: Dedicated **Scene**, **DIY Scene**, **Snapshot**, **Music Mode**, and **Work Mode** selectors.
  - `switch`: Non-light power switches and auxiliary toggles (`Gradient`, `Nightlight`, `DreamView`, etc.).
  - `number`: **Music Sensitivity** (0–100%) and extra device range controls.
  - `button`: One-click **Refresh Scenes** and **Refresh State** buttons per device.
  - `sensor`: Diagnostic **Status** sensor (`online`/`offline`) with SKU, room, scene count, and remaining API rate limit attributes.
- **RGBIC Segment Services:** Added `govee.set_segment_color`, `govee.set_segment_brightness`, and `govee.refresh_scenes`.
- **HACS Ready:** Includes `hacs.json`, `manifest.json`, custom brand icons (`icon.png`, `icon@2x.png`, `logo.png`), and full documentation.
