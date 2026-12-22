"""Named Surge endpoints and the state owned by each running synth."""

from __future__ import annotations

import re
import threading
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from weakref import WeakKeyDictionary

from surge_xt_mcp import performance
from surge_xt_mcp.config import ServerConfig
from surge_xt_mcp.osc_client import SurgeOscClient


@dataclass
class Instance:
    name: str
    config: ServerConfig
    osc: SurgeOscClient | None = None
    client_lock: threading.Lock = field(default_factory=threading.Lock)
    edit_lock: threading.RLock = field(default_factory=threading.RLock)
    playback_lock: threading.Lock = field(default_factory=threading.Lock)
    voices: performance.Voices = field(default_factory=performance.Voices)
    playback: threading.Event | None = None
    changing_patch: bool = False
    last_performance: performance.PlaybackRun | None = None

    def client(self) -> SurgeOscClient:
        with self.client_lock:
            if self.osc is None:
                self.osc = SurgeOscClient(self.config)
            return self.osc

    def close(self) -> None:
        with self.playback_lock:
            if self.playback is not None:
                self.playback.set()
            if self.osc is not None:
                try:
                    self.voices.release_owned(self.osc.send, list(self.voices.held.values()))
                finally:
                    self.osc.close()
                    self.osc = None


class InstanceRegistry:
    """Share connections across sessions, but keep each client's selection private."""

    def __init__(self, config: ServerConfig) -> None:
        self._config = config
        self._lock = threading.Lock()
        self._targets: dict[str, Instance] = {}
        self._selected: WeakKeyDictionary[object, Instance] = WeakKeyDictionary()
        self.primary = self.register(
            config.instance_name, config.osc_send_port, config.osc_recv_port
        )
        for spec in config.extra_instances.split(",") if config.extra_instances else ():
            try:
                name, incoming, outgoing = spec.split(":")
                send_port, recv_port = int(incoming), int(outgoing)
            except ValueError as exc:
                raise ValueError("Use SURGE_INSTANCES entries like keys:53282:53283.") from exc
            self.register(name, send_port, recv_port)

    def register(self, name: str, send_port: int, recv_port: int) -> Instance:
        name = name.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9 _-]{0,63}", name):
            raise ValueError(
                "Use a 1-64 character name starting with a letter or digit "
                "and containing letters, digits, spaces, underscores or hyphens."
            )
        ports = {send_port, recv_port}
        if len(ports) != 2 or not all(1 <= port <= 65535 for port in ports):
            raise ValueError("Choose distinct OSC In and Out ports in 1-65535.")
        with self._lock:
            if name in self._targets:
                raise ValueError(f"Instance {name!r} already exists. Check list_instances.")
            for other in self._targets.values():
                if ports.intersection((other.config.osc_send_port, other.config.osc_recv_port)):
                    raise ValueError(
                        f"Port already used by {other.name!r}. Choose two unused ports."
                    )
            config = replace(
                self._config, instance_name=name, osc_send_port=send_port, osc_recv_port=recv_port
            )
            target = Instance(name, config)
            self._targets[name] = target
            return target

    def resolve(self, session: object, name: str | None = None) -> Instance:
        with self._lock:
            if name is None:
                return self._selected.get(session, self.primary)
            target = self._targets.get(name.strip().lower())
            if target is None:
                raise ValueError(
                    f"Unknown instance {name!r}. Check list_instances or register_instance."
                )
            return target

    def select(self, session: object, name: str) -> Instance:
        target = self.resolve(session, name)
        with self._lock:
            self._selected[session] = target
        return target

    def snapshot(self) -> list[Instance]:
        with self._lock:
            return list(self._targets.values())

    def close(self) -> None:
        # A failed note release on one synth must not leak another synth's listener.
        with ExitStack() as cleanup:
            for target in self.snapshot():
                cleanup.callback(target.close)
