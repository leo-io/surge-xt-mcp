"""Environment-driven configuration for the Surge XT MCP server.

Surge XT OSC defaults (from ``src/common/globals.h`` in the Surge XT source):
the synth listens for OSC input on UDP 53280 and sends replies to
127.0.0.1:53281. Both ports are user-configurable in Surge XT under
Menu -> OSC Settings, so every value here can be overridden.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_OSC_HOST = "127.0.0.1"
DEFAULT_OSC_SEND_PORT = 53280
DEFAULT_OSC_RECV_PORT = 53281
MAX_OSC_TIMEOUT = 30.0
DEFAULT_OSC_TIMEOUT = 2.0
DEFAULT_PATCH_TIMEOUT = 15.0
DEFAULT_HTTP_HOST = "127.0.0.1"
DEFAULT_HTTP_PORT = 8000


def _env_port(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    if 1 <= value <= 65535:
        return value
    return default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if 0 < value <= MAX_OSC_TIMEOUT else default


@dataclass(frozen=True)
class ServerConfig:
    """Resolved server configuration. Immutable after startup."""

    osc_host: str = DEFAULT_OSC_HOST
    osc_send_port: int = DEFAULT_OSC_SEND_PORT
    osc_recv_port: int = DEFAULT_OSC_RECV_PORT
    osc_timeout: float = DEFAULT_OSC_TIMEOUT
    transport: str = "stdio"
    http_host: str = DEFAULT_HTTP_HOST
    http_port: int = DEFAULT_HTTP_PORT

    osc_listen_host: str = DEFAULT_OSC_HOST
    http_public_host: str = ""
    patch_timeout: float = DEFAULT_PATCH_TIMEOUT
    instance_name: str = "default"
    extra_instances: str = ""

    @classmethod
    def from_env(cls) -> ServerConfig:
        transport = os.environ.get("MCP_TRANSPORT", "stdio").strip().lower()
        if transport not in {"stdio", "http"}:
            transport = "stdio"
        return cls(
            osc_host=os.environ.get("SURGE_OSC_HOST", DEFAULT_OSC_HOST).strip() or DEFAULT_OSC_HOST,
            osc_listen_host=os.environ.get("SURGE_OSC_LISTEN_HOST", "").strip() or DEFAULT_OSC_HOST,
            osc_send_port=_env_port("SURGE_OSC_SEND_PORT", DEFAULT_OSC_SEND_PORT),
            osc_recv_port=_env_port("SURGE_OSC_RECV_PORT", DEFAULT_OSC_RECV_PORT),
            osc_timeout=_env_float("SURGE_OSC_TIMEOUT", DEFAULT_OSC_TIMEOUT),
            patch_timeout=_env_float("SURGE_PATCH_TIMEOUT", DEFAULT_PATCH_TIMEOUT),
            instance_name=os.environ.get("SURGE_INSTANCE_NAME", "default").strip(),
            extra_instances=os.environ.get("SURGE_INSTANCES", "").strip(),
            transport=transport,
            http_host=os.environ.get("MCP_HTTP_HOST", DEFAULT_HTTP_HOST).strip()
            or DEFAULT_HTTP_HOST,
            http_public_host=os.environ.get("MCP_HTTP_PUBLIC_HOST", "").strip(),
            http_port=_env_port("MCP_HTTP_PORT", DEFAULT_HTTP_PORT),
        )
