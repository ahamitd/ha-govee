"""Constants for the Govee integration."""

DOMAIN = "govee"

# Configuration keys
CONF_API_KEY = "api_key"
CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_IGNORE_GROUPS = "ignore_groups"
CONF_ENABLE_SCENES = "enable_scenes"

# Defaults
DEFAULT_SCAN_INTERVAL = 60
MIN_SCAN_INTERVAL = 15
MAX_SCAN_INTERVAL = 600
DEFAULT_IGNORE_GROUPS = True
DEFAULT_ENABLE_SCENES = True

# Govee OpenAPI v1 endpoints
OPENAPI_BASE_URL = "https://openapi.api.govee.com/router/api/v1"
ENDPOINT_DEVICES = f"{OPENAPI_BASE_URL}/user/devices"
ENDPOINT_STATE = f"{OPENAPI_BASE_URL}/device/state"
ENDPOINT_CONTROL = f"{OPENAPI_BASE_URL}/device/control"
ENDPOINT_SCENES = f"{OPENAPI_BASE_URL}/device/scenes"
ENDPOINT_DIY_SCENES = f"{OPENAPI_BASE_URL}/device/diy-scenes"

# Govee Account (Undocumented) endpoints for optional room/account metadata
ACCOUNT_LOGIN_URL = "https://app2.govee.com/account/rest/account/v1/login"
ACCOUNT_DEVICES_URL = "https://app2.govee.com/device/rest/devices/v1/list"
ACCOUNT_APP_VERSION = "6.5.0"

# Virtual group SKUs returned by Govee cloud that break scene/state endpoints
IGNORED_GROUP_SKUS = {
    "GeneralGroup",
    "SameModeGroup",
    "BaseGroup",
    "DreamViewScenic",
    "ScenicGroup",
    "Group",
}

# Capability types
CAP_ON_OFF = "devices.capabilities.on_off"
CAP_TOGGLE = "devices.capabilities.toggle"
CAP_RANGE = "devices.capabilities.range"
CAP_COLOR_SETTING = "devices.capabilities.color_setting"
CAP_SEGMENT_COLOR = "devices.capabilities.segment_color_setting"
CAP_DYNAMIC_SCENE = "devices.capabilities.dynamic_scene"
CAP_MUSIC_SETTING = "devices.capabilities.music_setting"
CAP_MODE = "devices.capabilities.mode"
CAP_WORK_MODE = "devices.capabilities.work_mode"
CAP_ONLINE = "devices.capabilities.online"
CAP_PROPERTY = "devices.capabilities.property"

# Common capability instances
INST_POWER_SWITCH = "powerSwitch"
INST_BRIGHTNESS = "brightness"
INST_COLOR_RGB = "colorRgb"
INST_COLOR_TEMP = "colorTemperatureK"
INST_LIGHT_SCENE = "lightScene"
INST_DIY_SCENE = "diyScene"
INST_SNAPSHOT = "snapshot"
INST_ONLINE = "online"

# Segment instances
INST_SEGMENT_RGB = "segmentedColorRgb"
INST_SEGMENT_BRIGHTNESS = "segmentedBrightness"

# Platforms
PLATFORMS = ["light", "switch", "select", "number", "button", "sensor"]
