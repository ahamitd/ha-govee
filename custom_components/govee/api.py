"""Async API client for Govee OpenAPI v1 and optional Account API."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
from typing import Any
import uuid

import aiohttp

from .const import (
    ACCOUNT_APP_VERSION,
    ACCOUNT_DEVICES_URL,
    ACCOUNT_LOGIN_URL,
    CAP_COLOR_SETTING,
    CAP_DYNAMIC_SCENE,
    CAP_ON_OFF,
    CAP_RANGE,
    ENDPOINT_CONTROL,
    ENDPOINT_DEVICES,
    ENDPOINT_DIY_SCENES,
    ENDPOINT_SCENES,
    ENDPOINT_STATE,
    IGNORED_GROUP_SKUS,
    INST_BRIGHTNESS,
    INST_COLOR_RGB,
    INST_COLOR_TEMP,
    INST_DIY_SCENE,
    INST_LIGHT_SCENE,
    INST_POWER_SWITCH,
    INST_SNAPSHOT,
)

_LOGGER = logging.getLogger(__name__)


class GoveeApiError(Exception):
    """Base exception for Govee API errors."""


class GoveeAuthError(GoveeApiError):
    """Authentication error (invalid API key or credentials)."""


class GoveeRateLimitError(GoveeApiError):
    """Rate limit exceeded error."""


@dataclass
class GoveeScene:
    """Represents a Govee light scene, DIY scene, or snapshot."""

    name: str
    instance: str  # lightScene, diyScene, snapshot
    value: Any
    capability_type: str = CAP_DYNAMIC_SCENE


@dataclass
class GoveeDevice:
    """Represents a Govee device with its capabilities and metadata."""

    device_id: str
    sku: str
    name: str
    device_type: str
    capabilities: list[dict[str, Any]] = field(default_factory=list)
    room: str | None = None
    scenes: list[GoveeScene] = field(default_factory=list)
    state: dict[str, Any] = field(default_factory=dict)

    @property
    def unique_key(self) -> str:
        """Return a stable unique key for this device."""
        return f"{self.sku}_{self.device_id}"

    def get_capability(self, cap_type: str, instance: str | None = None) -> dict[str, Any] | None:
        """Find a capability by type and optional instance."""
        for cap in self.capabilities:
            if cap.get("type") == cap_type:
                if instance is None or cap.get("instance") == instance:
                    return cap
        return None

    def get_capabilities_by_type(self, cap_type: str) -> list[dict[str, Any]]:
        """Return all capabilities matching a given type."""
        return [cap for cap in self.capabilities if cap.get("type") == cap_type]

    @property
    def is_light(self) -> bool:
        """Determine whether this device should be exposed as a LightEntity."""
        if self.device_type == "devices.types.light":
            return True
        has_power = self.get_capability(CAP_ON_OFF, INST_POWER_SWITCH) is not None
        has_light_feature = (
            self.get_capability(CAP_RANGE, INST_BRIGHTNESS) is not None
            or self.get_capability(CAP_COLOR_SETTING, INST_COLOR_RGB) is not None
            or self.get_capability(CAP_COLOR_SETTING, INST_COLOR_TEMP) is not None
        )
        return has_power and has_light_feature


class GoveeApiClient:
    """Client for interacting with Govee OpenAPI v1 and optional Account API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        email: str | None = None,
        password: str | None = None,
        ignore_groups: bool = True,
    ) -> None:
        self._session = session
        self._api_key = api_key.strip()
        self._email = email.strip() if email else None
        self._password = password if password else None
        self._ignore_groups = ignore_groups
        self._account_token: str | None = None
        self._client_id: str = uuid.uuid4().hex
        self.rate_limit_remaining: int | None = None

    @property
    def _openapi_headers(self) -> dict[str, str]:
        return {
            "Govee-API-Key": self._api_key,
            "Content-Type": "application/json",
        }

    async def _openapi_request(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an authenticated request against Govee OpenAPI v1."""
        try:
            async with self._session.request(
                method,
                url,
                headers=self._openapi_headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                remaining = resp.headers.get("API-RateLimit-Remaining") or resp.headers.get(
                    "X-RateLimit-Remaining"
                )
                if remaining is not None and remaining.isdigit():
                    self.rate_limit_remaining = int(remaining)

                if resp.status == 401:
                    raise GoveeAuthError("Invalid Govee API Key (HTTP 401).")
                if resp.status == 429:
                    raise GoveeRateLimitError("Govee API rate limit exceeded (HTTP 429).")

                data = await resp.json(content_type=None)

                if not isinstance(data, dict):
                    raise GoveeApiError(f"Unexpected response format from {url}: {data}")

                code = data.get("code")
                if resp.status >= 400 or (code is not None and code != 200):
                    msg = data.get("msg") or data.get("message") or f"HTTP {resp.status}"
                    if code == 401:
                        raise GoveeAuthError(f"Govee API authentication failed: {msg}")
                    if code == 429:
                        raise GoveeRateLimitError(f"Govee API rate limit exceeded: {msg}")
                    raise GoveeApiError(f"Govee API error ({code or resp.status}): {msg}")

                return data
        except (GoveeApiError, GoveeAuthError, GoveeRateLimitError):
            raise
        except asyncio.TimeoutError as err:
            raise GoveeApiError(f"Timeout connecting to {url}") from err
        except aiohttp.ClientError as err:
            raise GoveeApiError(f"Network error connecting to {url}: {err}") from err

    async def async_validate_api_key(self) -> list[GoveeDevice]:
        """Validate the API key by fetching devices."""
        return await self.async_get_devices()

    async def async_get_devices(self) -> list[GoveeDevice]:
        """Fetch all physical devices from Govee OpenAPI v1."""
        data = await self._openapi_request("GET", ENDPOINT_DEVICES)
        raw_devices = data.get("data") or []

        room_map: dict[str, str] = {}
        if self._email and self._password:
            room_map = await self._async_fetch_account_rooms()

        devices: list[GoveeDevice] = []
        for item in raw_devices:
            if not isinstance(item, dict):
                continue

            sku = str(item.get("sku", "")).strip()
            device_id = str(item.get("device", "")).strip()
            name = str(item.get("deviceName") or f"{sku}_{device_id[-4:]}").strip()
            device_type = str(item.get("type", "Other")).strip()
            capabilities = item.get("capabilities") or []

            if not sku or not device_id:
                continue

            if self._ignore_groups and (
                sku in IGNORED_GROUP_SKUS or "Group" in sku or device_type == "Other"
            ):
                _LOGGER.debug(
                    "Skipping virtual/group device %s (%s %s)", name, device_id, sku
                )
                continue

            device = GoveeDevice(
                device_id=device_id,
                sku=sku,
                name=name,
                device_type=device_type,
                capabilities=capabilities,
                room=room_map.get(device_id),
            )

            # Extract any inline snapshots already declared inside capabilities
            for cap in capabilities:
                if (
                    cap.get("type") == CAP_DYNAMIC_SCENE
                    and cap.get("instance") == INST_SNAPSHOT
                ):
                    options = cap.get("parameters", {}).get("options") or []
                    for opt in options:
                        opt_name = opt.get("name")
                        opt_val = opt.get("value")
                        if opt_name and opt_val is not None:
                            device.scenes.append(
                                GoveeScene(
                                    name=f"[Snapshot] {opt_name}",
                                    instance=INST_SNAPSHOT,
                                    value=opt_val,
                                )
                            )

            devices.append(device)

        return devices

    async def async_get_device_state(self, sku: str, device_id: str) -> dict[str, Any]:
        """Fetch current capability states for a single device."""
        payload = {
            "requestId": str(uuid.uuid4()),
            "payload": {"sku": sku, "device": device_id},
        }
        data = await self._openapi_request("POST", ENDPOINT_STATE, payload)
        resp_payload = data.get("payload") or {}
        capabilities = resp_payload.get("capabilities") or []

        parsed: dict[str, Any] = {}
        for cap in capabilities:
            if not isinstance(cap, dict):
                continue
            cap_type = cap.get("type")
            instance = cap.get("instance")
            state_obj = cap.get("state") or {}
            value = state_obj.get("value")
            if instance is not None:
                parsed[instance] = value
            if cap_type and instance:
                parsed[f"{cap_type}:{instance}"] = value

        return parsed

    async def async_control_device(
        self,
        sku: str,
        device_id: str,
        capability_type: str,
        instance: str,
        value: Any,
    ) -> None:
        """Send a capability control command to a device."""
        payload = {
            "requestId": str(uuid.uuid4()),
            "payload": {
                "sku": sku,
                "device": device_id,
                "capability": {
                    "type": capability_type,
                    "instance": instance,
                    "value": value,
                },
            },
        }
        await self._openapi_request("POST", ENDPOINT_CONTROL, payload)

    async def async_get_device_scenes(self, device: GoveeDevice) -> list[GoveeScene]:
        """Fetch dynamic light scenes and DIY scenes safely (never raises on 400)."""
        scenes: list[GoveeScene] = [
            s for s in device.scenes if s.instance == INST_SNAPSHOT
        ]

        # 1. Dynamic preset scenes
        if device.get_capability(CAP_DYNAMIC_SCENE, INST_LIGHT_SCENE):
            preset = await self._safe_fetch_scene_endpoint(
                ENDPOINT_SCENES, device.sku, device.device_id, INST_LIGHT_SCENE, prefix=""
            )
            scenes.extend(preset)

        # 2. DIY scenes
        if device.get_capability(CAP_DYNAMIC_SCENE, INST_DIY_SCENE):
            diy = await self._safe_fetch_scene_endpoint(
                ENDPOINT_DIY_SCENES,
                device.sku,
                device.device_id,
                INST_DIY_SCENE,
                prefix="[DIY] ",
            )
            scenes.extend(diy)

        # Deduplicate by name while preserving order
        seen: set[str] = set()
        unique_scenes: list[GoveeScene] = []
        for scene in scenes:
            if scene.name not in seen:
                seen.add(scene.name)
                unique_scenes.append(scene)

        return unique_scenes

    async def _safe_fetch_scene_endpoint(
        self,
        url: str,
        sku: str,
        device_id: str,
        instance: str,
        prefix: str = "",
    ) -> list[GoveeScene]:
        """Fetch scenes from an endpoint without ever crashing the integration."""
        payload = {
            "requestId": str(uuid.uuid4()),
            "payload": {"sku": sku, "device": device_id},
        }
        try:
            data = await self._openapi_request("POST", url, payload)
        except GoveeApiError as err:
            _LOGGER.warning(
                "Could not fetch %s for %s (%s): %s (ignoring safely)",
                instance,
                device_id,
                sku,
                err,
            )
            return []

        results: list[GoveeScene] = []
        resp_payload = data.get("payload") or {}
        capabilities = resp_payload.get("capabilities") or []
        for cap in capabilities:
            if not isinstance(cap, dict):
                continue
            options = cap.get("parameters", {}).get("options") or []
            for opt in options:
                opt_name = opt.get("name")
                opt_val = opt.get("value")
                if opt_name and opt_val is not None:
                    results.append(
                        GoveeScene(
                            name=f"{prefix}{opt_name}",
                            instance=instance,
                            value=opt_val,
                        )
                    )
        return results

    async def _async_login_account(self) -> str | None:
        """Optionally login to Govee mobile account API for room names."""
        if not self._email or not self._password:
            return None
        if self._account_token:
            return self._account_token

        headers = {
            "Content-Type": "application/json",
            "AppVersion": ACCOUNT_APP_VERSION,
            "ClientType": "1",
            "User-Agent": f"GoveeHome/{ACCOUNT_APP_VERSION} (Android)",
        }
        payload = {
            "email": self._email,
            "password": self._password,
            "client": self._client_id,
        }
        try:
            async with self._session.post(
                ACCOUNT_LOGIN_URL,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                data = await resp.json(content_type=None)
                if isinstance(data, dict) and data.get("status") == 200:
                    token = (data.get("client") or {}).get("token")
                    if token:
                        self._account_token = token
                        return token
                _LOGGER.debug(
                    "Optional Govee account login did not return token (status=%s): %s",
                    resp.status,
                    data.get("message") if isinstance(data, dict) else data,
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Optional Govee account login skipped due to error: %s", err)
        return None

    async def _async_fetch_account_rooms(self) -> dict[str, str]:
        """Optionally fetch room names mapped by device ID from Govee Account API."""
        token = await self._async_login_account()
        if not token:
            return {}

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "AppVersion": ACCOUNT_APP_VERSION,
            "ClientType": "1",
        }
        try:
            async with self._session.post(
                ACCOUNT_DEVICES_URL,
                headers=headers,
                json={},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                data = await resp.json(content_type=None)
                if not isinstance(data, dict):
                    return {}

                group_names: dict[int, str] = {}
                for grp in data.get("groups") or []:
                    if isinstance(grp, dict) and grp.get("groupId") is not None:
                        group_names[grp["groupId"]] = str(grp.get("groupName", ""))

                room_map: dict[str, str] = {}
                for dev in data.get("devices") or []:
                    if not isinstance(dev, dict):
                        continue
                    dev_id = dev.get("device")
                    grp_id = dev.get("groupId")
                    if dev_id and grp_id in group_names and group_names[grp_id]:
                        room_map[str(dev_id)] = group_names[grp_id]
                return room_map
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Optional Govee room lookup skipped due to error: %s", err)
            return {}
