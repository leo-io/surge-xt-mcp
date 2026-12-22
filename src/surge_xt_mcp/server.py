"""Surge XT MCP server.

Run over stdio (default, for Claude Desktop, Cursor, and Claude Code) or
Streamable HTTP (``MCP_TRANSPORT=http``). Live tools talk OSC to a running
Surge XT instance with the 1.3.4 OSC protocol; patch-library and recipe tools also work offline.
"""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import os
import shutil
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from dataclasses import replace
from functools import wraps
from pathlib import Path
from typing import ParamSpec

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from surge_xt_mcp import __version__, catalog, patches, performance, recipes, render
from surge_xt_mcp.config import ServerConfig
from surge_xt_mcp.instances import Instance, InstanceRegistry
from surge_xt_mcp.osc_client import (
    LEGACY_PATCH_ERROR,
    QueryResult,
    SurgeOscClient,
    legacy_parameter,
    wire_integer,
)

INSTRUCTIONS = """You control Surge XT, a free open-source hybrid synthesizer, over OSC.

For multiple synths, call list_instances and pass instance by name on each live tool.
select_instance changes the default only for this session. Check the target with surge_status
before editing. Use the same instance for starting, shaping and stopping a note or score.
Start with surge_status. If Surge XT is unreachable, tell the user to open Surge XT
(standalone or in their DAW), enable OSC In and OSC Out under Menu -> OSC Settings, and
keep the default ports (in 53280, out 53281) unless configured otherwise.
To make a sound from words: design_sound, then load_patch with its start_patch (ask first,
loading replaces unsaved edits), then apply_recipe with its steps and modulations, then
play_chord. To understand a sound, describe_patch reads the whole patch in one call.
Float parameters use normalized values. Integers take raw values. get_parameter returns
Surge XT's display string (Hz, seconds, percent) so you can reason in real units.
Patch tools browse the installed factory, third-party and user libraries offline.
Offline WAV rendering (render_preview) works only when the optional surgepy bindings
are installed; without them, audition live instead and say so plainly."""

REPOSITORY_URL = "https://github.com/RandyNorthrup/surge-xt-mcp"

_config = ServerConfig.from_env()
_instances: InstanceRegistry | None = None
_registry_lock = threading.Lock()
_save_lock = threading.Lock()
_PROBE_WORKERS = 8
_active: ContextVar[Instance | None] = ContextVar("active_instance", default=None)
_cancelled: ContextVar[threading.Event | None] = ContextVar("cancelled", default=None)
_P = ParamSpec("_P")


def _http_security(config: ServerConfig) -> TransportSecuritySettings:
    hosts = {"localhost", "127.0.0.1", "[::1]"}
    for host in (config.http_host, config.http_public_host):
        if host and host not in ("0.0.0.0", "::", "*"):
            hosts.add(f"[{host}]" if ":" in host and not host.startswith("[") else host.lower())
    authorities = sorted({entry for host in hosts for entry in (host, f"{host}:*")})
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=authorities,
        allowed_origins=[
            f"{scheme}://{host}" for scheme in ("http", "https") for host in authorities
        ],
    )


mcp = FastMCP(
    "surge-xt",
    instructions=INSTRUCTIONS,
    website_url=REPOSITORY_URL,
    host=_config.http_host,
    port=_config.http_port,
    transport_security=_http_security(_config),
)


# Clients show the server's own release, not the MCP SDK's.
mcp._mcp_server.version = __version__

_Tool = Callable[_P, dict[str, object]]


def _registry() -> InstanceRegistry:
    """Build after CLI port overrides, or on first use when embedded."""
    global _instances
    with _registry_lock:
        if _instances is None:
            _instances = InstanceRegistry(_config)
        return _instances


def _session() -> object:
    try:
        return mcp._mcp_server.request_context.session
    except LookupError:
        return mcp  # Direct Python and CLI calls outside an MCP request.


def _target() -> Instance:
    return _active.get() or _registry().resolve(_session())


def _routed(fn: _Tool[_P]) -> _Tool[_P]:
    """Bind a live call before taking edit locks. Nested tools inherit the same target."""

    @wraps(fn)
    def routed(*args: _P.args, **kwargs: _P.kwargs) -> dict[str, object]:
        name = kwargs.pop("instance", None)
        if name is None and _active.get() is not None:
            return fn(*args, **kwargs)
        if name is not None and not isinstance(name, str):
            return {"ok": False, "error": "Use an instance name from list_instances."}
        try:
            target = _registry().resolve(_session(), name)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        token = _active.set(target)
        try:
            result = fn(*args, **kwargs)
            if name is not None or target.name != "default":
                return {**result, "instance": target.name}
            return result
        finally:
            _active.reset(token)

    # FastMCP builds its schema from the callable signature. Add the common routing
    # keyword once, leaving the tool bodies and existing positional arguments intact.
    sig = inspect.signature(fn, eval_str=True)
    selector = inspect.Parameter(
        "instance", inspect.Parameter.KEYWORD_ONLY, default=None, annotation=str | None
    )
    routed.__signature__ = sig.replace(parameters=[*sig.parameters.values(), selector])  # type: ignore[attr-defined]
    return routed


def tool(
    title: str,
    *,
    live: bool = True,
    read_only: bool = False,
    destructive: bool = False,
    idempotent: bool = False,
) -> Callable[[_Tool[_P]], _Tool[_P]]:
    """Register a tool with client hints and keep blocking calls off the MCP event loop.

    read_only tools never change the synth or a file. destructive tools can discard unsaved
    patch edits or replace a file. Every tool talks only to the local synth and filesystem.
    """

    def register(fn: _Tool[_P]) -> _Tool[_P]:
        if live:
            fn = _routed(fn)

        @wraps(fn)
        async def invoke(*args: _P.args, **kwargs: _P.kwargs) -> dict[str, object]:
            cancelled = threading.Event()
            token = _cancelled.set(cancelled)
            try:
                return await asyncio.to_thread(fn, *args, **kwargs)
            except asyncio.CancelledError:
                cancelled.set()
                raise
            except (OSError, ValueError) as exc:
                return {"ok": False, "error": f"{exc}. Check the supplied path or surge_doctor."}

            finally:
                _cancelled.reset(token)

        mcp.add_tool(
            invoke,
            title=title,
            annotations=ToolAnnotations(
                title=title,
                readOnlyHint=read_only,
                destructiveHint=destructive,
                idempotentHint=idempotent or read_only,
                openWorldHint=False,
            ),
        )
        return fn

    return register


def edit(fn: Callable[_P, dict[str, object]]) -> Callable[_P, dict[str, object]]:
    """Keep each synth edit and its readback together across MCP sessions."""

    @wraps(fn)
    def invoke(*args: _P.args, **kwargs: _P.kwargs) -> dict[str, object]:
        with _target().edit_lock:
            cancelled = _cancelled.get()
            if cancelled is not None and cancelled.is_set():
                return {"ok": False, "error": "Edit canceled before dispatch."}
            return fn(*args, **kwargs)

    return invoke


def client() -> SurgeOscClient:
    return _target().client()


def _osc_error_hint(config: ServerConfig | None = None) -> str:
    config = config or _target().config
    return (
        "No reply from Surge XT. Open Surge XT 1.3.4, enable OSC In and OSC Out "
        "(Menu -> OSC Settings), and confirm Surge XT OSC In matches "
        f"SURGE_OSC_SEND_PORT ({config.osc_send_port}) and OSC Out matches "
        f"SURGE_OSC_RECV_PORT ({config.osc_recv_port})."
    )


@tool("Check the Surge XT connection", read_only=True)
def surge_status() -> dict[str, object]:
    """Report server config, OSC reachability, current patch, and render availability.
    reply_port_mode is direct when this server owns Surge XT's reply port. It is shared when
    another server on this machine owns the port and passes the replies on."""
    return {
        **_connection(_target()),
        "render": render.render_status(),
        "transport": _config.transport,
        "server_version": __version__,
    }


def _connection(target: Instance) -> dict[str, object]:
    config = target.config
    synth = target.client()
    result = synth.ping()
    patch = result.first_string() if result.ok else None
    connected = patch is not None
    protocol = "typed" if connected else "unknown"
    hint = None if connected else result.error_text or _osc_error_hint(config)
    if result.error_text == LEGACY_PATCH_ERROR:
        protocol = "legacy_text"
        probe = synth.query("/param/macro/1")
        connected = probe.first_float() is not None
        hint = (
            "The synth replied using legacy OSC. Note controls and parameter text readback are "
            "available. Surge XT 1.3.4 adds current-patch queries and modulation inspection."
        )
    return {
        "ok": connected,
        "instance": target.name,
        "connected": connected,
        "osc_listen_host": config.osc_listen_host,
        "osc_host": config.osc_host,
        "osc_send_port": config.osc_send_port,
        "osc_recv_port": config.osc_recv_port,
        "listen_error": synth.listen_error,
        "reply_port_mode": synth.reply_mode,
        "reply_port_guests": synth.reply_guests,
        "current_patch": patch,
        "osc_protocol": protocol,
        "last_observed_patch": synth.patch_notification()[1]
        if protocol == "legacy_text" and connected
        else None,
        "hint": hint,
    }


def _probe(target: Instance) -> dict[str, object]:
    try:
        status = _connection(target)
    except OSError as exc:
        status = {"connected": False, "hint": str(exc)}
    return {
        "name": target.name,
        "connected": status["connected"],
        "current_patch": status.get("current_patch"),
        "hint": status["hint"],
        "send_port": target.config.osc_send_port,
        "recv_port": target.config.osc_recv_port,
    }


@tool("List Surge XT instances", live=False, read_only=True)
def list_instances() -> dict[str, object]:
    """Check each configured synth and show this session's selected instance and port pairs."""
    selected = _target().name
    with ThreadPoolExecutor(max_workers=_PROBE_WORKERS) as pool:
        rows = list(pool.map(_probe, _registry().snapshot()))
    return {"ok": True, "selected": selected, "instances": rows}


@tool("Select a Surge XT instance", live=False, idempotent=True)
def select_instance(name: str) -> dict[str, object]:
    """Set this session's default target. An explicit instance overrides it for one call."""
    try:
        target = _registry().select(_session(), name)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "selected": target.name, "tip": "Check connectivity with surge_status."}


@tool("Register a Surge XT instance", live=False)
def register_instance(name: str, send_port: int, recv_port: int) -> dict[str, object]:
    """Register a synth on the configured host until restart. Use its OSC In as send_port
    and OSC Out as recv_port. Registration does not select the synth or verify connectivity."""
    try:
        target = _registry().register(name, send_port, recv_port)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {
        "ok": True,
        "instance": target.name,
        "send_port": send_port,
        "recv_port": recv_port,
        "tip": "Check this instance with surge_status before editing.",
    }


@tool("Follow synth changes", read_only=True)
def poll_osc_changes(
    cursor: str = "",
    prefix: str = "",
    limit: int = 50,
    wait_seconds: float = 0.0,
    watch_address: str = "",
) -> dict[str, object]:
    """Read observed changes or errors, optionally sampling one exact address on quiet hosts.
    Set watch_address before editing to establish a baseline. Resume with next_cursor and the same
    prefix. source is push or readback. missed counts events evicted before your cursor."""
    return client().changes(cursor, prefix, limit, wait_seconds, _cancelled.get(), watch_address)


@tool("Diagnose the Surge XT setup", read_only=True)
def surge_doctor() -> dict[str, object]:
    """Diagnose installation: patch roots found, patch counts, OSC settings, and fixes."""
    roots = []
    for root in patches.default_patch_roots():
        exists = root.path.is_dir()
        count = sum(1 for _ in patches.iter_patches(root)) if exists else 0
        roots.append(
            {"source": root.source, "path": str(root.path), "exists": exists, "patches": count}
        )
    status = surge_status()
    config = _target().config
    return {
        "surge_found": any(bool(r["exists"]) for r in roots),
        "roots": roots,
        "osc": status,
        "setup_steps": [
            "Install Surge XT 1.3.4 from https://surge-synthesizer.github.io/",
            "Open Surge XT standalone or as a plugin in your DAW.",
            f"Use OSC In {config.osc_send_port} and OSC Out {config.osc_recv_port}.",
            "Keep Surge XT open while using live tools; patch browsing works without it.",
        ],
    }


@tool("List patch categories", read_only=True, live=False)
def list_patch_categories(source: str = "") -> dict[str, object]:
    """List patch categories (Basses, Pads, Leads...) with counts. Works offline."""
    return {"categories": patches.list_categories(source=source)}


@tool("Browse patches", read_only=True, live=False)
def list_patches(
    category: str = "", search: str = "", source: str = "", limit: int = 50, offset: int = 0
) -> dict[str, object]:
    """Browse installed patches. Filters: category, source (factory/thirdparty/user) and a
    substring search over name, category and pack (the third-party author folder).
    Works offline; use load_patch to audition one and patch_info for its author and comment."""
    if not 1 <= limit <= 500 or offset < 0:
        return {"ok": False, "error": "Use limit 1-500 and a nonnegative offset."}
    found = patches.scan_patches(
        category=category, search=search, source=source, limit=limit + 1, offset=offset
    )
    return {
        "count": min(limit, len(found)),
        "next_offset": offset + limit if len(found) > limit else None,
        "patches": [
            {
                "name": p.name,
                "category": p.category,
                "source": p.source,
                "pack": p.pack,
                "path": p.path,
            }
            for p in found[:limit]
        ],
    }


@tool("Read patch file details", read_only=True, live=False)
def patch_info(name: str = "", path: str = "") -> dict[str, object]:
    """Read a patch file's author, comment, category and license. Works offline.
    Pass a library name as load_patch accepts it, or an .fxp path."""
    details: dict[str, object] = {}
    if path.strip():
        target = patches.fxp_path(Path(path.strip()).expanduser())
    else:
        found = patches.find_patch(name)
        if found is None:
            return {"ok": False, "error": f"No patch matching {name!r}. Try list_patches."}
        target = Path(found.path)
        details.update(source=found.source, folder=found.category, pack=found.pack)
    if not target.is_file():
        return {"ok": False, "error": f"Patch file does not exist: {target}"}
    try:
        meta = patches.read_metadata(target)
    except ValueError as exc:
        return {
            "ok": False,
            "path": str(target),
            "error": f"{exc} Load the patch and use describe_patch instead.",
        }
    return {"ok": True, "path": str(target), **details, **meta}


def _patch_readback(
    expected: Path | None, previous: str | None = None, *, category: bool = False, revision: int = 0
) -> dict[str, object]:
    deadline = time.monotonic() + _config.patch_timeout
    synth = client()
    local = _config.osc_host in ("localhost", "127.0.0.1")
    prior = patches.reported_patch(previous, local=local) if previous else None
    target = patches.reported_patch(str(expected), local=local) if expected is not None else None
    legacy = False
    observed = None
    error = None
    while (remaining := deadline - time.monotonic()) > 0:
        if not legacy:
            reply = synth.query("/patch", timeout=min(remaining, _VERIFY_QUERY_TIMEOUT_S))
            error = reply.error_text
            legacy = error == LEGACY_PATCH_ERROR
            if error and not legacy:
                break
            observed = reply.first_string()
        if legacy:
            error = None
            sequence, path = synth.patch_notification(
                revision, max(0.0, deadline - time.monotonic())
            )
            if sequence <= revision:
                break
            revision, observed = sequence, path
        if observed and observed != "<unknown patch>":
            if target is not None:
                matched = patches.matches_reported_patch(observed, target, local=local)
            else:
                current = patches.reported_patch(observed, local=local)
                matched = prior is None or (
                    current != prior and (not category or current.parent != prior.parent)
                )
            if matched:
                return {
                    "ok": True,
                    "verified": True,
                    "loaded": True,
                    "current_patch": observed,
                    "confirmation": "patch load notification" if legacy else "current patch query",
                }
        if not legacy:
            time.sleep(0.05)
    return {
        "ok": False,
        "loaded": False,
        "verified": False,
        "current_patch": observed,
        "error": error or "Patch change unconfirmed. Check surge_status.",
    }


@tool("Load a patch", destructive=True, idempotent=True)
@edit
def load_patch(
    name: str = "", path: str = "", user: bool = False, use_synth_user_folder: bool = False
) -> dict[str, object]:
    """Load by library name or file path and verify the reported patch path."""
    details: dict[str, object] = {}
    if use_synth_user_folder:
        if not path.strip() or Path(path).anchor:
            return {"ok": False, "loaded": False, "error": "Supply a relative user-library path."}
        user = True
    if path.strip():
        try:
            target = patches.patch_path(path, user and not Path(path).is_absolute())
        except ValueError as exc:
            return {"ok": False, "loaded": False, "error": str(exc)}
    else:
        found = patches.find_patch(name)
        if found is None:
            return {
                "ok": False,
                "loaded": False,
                "error": f"No patch matching {name!r}. Try list_patches.",
            }
        target = Path(found.path)
        details.update(name=found.name, source=found.source, category=found.category)
    if _config.osc_host in ("localhost", "127.0.0.1") and not target.is_file():
        return {"ok": False, "loaded": False, "error": f"Patch file does not exist: {target}"}
    via = "load_user" if use_synth_user_folder and not client().uses_legacy_protocol() else "load"
    argument = (
        patches.user_patch_argument(target) if via == "load_user" else str(target.with_suffix(""))
    )
    return {
        **details,
        "via": via,
        "patch": str(target),
        "path": str(target),
        **_change_patch(f"/patch/{via}", argument, expected=target),
    }


def _write_patch(target: Path, native_user: bool) -> bool:
    before = patches.saved_file_state(target)
    if native_user and not client().uses_legacy_protocol():
        client().send("/patch/save_user", patches.user_patch_argument(target))
    else:
        client().send("/patch/save", str(target.with_suffix("")))
    deadline = time.monotonic() + _config.patch_timeout
    while time.monotonic() < deadline:
        after = patches.saved_file_state(target)
        if after is not None and before != after:
            return True
        time.sleep(0.05)
    return False


def _save_by_metadata(overwrite: bool) -> dict[str, object]:
    root = patches.user_patches_dir()
    if root is None:
        raise ValueError("Configure a shared user patch library or supply an explicit name.")
    root.mkdir(parents=True, exist_ok=True)
    # Stage outside the scanned library. Some DAW hosts defer the unnamed save callback.
    with tempfile.TemporaryDirectory(prefix="surge-metadata-", dir=root.parent) as folder:
        snapshot = Path(folder) / "capture.fxp"
        if not _write_patch(snapshot, False):
            raise ValueError("Could not capture current patch metadata. Check surge_status.")
        target, native_name_safe = patches.metadata_destination(snapshot)
        target.parent.mkdir(parents=True, exist_ok=True)
        before = patches.saved_file_state(target)
        if overwrite and native_name_safe:
            client().send("/patch/save")
            deadline = time.monotonic() + min(_config.patch_timeout, _VERIFY_DEADLINE_S)
            while time.monotonic() < deadline:
                after = patches.saved_file_state(target)
                if after is not None and after != before:
                    return _saved(target, "metadata")
                time.sleep(0.05)
        patches.publish_patch(snapshot, target, overwrite)
        return _saved(target, "metadata snapshot")


def _saved(target: Path, via: str) -> dict[str, object]:
    return {
        "ok": True,
        "saved": True,
        "verified": True,
        "name": target.stem,
        "path": str(target),
        "via": via,
    }


@tool("Save the current patch", destructive=True)
@edit
def save_patch(
    name: str | None = None,
    user: bool = True,
    overwrite: bool = False,
    use_synth_user_folder: bool = False,
) -> dict[str, object]:
    """Save and verify an FXP. Omit the name for the synth's metadata-derived name/category.
    Protected creations use a shared path. Native user overwrites use save_user."""
    # All instances share the FXP library. A concurrent overwrite could otherwise
    # be mistaken for confirmation of this synth's save.
    with _save_lock:
        return _save_patch(name, user, overwrite, use_synth_user_folder)


def _save_patch(
    name: str | None, user: bool, overwrite: bool, use_synth_user_folder: bool
) -> dict[str, object]:
    try:
        if name is None:
            if not user:
                raise ValueError("Provide a name when saving outside the user patch library.")
            return _save_by_metadata(overwrite)
        if use_synth_user_folder and (not user or Path(name).anchor):
            raise ValueError("Use a relative name with user=True for the synth user library.")
        target = patches.patch_path(name, user)
        if not target.parent.is_dir():
            if not user:
                raise ValueError("Choose an existing output directory.")
            target.parent.mkdir(parents=True, exist_ok=True)
        reservation = None
        if not overwrite:
            try:
                with target.open("xb") as empty:
                    reservation = os.fstat(empty.fileno())
            except FileExistsError:
                raise ValueError(
                    "Patch already exists. Choose another name or set overwrite=True."
                ) from None
        # Native save_user allows overwrites unconditionally. Use the reserved absolute name
        # for an exclusive creation so a mismatched user root cannot overwrite another patch.
        native = use_synth_user_folder and overwrite and not client().uses_legacy_protocol()
        try:
            if _write_patch(target, native):
                return _saved(target, "save_user" if native else "save")
        finally:
            if reservation is not None and target.exists():
                state = target.stat()
                if state.st_size == 0 and os.path.samestat(reservation, state):
                    target.unlink()
        raise ValueError(
            f"No fresh FXP at {target}. Check OSC, the shared directory and SURGE_PATCH_TIMEOUT."
        )
    except (ValueError, OSError) as exc:
        return {"ok": False, "saved": False, "verified": False, "error": str(exc)}


def _change_patch(
    command: str,
    *args: str,
    expected: Path | None = None,
    previous: str | None = None,
    category: bool = False,
) -> dict[str, object]:
    synth = client()
    target = _target()
    with target.playback_lock:
        target.changing_patch = True
        if target.playback is not None:
            target.playback.set()
    try:
        with target.playback_lock:
            target.voices.release_owned(synth.send, list(target.voices.held.values()))
        if expected is not None and expected.is_file():
            before = synth.ping().first_string()
            local = _config.osc_host in ("localhost", "127.0.0.1")
            reported = patches.reported_patch(str(expected), local=local)
            if before and patches.matches_reported_patch(before, reported, local=local):
                # A stale /q/patch reply for the same path cannot prove a reload. Force two
                # observable path transitions using identical patch bytes and the original basename.
                folder = None if local else expected.parent
                with tempfile.TemporaryDirectory(prefix="surge-reload-", dir=folder) as work:
                    alternate = Path(work) / expected.name
                    shutil.copyfile(expected, alternate)
                    synth.send("/patch/load", str(alternate.with_suffix("")))
                    first = _patch_readback(alternate)
                    if not first["ok"]:
                        synth.send(command, *args)
                        return {
                            "ok": False,
                            "loaded": False,
                            "verified": False,
                            "error": "Reload unconfirmed. Check surge_status.",
                        }
                    revision, _ = synth.patch_notification()
                    synth.send(command, *args)
                    return _patch_readback(expected, revision=revision)
        revision, _ = synth.patch_notification()
        synth.send(command, *args)
        return _patch_readback(expected, previous, category=category, revision=revision)
    finally:
        with target.playback_lock:
            target.changing_patch = False


def _browse_patch(address: str, *, category: bool = False) -> dict[str, object]:
    synth = client()
    probe = synth.ping()
    previous = probe.first_string()
    if probe.error_text == LEGACY_PATCH_ERROR:
        _, previous = synth.patch_notification()
    elif previous is None:
        return {"ok": False, "loaded": False, "error": _osc_error_hint()}
    if (
        previous
        and address in ("/patch/incr", "/patch/decr")
        and _config.osc_host in ("localhost", "127.0.0.1")
    ):
        current = patches.fxp_path(Path(previous))
        neighbor = patches.category_step(current, previous=address == "/patch/decr")
        if neighbor is not None:
            if current.resolve() == neighbor:
                return {
                    "ok": False,
                    "loaded": False,
                    "verified": False,
                    "current_patch": previous,
                    "error": (
                        "This category contains only one patch. Use next_patch(category=true)."
                    ),
                }
            # File loads and native saves can leave Surge's browser index in another category.
            # Select from the sounding patch's directory and verify the requested neighbor.
            return _change_patch("/patch/load", str(neighbor.with_suffix("")), expected=neighbor)
    return _change_patch(address, previous=previous, category=category)


@tool("Load a random patch", destructive=True)
@edit
def random_patch() -> dict[str, object]:
    """Load a random patch and check the current patch changed."""
    return _browse_patch("/patch/random")


@tool("Step to the next patch", destructive=True)
@edit
def next_patch(previous: bool = False, category: bool = False) -> dict[str, object]:
    """Step within the current category, or switch categories with category=True."""
    step = "decr" if previous else "incr"
    return _browse_patch(f"/patch/{step}{'_category' if category else ''}", category=category)


@tool("List curated parameters", read_only=True, live=False)
def list_parameters(section: str = "", search: str = "") -> dict[str, object]:
    """List curated sound-design parameters by section (oscillator, mixer,
    filter, envelope, lfo, amp, scene, global, macro) or search words. For the
    full live catalog of several hundred parameters, Surge XT must be running."""
    found = catalog.search_catalog(query=search, section=section)
    return {
        "count": len(found),
        "sections": list(catalog.sections()),
        "parameters": [
            {
                "key": s.key,
                "address": s.address,
                "section": s.section,
                "description": s.description,
                "kind": s.kind,
                "min": s.minimum,
                "max": s.maximum,
                "choices": list(s.choices),
            }
            for s in found
        ],
        "note": (
            "float = normalized 0.0-1.0; int = raw value in [min, max]; "
            "bool = 0/1. Use get_parameter for live display values."
        ),
    }


def _doc_info(result: QueryResult) -> dict[str, object] | None:
    """Extract (name, kind, min, max) from /doc replies, if present."""
    for reply in result.replies:
        if reply.address == f"/doc{result.address}":
            return catalog.read_doc(reply.args)
    return None


def _options(result: QueryResult) -> dict[str, float]:
    return {
        reply.address.rsplit("/", 1)[1][:-1]: float(reply.args[0])
        for reply in result.replies
        if reply.address.startswith(result.address + "/")
        and reply.address.endswith("+")
        and reply.args
        and isinstance(reply.args[0], (int, float))
    }


@tool("Search live parameters", read_only=True)
def discover_parameters(
    search: str = "",
    prefix: str = "",
    offset: int = 0,
    limit: int = 50,
    include_disabled: bool = False,
) -> dict[str, object]:
    """Search a fresh live parameter dump by address or name. Page with next_offset.
    Value is the OSC wire value. For floats min/max describe the synth's internal range."""
    if offset < 0 or not 1 <= limit <= 500:
        return {"ok": False, "error": "Use limit 1-500 and a nonnegative offset."}
    result = client().query("/all_params")
    rows = catalog.live_parameters(result)
    if not result.ok or not rows:
        return {"ok": False, "error": result.error_text or _osc_error_hint()}
    needle = search.casefold().strip()
    filtered = [
        r
        for r in rows
        if str(r["address"]).startswith(prefix)
        and (include_disabled or r.get("name") != "Disabled")
        and needle in f"{r['address']} {r.get('name', '')}".casefold()
    ]
    page = filtered[offset : offset + limit]
    return {
        "ok": True,
        "observed": len(rows),
        "total": len(filtered),
        "count": len(page),
        "next_offset": offset + limit if offset + limit < len(filtered) else None,
        "parameters": page,
        "note": "UDP dump reports observed values. Query individual controls for fresh readback.",
    }


@tool("Capture parameter values", read_only=True)
@edit
def capture_parameters(parameters: list[str], scene: str = "a", osc: int = 1) -> dict[str, object]:
    """Capture selected live values as reusable apply_recipe steps for A/B comparisons."""
    if not 1 <= len(parameters) <= 64:
        return {"ok": False, "error": "Select 1-64 parameters."}
    steps = []
    for name in parameters:
        result = get_parameter(name, scene, osc)
        if not result["ok"]:
            return {"ok": False, "parameter": name, "error": result["error"]}
        steps.append(
            {"address": result["address"], "value": result["value"], "display": result["display"]}
        )
    return {"ok": True, "steps": steps}


@tool("List effect slots", read_only=True)
def list_effects() -> dict[str, object]:
    """Inspect the live scene, send and global effect slot types."""
    result = client().query("/all_params")
    slots = [
        r
        for r in catalog.live_parameters(result)
        if str(r["address"]).startswith("/param/fx/") and str(r["address"]).endswith("/type")
    ]
    if not slots or not result.ok:
        return {"ok": False, "error": result.error_text or _osc_error_hint()}
    return {
        "ok": True,
        "slots": slots,
        "types": list(catalog.EFFECT_TYPES),
        "count": len(slots),
        "tip": "Search discover_parameters with the slot prefix for its current controls.",
    }


@tool("Set or bypass an effect", idempotent=True)
@edit
def set_effect(
    chain: str, slot: int, effect_type: int | str | None = None, bypass: bool | None = None
) -> dict[str, object]:
    """Set an effect by name or wire ID, or bypass a slot in a, b, send or global."""
    chain = chain.lower()
    if chain not in ("a", "b", "send", "global") or not 1 <= slot <= 4:
        return {"ok": False, "error": "Select a/b/send/global and slot 1-4."}
    if effect_type is None and bypass is None:
        return {"ok": False, "error": "Supply effect_type or bypass."}
    base = f"/param/fx/{chain}/{slot}"
    changes = []
    if isinstance(effect_type, str):
        resolved = catalog.effect_id(effect_type)
        if resolved is None:
            return {
                "ok": False,
                "error": "Use an effect name from list_effects.types or a numeric ID.",
            }
        effect_type = resolved
    if effect_type is not None:
        change = set_parameter(base + "/type", effect_type)
        if not change["ok"]:
            return change
        changes.append(change)
    if bypass is not None:
        address = base + "/deactivate"
        client().send(address, float(bypass))
        matched, observed, _ = _verify(address, float(bypass), "bool")
        changes.append({"address": address, "verified": matched, "observed": observed})
        if not matched:
            return {
                "ok": False,
                "changes": changes,
                "error": "Surge did not confirm the bypass state.",
            }
    return {"ok": True, "changes": changes}


def _deform_choices(address: str) -> dict[int, str] | None:
    parent = catalog.deform_type_address(address)
    algorithm = None
    if parent:
        value = client().query(parent).first_float()
        if value is None or not value.is_integer():
            raise ValueError(f"Could not read active algorithm at {parent}. Retry get_parameter.")
        algorithm = int(value)
    return catalog.deform_modes(address, algorithm)


@tool("Set a parameter option", idempotent=True)
@edit
def set_parameter_option(
    parameter: str, option: str, value: int, scene: str = "a", osc: int = 1
) -> dict[str, object]:
    """Set an advertised option, including deform. get_parameter lists active deform choices."""
    address = catalog.resolve_address(parameter, scene=scene, osc=osc)
    if address is None:
        return {"ok": False, "error": "Select a known parameter or a raw /param address."}
    if option not in catalog.PARAMETER_OPTIONS or catalog.option_parts(address):
        return {"ok": False, "error": "Choose an option advertised on the base parameter."}
    result = set_parameter(f"{address}/{option}+", value)
    return {**result, "address": address, "option": option}


def _option_error(address: str, option: str, value: float) -> str | None:
    if option == "deform":
        valid = float(value).is_integer() and wire_integer(int(value))
    else:
        valid = value in ((-1, 0, 1) if option == "curve" else (0, 1))
    if not valid:
        return "Use 0/1, curve -1/0/1, or an exact OSC float32 integer for deform."
    probe = client().query(address)
    if not probe.ok or option not in _options(probe):
        return probe.error_text or "Option unavailable. Check get_parameter.options."
    if option == "deform":
        try:
            choices = _deform_choices(address)
        except ValueError as exc:
            return str(exc)
        if choices is not None and value not in choices:
            return "Choose one of the active deform modes: " + ", ".join(str(k) for k in choices)
    return None


def _coerce_value(kind: str, minimum: float, maximum: float, value: float) -> float | None:
    """Validate a value against a wire kind. Returns the wire value or None."""
    if kind == "float":
        return float(value) if 0.0 <= value <= 1.0 else None
    if kind == "bool":
        return float(value) if value in (0.0, 1.0) else None
    if kind == "int":
        if float(value).is_integer() and minimum <= value <= maximum and wire_integer(int(value)):
            return float(int(value))
        return None
    return None


def _kind_error(address: str, kind: str, minimum: float, maximum: float) -> str:
    if kind == "float":
        return f"Value for {address} must be normalized 0.0-1.0."
    if kind == "bool":
        return f"Value for {address} must be 0 or 1."
    return f"Value for {address} must be a whole number {minimum:g}-{maximum:g}."


_VERIFY_DEADLINE_S = 2.5
_VERIFY_QUERY_TIMEOUT_S = 0.8
_FLOAT_TOLERANCE = 0.0001
# Legacy macro smoothing approaches the target asymptotically.
_MACRO_TOLERANCE = 0.001
_BATCH_VERIFY_SECONDS = 15.0


def _verify(
    address: str, expected: float, kind: str, *, batch_deadline: float | None = None
) -> tuple[bool, float | None, str | None]:
    """Poll Surge XT until it confirms the value (it applies sets async).

    Returns (verified, observed_value, display). Observed/display carry the
    last seen state so callers can report honestly when confirmation fails.
    """
    deadline = time.monotonic() + _VERIFY_DEADLINE_S
    if batch_deadline is not None:
        deadline = min(deadline, batch_deadline)
    parts = catalog.option_parts(address)
    tolerance = _MACRO_TOLERANCE if address.startswith("/param/macro/") else _FLOAT_TOLERANCE
    observed: float | None = None
    display: str | None = None
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False, observed, display
        result = client().query(
            parts[0] if parts else address, timeout=min(remaining, _VERIFY_QUERY_TIMEOUT_S)
        )
        value = _options(result).get(parts[1]) if parts and result.ok else result.first_float()
        if value is not None:
            observed = value
            if not parts:
                display = result.first_string() or display
            matched = abs(value - expected) <= tolerance if kind == "float" else value == expected
            if matched:
                return True, observed, display
        if time.monotonic() >= deadline:
            return False, observed, display
        time.sleep(0.05)


@tool("Read a parameter", read_only=True)
def get_parameter(parameter: str, scene: str = "a", osc: int = 1) -> dict[str, object]:
    """Read a parameter's live value, wire kind, and Surge XT display string.
    Accepts a friendly key (filter1_cutoff, osc_pitch) or a raw /param/... address."""
    address = catalog.resolve_address(parameter, scene=scene, osc=osc)
    if address is None:
        return {"ok": False, "error": f"Unknown parameter {parameter!r}. See list_parameters."}
    if parts := catalog.option_parts(address):
        result = client().query(parts[0])
        value = _options(result).get(parts[1])
        if not result.ok or value is None:
            return {
                "ok": False,
                "address": address,
                "error": result.error_text or "Option unavailable. Query the base parameter.",
            }
        return {
            "ok": True,
            "address": address,
            "value": value,
            "display": None,
            "doc": {"kind": "int" if parts[1] in ("deform", "curve") else "bool"},
            "options": {},
        }
    result = client().query(address)
    if result.first_float() is None:
        return {"ok": False, "address": address, "error": result.error_text or _osc_error_hint()}
    display = result.first_string()
    info = _doc_info(result) or {}
    options = _options(result)
    extra: dict[str, object] = {}
    if "deform" in options:
        try:
            extra["deform_modes"] = _deform_choices(address)
        except ValueError as exc:
            extra["deform_modes"] = None
            extra["deform_hint"] = str(exc)
    if not info:
        for reply in result.replies:
            if reply.address == address and (legacy := legacy_parameter(reply.args)):
                info = {"kind": legacy[2], "source": "legacy parameter text"}
                break
    return {
        "ok": True,
        "address": address,
        "value": result.first_float(),
        "display": display,
        "doc": info,
        "options": options,
        **extra,
    }


def _wire_bounds(address: str) -> tuple[str, float, float] | str:
    if address.startswith("/param/fx/") and address.endswith("/deactivate"):
        return "bool", 0.0, 1.0
    spec = catalog.spec_for_address(address)
    # Generic oscillator controls change type/function with oscillator algorithm.
    if spec is not None and not address.rsplit("/", 1)[1].startswith("param"):
        return spec.kind, spec.minimum, spec.maximum
    probe = client().query(address)
    doc = _doc_info(probe)
    if probe.ok and doc is None:
        for reply in probe.replies:
            if reply.address == address and (legacy := legacy_parameter(reply.args)):
                if legacy[2] in ("bool", "float"):
                    return legacy[2], 0.0, 1.0
                # Discrete text replies omit bounds. Use a curated range when known.
                bounds = ("int", float(-(2**31)), float(2**31 - 1))
                if spec is not None and spec.kind in ("bool", "int"):
                    bounds = (spec.kind, spec.minimum, spec.maximum)
                return bounds
    if not probe.ok or doc is None:
        return probe.error_text or f"No parameter metadata for {address}. Use discover_parameters."
    return str(doc["kind"]), float(str(doc["min"])), float(str(doc["max"]))


@tool("Set a parameter", idempotent=True)
@edit
def set_parameter(
    parameter: str, value: float, scene: str = "a", osc: int = 1
) -> dict[str, object]:
    """Set any parameter. Floats take normalized 0.0-1.0, ints take raw values
    (e.g. oscillator type 0-11), bools take 0/1. Accepts a friendly key or a
    raw /param/... OSC address (Surge XT is queried for its kind first)."""
    address = catalog.resolve_address(parameter, scene=scene, osc=osc)
    if address is None:
        return {"ok": False, "error": f"Unknown parameter {parameter!r}. See list_parameters."}
    prepared = _prepare_move(address, value)
    if isinstance(prepared, str):
        return {"ok": False, "address": address, "error": prepared}
    _, wire, kind = prepared
    client().send(address, wire)
    verified, observed, display = _verify(address, wire, kind)
    if not verified:
        return {
            "ok": False,
            "address": address,
            "value": wire,
            "kind": kind,
            "verified": False,
            "observed": observed,
            "display": display,
            "error": (
                "Sent, but Surge XT did not confirm the new value within "
                f"{_VERIFY_DEADLINE_S:.1f}s (last seen: {display or observed}). "
                "Is Surge XT running with OSC In/Out enabled? Retry or check surge_doctor."
            ),
        }
    return {
        "ok": True,
        "address": address,
        "value": wire,
        "kind": kind,
        "verified": True,
        "observed": observed,
        "display": display,
    }


_ENVELOPE_STAGES = ("attack", "decay", "sustain", "release")
_OSC_CONTROLS = 7
_EFFECT_CONTROLS = 12
_EFFECT_CHAINS = ("a", "b", "send", "global")
_Rows = dict[str, dict[str, object]]


def _named_controls(rows: _Rows, base: str, count: int) -> dict[str, object]:
    """Numbered controls under their current names. The active algorithm decides the names."""
    controls: dict[str, object] = {}
    for number in range(1, count + 1):
        row = rows.get(f"{base}/param{number}")
        if row is not None and row.get("name") != "Disabled":
            controls[str(row.get("name") or f"param{number}")] = row.get("display")
    return controls


def _describe_scene(rows: _Rows, scene: str) -> dict[str, object]:
    def shown(suffix: str) -> object:
        row = rows.get(f"/param/{scene}/{suffix}")
        return None if row is None else row.get("display") or row.get("value")

    def switched_on(suffix: str) -> bool | None:
        row = rows.get(f"/param/{scene}/{suffix}")
        return None if row is None else bool(row.get("value"))

    return {
        "play_mode": shown("play_mode"),
        "octave": shown("octave"),
        "pitch": shown("pitch"),
        "portamento": shown("portamento"),
        "highpass": shown("highpass"),
        "oscillators": [
            {
                "osc": number,
                "type": shown(f"osc/{number}/type"),
                "octave": shown(f"osc/{number}/octave"),
                "pitch": shown(f"osc/{number}/pitch"),
                "level": shown(f"mixer/osc{number}/volume"),
                "muted": switched_on(f"mixer/osc{number}/mute"),
                "controls": _named_controls(rows, f"/param/{scene}/osc/{number}", _OSC_CONTROLS),
            }
            for number in (1, 2, 3)
        ],
        "noise": {
            "level": shown("mixer/noise/volume"),
            "muted": switched_on("mixer/noise/mute"),
        },
        "fm": {"routing": shown("osc/fm_routing"), "depth": shown("osc/fm_depth")},
        "filters": [
            {
                "filter": unit,
                "type": shown(f"filter/{unit}/type"),
                "subtype": shown(f"filter/{unit}/subtype"),
                "cutoff": shown(f"filter/{unit}/cutoff"),
                "resonance": shown(f"filter/{unit}/resonance"),
                "envelope_amount": shown(f"filter/{unit}/feg_amount"),
                "keytrack": shown(f"filter/{unit}/keytrack"),
            }
            for unit in (1, 2)
        ],
        "filter_config": shown("filter/config"),
        "filter_balance": shown("filter/balance"),
        "filter_feedback": shown("filter/feedback"),
        "waveshaper": {"type": shown("waveshaper/type"), "drive": shown("waveshaper/drive")},
        "amp_envelope": {stage: shown(f"aeg/{stage}") for stage in _ENVELOPE_STAGES},
        "filter_envelope": {stage: shown(f"feg/{stage}") for stage in _ENVELOPE_STAGES},
        "amp": {
            "volume": shown("amp/volume"),
            "pan": shown("amp/pan"),
            "width": shown("amp/width"),
        },
    }


def _describe_effects(rows: _Rows) -> list[dict[str, object]]:
    effects: list[dict[str, object]] = []
    for chain in _EFFECT_CHAINS:
        for slot in range(1, 5):
            base = f"/param/fx/{chain}/{slot}"
            kind = rows.get(f"{base}/type")
            if kind is None or not kind.get("value"):
                continue
            bypass = client().query(f"{base}/deactivate", timeout=_VERIFY_QUERY_TIMEOUT_S)
            state = bypass.first_float()
            effects.append(
                {
                    "chain": chain,
                    "slot": slot,
                    "type": kind.get("display") or kind.get("value"),
                    "bypassed": None if state is None else bool(state),
                    "controls": _named_controls(rows, base, _EFFECT_CONTROLS),
                }
            )
    return effects


def _describe_lfos(rows: _Rows, routes: list[dict[str, object]]) -> list[dict[str, object]]:
    """Shape and rate of each LFO that drives a route. Unused LFOs stay out of the summary."""
    lfos: list[dict[str, object]] = []
    seen: set[str] = set()
    for route in routes:
        parts = str(route["source"]).split("/")
        if len(parts) < 2 or parts[1][:5] not in ("vlfo_", "slfo_") or "/".join(parts[:2]) in seen:
            continue
        seen.add("/".join(parts[:2]))
        family, _, number = parts[1].partition("_")
        base = f"/param/{parts[0]}/{family}/{number}"
        lfos.append(
            {
                "source": "/".join(parts[:2]),
                "shape": (rows.get(f"{base}/type") or {}).get("display"),
                "rate": (rows.get(f"{base}/rate") or {}).get("display"),
                "amplitude": (rows.get(f"{base}/amplitude") or {}).get("display"),
            }
        )
    return lfos


@tool("Describe the current patch", read_only=True)
@edit
def describe_patch(both_scenes: bool = False) -> dict[str, object]:
    """Summarize the sounding patch in one call: oscillators, mixer, filters, envelopes, active
    effects, macros and modulation routes, in Surge XT's own display units. Scene B is included
    when the scene mode uses it or both_scenes is true. Use get_parameter for one control and
    discover_parameters for the complete parameter list. Edits made through this server wait
    until the summary is complete, so it describes one state."""
    synth = client()
    result = synth.query("/all_params")
    rows: _Rows = {str(row["address"]): row for row in catalog.live_parameters(result)}
    if not result.ok or not rows:
        return {"ok": False, "error": result.error_text or _osc_error_hint()}

    def shown(address: str) -> object:
        row = rows.get(address)
        return None if row is None else row.get("display") or row.get("value")

    patch = synth.ping().first_string()
    local = _config.osc_host in ("localhost", "127.0.0.1")
    reported = patches.reported_patch(patch, local=local) if patch else None
    mode = rows.get("/param/global/scene_mode", {}).get("value")
    active = "b" if rows.get("/param/global/active_scene", {}).get("value") else "a"
    scenes = ("a", "b") if both_scenes or mode else (active,)
    listing = list_modulations()
    listed = bool(listing["ok"]) and isinstance(listing["routes"], list)
    routes: list[dict[str, object]] = listing["routes"] if listed else []  # type: ignore[assignment]
    effects = _describe_effects(rows)
    # A section that could not be read is named, so an empty list is never mistaken for it.
    incomplete = [] if listed else ["modulation"]
    if any(effect["bypassed"] is None for effect in effects):
        incomplete.append("effect bypass")
    return {
        "ok": True,
        "complete": not incomplete,
        "incomplete": incomplete,
        "patch": patch,
        "name": reported.stem if reported else None,
        "category": reported.parent.name if reported else None,
        "scene_mode": shown("/param/global/scene_mode"),
        "active_scene": active,
        "polyphony_limit": shown("/param/global/polyphony_limit"),
        "character": shown("/param/global/character"),
        "volume": shown("/param/global/volume"),
        "fx_bypass": shown("/param/fx/chain_bypass"),
        "scenes": {scene: _describe_scene(rows, scene) for scene in scenes},
        "effects": effects,
        "macros": [
            {"macro": number, "value": row.get("value"), "display": row.get("display")}
            for number in range(1, 9)
            if (row := rows.get(f"/param/macro/{number}")) is not None
        ],
        "modulation": routes if listed else None,
        "modulation_error": None if listed else listing.get("error"),
        "lfos": _describe_lfos(rows, routes),
        "observed": len(rows),
        "note": (
            "Values are Surge XT display strings from one UDP dump. Oscillator and effect "
            "controls are named by the active algorithm."
        ),
    }


@tool("Design a sound from words", read_only=True, live=False)
def design_sound(description: str, scene: str = "a") -> dict[str, object]:
    """Turn a plain-English sound description ("dark punchy bass", "wide evolving
    pad with reverb") into an inspectable recipe in real units. Load start_patch, then pass
    steps and modulations to apply_recipe. Nothing changes until then. Works offline."""
    if scene.lower() not in ("a", "b") or not description.strip():
        return {"ok": False, "error": "Describe a sound and select scene a or b."}
    recipe = recipes.design_sound(description, scene=scene)
    return {
        "ok": True,
        "title": recipe.title,
        "start_patch": recipe.start_patch,
        "start_category": recipe.start_category,
        "audition": recipe.audition,
        "notes": recipe.notes,
        "steps": [
            {"address": s.address, "value": s.value, "reason": s.reason} for s in recipe.steps
        ],
        "modulations": [
            {"source": m.source, "target": m.target, "depth": m.depth, "reason": m.reason}
            for m in recipe.modulations
        ],
    }


def _recipe_step(step: dict[str, object]) -> tuple[str, float] | str:
    address = str(step.get("address", ""))
    if not address.startswith("/param/") or catalog.resolve_address(address) != address:
        return f"Step needs a concrete /param/... address: {address!r}."
    raw = step.get("value")
    if not isinstance(raw, (int, float, str)):
        return f"Missing numeric value for {address}."
    try:
        return address, float(raw)
    except (ValueError, OverflowError):
        return f"Bad value for {address}."


def _recipe_route(route: dict[str, object]) -> tuple[str, str, float, str] | str:
    source, target, depth = (
        str(route.get("source", "")),
        str(route.get("target", "")),
        route.get("depth"),
    )
    if isinstance(depth, bool) or not isinstance(depth, (int, float)) or not -1.0 <= depth <= 1.0:
        return f"Modulation {source!r} needs a depth from -1 to 1."
    scene = target[7] if target.startswith(("/param/a/", "/param/b/")) else "a"
    try:
        _mod_addresses(source, target, scene, 1, 0)
    except ValueError as exc:
        return str(exc)
    return source, target, float(depth), scene


def _prepare_move(address: str, value: float) -> tuple[str, float, str] | str:
    if parts := catalog.option_parts(address):
        error = _option_error(parts[0], parts[1], value)
        if error:
            return error
        return address, float(value), "int" if parts[1] in ("deform", "curve") else "bool"
    bounds = _wire_bounds(address)
    if isinstance(bounds, str):
        return bounds
    kind, minimum, maximum = bounds
    wire = _coerce_value(kind, minimum, maximum, value)
    if wire is None:
        return _kind_error(address, kind, minimum, maximum)
    return address, wire, kind


_MAX_RECIPE_STEPS = 64
_MAX_RECIPE_ROUTES = 16
_Move = tuple[str, float, str]
_Route = tuple[str, str, float, str]
_RecipePlan = tuple[list[tuple[str, float]], dict[int, _Move], list[_Route]]


def _plan_recipe(
    steps: list[dict[str, object]], routes: list[dict[str, object]]
) -> _RecipePlan | str:
    """Check everything that can be checked before the first packet leaves."""
    if not 1 <= len(steps) <= _MAX_RECIPE_STEPS or len(routes) > _MAX_RECIPE_ROUTES:
        return "Supply 1-64 recipe steps and up to 16 modulations."
    moves: list[tuple[str, float]] = []
    settled: dict[int, _Move] = {}
    scopes: list[str] = []
    for index, step in enumerate(steps):
        parsed = _recipe_step(step)
        if isinstance(parsed, str):
            return parsed
        address, value = parsed
        moves.append(parsed)
        # A type chosen earlier in this recipe redefines its numbered controls.
        if not address.startswith(tuple(scopes)):
            move = _prepare_move(address, value)
            if isinstance(move, str):
                return move
            settled[index] = move
        if scope := catalog.algorithm_scope(address):
            scopes.append(scope)
    planned: list[_Route] = []
    for route in routes:
        plan = _recipe_route(route)
        if isinstance(plan, str):
            return plan
        planned.append(plan)
    return moves, settled, planned


def _send_recipe(
    moves: list[tuple[str, float]], settled: dict[int, _Move]
) -> tuple[list[dict[str, object]], list[_Move], str | None]:
    """Send in order. The error is set when the recipe stopped before its last step."""
    applied: list[dict[str, object]] = []
    sent: list[_Move] = []
    for index, (address, value) in enumerate(moves):
        move = settled.get(index) or _prepare_move(address, value)
        if isinstance(move, str):
            return applied, sent, f"Stopped at step {index + 1}: {move} Earlier steps were applied."
        _, wire, kind = move
        try:
            client().send(address, wire)
        except OSError as exc:
            return (
                applied,
                sent,
                f"Send failed at {address}: {exc}. Check current values before retrying.",
            )
        applied.append({"address": address, "value": wire})
        sent.append(move)
        scope = catalog.algorithm_scope(address)
        if scope and any(later.startswith(scope) for later, _ in moves[index + 1 :]):
            confirmed, observed, _ = _verify(address, wire, kind)
            if not confirmed:
                return (
                    applied,
                    sent,
                    f"Surge XT did not confirm {address} = {wire:g} (last seen {observed}). "
                    "The steps that depend on it were not sent.",
                )
    return applied, sent, None


@tool("Apply a sound recipe", idempotent=True)
@edit
def apply_recipe(
    steps: list[dict[str, object]], modulations: list[dict[str, object]] | None = None
) -> dict[str, object]:
    """Apply recipe steps from design_sound: each item needs address and value
    (floats 0.0-1.0, ints raw, bools 0/1). Every step and route is validated before anything
    is sent, except numbered controls that follow an oscillator or effect type chosen earlier
    in the same recipe: those are checked once Surge XT confirms the new type. Optional
    modulations take source, target and depth as set_modulation does."""
    plan = _plan_recipe(steps, modulations or [])
    if isinstance(plan, str):
        return {"ok": False, "error": plan}
    moves, settled, planned = plan
    applied, sent, stopped = _send_recipe(moves, settled)
    if stopped:
        return {"ok": False, "applied": applied, "verified": 0, "error": stopped}
    # Verify the final value of each distinct address (Surge applies async).
    time.sleep(0.25)
    final: dict[str, tuple[float, str]] = {}
    for address, wire, kind in sent:
        final[address] = (wire, kind)
    failures: list[dict[str, object]] = []
    verified_count = 0
    batch_deadline = time.monotonic() + _BATCH_VERIFY_SECONDS
    for address, (wire, kind) in final.items():
        verified, observed, _display = _verify(address, wire, kind, batch_deadline=batch_deadline)
        if verified:
            verified_count += 1
        else:
            failures.append({"address": address, "expected": wire, "observed": observed})
    routed: list[dict[str, object]] = []
    for source, target, depth, scene in planned:
        outcome = set_modulation(source, target, depth, scene=scene)
        routed.append(
            {
                "source": source,
                "target": target,
                "depth": depth,
                "ok": outcome["ok"],
                "verified": outcome.get("verified", False),
                "error": outcome.get("error"),
            }
        )
    unrouted = [route for route in routed if not route["ok"]]
    unconfirmed = [route for route in routed if route["ok"] and not route["verified"]]
    error = None
    if failures:
        error = "Some edits were unconfirmed. Inspect failures with get_parameter."
    elif unrouted:
        error = "Some modulation routes were not set. Inspect modulations in this result."
    return {
        "ok": not failures and not unrouted,
        "applied": applied,
        "verified": verified_count,
        "expected": len(final),
        "failures": failures,
        "modulations": routed,
        "error": error,
        "warning": (
            f"{len(unconfirmed)} modulation route(s) were sent but this synth cannot read them "
            "back. Check them in Surge XT."
            if unconfirmed
            else None
        ),
        "tip": "Audition with play_chord, then save_patch if it sounds right.",
    }


def _batch(moves: dict[str, float]) -> dict[str, object]:
    return apply_recipe([{"address": a, "value": v} for a, v in moves.items()])


@tool("Shape the filter", idempotent=True)
def set_filter(
    cutoff: float = -1.0, resonance: float = -1.0, scene_filter: int = 1, scene: str = "a"
) -> dict[str, object]:
    """Shape the filter. cutoff/resonance are normalized 0.0-1.0; -1 leaves a
    control untouched. Lower cutoff = darker, higher resonance = more whistle."""
    moves: dict[str, float] = {}
    if scene.lower() not in ("a", "b") or scene_filter not in (1, 2):
        return {"ok": False, "error": "Select scene a/b and filter 1/2."}
    unit = scene_filter
    prefix = f"/param/{scene.lower()}/filter/{unit}"
    if cutoff != -1:
        moves[f"{prefix}/cutoff"] = cutoff
    if resonance != -1:
        moves[f"{prefix}/resonance"] = resonance
    if not moves:
        return {"ok": False, "error": "Set cutoff and/or resonance (0.0-1.0)."}
    return _batch(moves)


@tool("Shape an envelope", idempotent=True)
def set_envelope(
    section: str = "amp",
    attack: float = -1.0,
    decay: float = -1.0,
    sustain: float = -1.0,
    release: float = -1.0,
    scene: str = "a",
) -> dict[str, object]:
    """Shape an ADSR envelope. section is amp or filter; each stage is 0.0-1.0,
    -1 leaves it untouched. Slow attack + long release = pad; fast decay +
    low sustain = pluck."""
    if scene.lower() not in ("a", "b") or section.strip().lower() not in ("amp", "filter"):
        return {"ok": False, "error": "Select scene a/b and envelope amp/filter."}
    clean_scene = scene.lower()
    eg = "feg" if section.strip().lower() == "filter" else "aeg"
    prefix = f"/param/{clean_scene}/{eg}"
    moves: dict[str, float] = {}
    for stage, value in (
        ("attack", attack),
        ("decay", decay),
        ("sustain", sustain),
        ("release", release),
    ):
        if value != -1:
            moves[f"{prefix}/{stage}"] = value
    if not moves:
        return {"ok": False, "error": "Set at least one stage (0.0-1.0)."}
    return _batch(moves)


MOD_SOURCES: tuple[str, ...] = (
    "vel",
    "keytrk",
    "pat",
    "at",
    "pb",
    "mw",
    "macro_1",
    "macro_2",
    "macro_3",
    "macro_4",
    "macro_5",
    "macro_6",
    "macro_7",
    "macro_8",
    "aeg",
    "feg",
    "vlfo_1",
    "vlfo_2",
    "vlfo_3",
    "vlfo_4",
    "vlfo_5",
    "vlfo_6",
    "slfo_1",
    "slfo_2",
    "slfo_3",
    "slfo_4",
    "slfo_5",
    "slfo_6",
    "timbre",
    "rel_vel",
    "rand_bi",
    "rand_uni",
    "alt_bi",
    "alt_uni",
    "breath",
    "expr",
    "sus",
    "lowest_key",
    "highest_key",
    "latest_key",
)

# Sources with a separate instance per scene need the a/ or b/ prefix.
_PER_SCENE_SOURCES = (
    {"aeg", "feg", "lowest_key", "highest_key", "latest_key"}
    | {f"vlfo_{n}" for n in range(1, 7)}
    | {f"slfo_{n}" for n in range(1, 7)}
)


def _mod_addresses(source: str, target: str, scene: str, osc: int, index: int) -> tuple[str, str]:
    segments = source.strip().lower().removeprefix("/mod/").split("/")
    if segments[0] == "mute":
        segments = segments[1:]
    if segments and segments[0] in ("a", "b"):
        scene = segments.pop(0)
    if len(segments) == 2 and segments[1].isascii() and segments[1].isdecimal():
        embedded = int(segments.pop())
        if index and index != embedded:
            raise ValueError(
                "The source path and index argument specify different modulation indices."
            )
        index = embedded
    source = "/".join(segments)
    if source not in MOD_SOURCES:
        raise ValueError(f"Unknown modulation source. Choose from {', '.join(MOD_SOURCES)}.")
    address = catalog.resolve_address(target, scene=scene, osc=osc)
    if not address or index < 0:
        raise ValueError(
            "Choose a known target, scene a/b, oscillator 1-3 and a nonnegative index."
        )
    scene_part = f"{scene.lower()}/" if source in _PER_SCENE_SOURCES else ""
    return f"{scene_part}{source}{f'/{index}' if index else ''}", address


def _read_route(route: str, address: str) -> tuple[float | None, str | None]:
    # Surge 1.3.4 also reads the depth argument on queries.
    result = client().query(route, timeout=_VERIFY_QUERY_TIMEOUT_S, args=(address, 0.0))
    observed = next(
        (
            float(r.args[1])
            for r in result.replies
            if r.address == route
            and len(r.args) >= 2
            and r.args[0] == address
            and isinstance(r.args[1], (int, float))
        ),
        None,
    )
    return (observed if result.ok else None), result.error_text


@tool("Read a modulation route", read_only=True)
def get_modulation(
    source: str, target: str, scene: str = "a", index: int = 0, osc: int = 1
) -> dict[str, object]:
    """Query one modulation source/target pair for depth and mute, including indexed sources."""
    try:
        suffix, address = _mod_addresses(source, target, scene, osc, index)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    depth, error = _read_route(f"/mod/{suffix}", address)
    if depth is None:
        return {"ok": False, "error": error or _osc_error_hint()}
    mute, error = _read_route(f"/mod/mute/{suffix}", address)
    if mute is None:
        return {"ok": False, "error": error or _osc_error_hint()}
    return {"ok": True, "source": suffix, "target": address, "depth": depth, "muted": bool(mute)}


@tool("Set a modulation route", idempotent=True)
@edit
def set_modulation(
    source: str,
    target: str,
    depth: float,
    scene: str = "a",
    index: int = 0,
    mute: bool = False,
    osc: int = 1,
) -> dict[str, object]:
    """Set route depth (-1 to 1), remove with zero, or use mute=True with 1/0 to mute/unmute."""
    try:
        suffix, address = _mod_addresses(source, target, scene, osc, index)
        if not -1.0 <= depth <= 1.0:
            raise ValueError("Use depth -1 to 1.")
        if mute and depth not in (0, 1):
            raise ValueError("Muted routes take depth 1 to mute or 0 to unmute.")
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    route = f"/mod/{'mute/' if mute else ''}{suffix}"
    _, probe_error = _read_route(route, address)
    if probe_error == "No query available for 'mod'":
        if mute:
            return {"ok": False, "error": "This OSC protocol has no modulation mute command."}
        client().send(route, address, float(depth))
        return {
            "ok": True,
            "delivery": "sent",
            "verified": False,
            "address": route,
            "target": address,
            "depth": depth,
            "tip": "Inspect the routing in Surge XT. Legacy OSC has no modulation readback.",
        }
    if probe_error:
        return {"ok": False, "error": probe_error}
    client().send(route, address, float(depth))
    return _confirm_route(route, address, depth)


def _confirm_route(route: str, address: str, depth: float) -> dict[str, object]:
    deadline = time.monotonic() + _VERIFY_DEADLINE_S
    while True:
        observed, error = _read_route(route, address)
        if observed is not None and abs(observed - depth) <= _FLOAT_TOLERANCE:
            return {
                "ok": True,
                "verified": True,
                "address": route,
                "target": address,
                "depth": depth,
                "observed": observed,
            }
        if error or time.monotonic() >= deadline:
            return {
                "ok": False,
                "verified": False,
                "observed": observed,
                "error": error or "Route unconfirmed. Check list_modulations.",
            }


@tool("List modulation routes", read_only=True)
def list_modulations() -> dict[str, object]:
    """Inspect active modulation routes, their targets, bipolar depths and mute switches."""
    result = client().query("/all_mods")
    if result.error_text:
        return {"ok": False, "error": result.error_text}
    routes: dict[tuple[str, str], dict[str, object]] = {}
    for reply in result.replies:
        if (
            len(reply.args) < 2
            or not isinstance(reply.args[0], str)
            or not isinstance(reply.args[1], (float, int))
        ):
            continue
        muted = reply.address.startswith("/mod/mute/")
        source = reply.address.removeprefix("/mod/").removeprefix("mute/")
        key = (source, reply.args[0])
        row = routes.setdefault(key, {"source": source, "target": reply.args[0]})
        if muted:
            row["muted"] = bool(reply.args[1])
        else:
            row["depth"] = reply.args[1]
    if not routes and not client().ping().first_string():
        return {"ok": False, "error": _osc_error_hint()}
    return {
        "ok": True,
        "routes": [routes[k] for k in sorted(routes)],
        "available_sources": MOD_SOURCES,
        "count": len(routes),
        "note": "Lists routes observed over UDP. An empty patch sends no route packets.",
    }


def _wavetable_address(scene: str, osc: int) -> str | None:
    if scene.lower() not in ("a", "b") or not 1 <= osc <= 3:
        return None
    return f"/wavetable/{scene.lower()}/osc/{osc}/id"


@tool("Read the wavetable", read_only=True)
def get_wavetable(scene: str = "a", osc: int = 1) -> dict[str, object]:
    """Read the current wavetable name and ID. A negative ID means no library ID is available."""
    address = _wavetable_address(scene, osc)
    if address is None:
        return {"ok": False, "error": "Select scene a/b and oscillator 1-3."}
    result = client().query(address)
    if result.first_float() is None:
        return {"ok": False, "error": result.error_text or _osc_error_hint()}
    return {
        "ok": True,
        "address": address,
        "id": result.first_float(),
        "wavetable": result.first_string(),
    }


def _change_wavetable(scene: str, osc: int, step: str, wanted: int | None) -> dict[str, object]:
    before = get_wavetable(scene, osc)
    if not before["ok"]:
        return before
    address = str(before["address"])
    command = address.rsplit("/", 1)[0] + "/" + step
    client().send(command, *(() if wanted is None else (float(wanted),)))
    deadline = time.monotonic() + _VERIFY_DEADLINE_S
    while True:
        result = client().query(address, timeout=_VERIFY_QUERY_TIMEOUT_S)
        current = result.first_float()
        if current is not None and (
            current == wanted if wanted is not None else current != before["id"]
        ):
            return {
                "ok": True,
                "verified": True,
                "address": command,
                "id": current,
                "wavetable": result.first_string(),
            }
        if result.error_text or time.monotonic() >= deadline:
            return {
                "ok": False,
                "verified": False,
                "id": current,
                "error": result.error_text or "Wavetable unchanged. Check oscillator type and ID.",
            }


@tool("Step the wavetable")
@edit
def cycle_wavetable(scene: str = "a", osc: int = 1, direction: str = "next") -> dict[str, object]:
    """Step to an adjacent wavetable and confirm the ID changed."""
    steps = {"next": "incr", "incr": "incr", "previous": "decr", "prev": "decr", "decr": "decr"}
    step = steps.get(direction.lower())
    if step is None:
        return {"ok": False, "error": "Use next or previous."}
    return _change_wavetable(scene, osc, step, None)


@tool("Select a wavetable", idempotent=True)
@edit
def set_wavetable(wavetable_id: int, scene: str = "a", osc: int = 1) -> dict[str, object]:
    """Select a wavetable by library ID and verify the selection."""
    if not 0 <= wavetable_id <= 1_000_000:
        return {"ok": False, "error": "Supply a nonnegative library ID up to 1000000."}
    return _change_wavetable(scene, osc, "id", wavetable_id)


@tool("Browse tuning files", read_only=True, live=False)
def list_tunings(
    search: str = "", kind: str = "", limit: int = 50, offset: int = 0, directory: str = ""
) -> dict[str, object]:
    """Browse Scala scales and mappings in the factory or specified local directory."""
    if kind not in ("", "scl", "kbm") or not 1 <= limit <= 500 or offset < 0:
        return {
            "ok": False,
            "error": "Select scl/kbm or both (empty), limit 1-500 and a nonnegative offset.",
        }
    root = (
        Path(directory).expanduser().resolve()
        if directory
        else next(
            r.path.parent / "tuning_library"
            for r in patches.default_patch_roots()
            if r.source == "factory"
        )
    )
    if not root.is_dir():
        return {
            "ok": False,
            "error": f"Missing tuning directory {root}. Check directory or SURGE_DATA_DIR.",
        }
    entries = []
    for path in sorted(root.rglob("*")):
        extension = path.suffix.lower().lstrip(".")
        if (
            extension in ("scl", "kbm")
            and (not kind or kind == extension)
            and search.casefold() in path.stem.casefold()
            and path.is_file()
        ):
            entries.append({"name": path.stem, "kind": extension, "path": str(path)})
    page = entries[offset : offset + limit]
    return {
        "ok": True,
        "total": len(entries),
        "count": len(page),
        "tunings": page,
        "next_offset": offset + limit if offset + limit < len(entries) else None,
    }


@tool("Read the tuning", read_only=True)
def get_tuning() -> dict[str, object]:
    """Read active Scala scale and keyboard mapping labels."""
    scale = client().query("/tuning/scl")
    mapping = client().query("/tuning/kbm")
    if scale.first_string() is None or mapping.first_string() is None:
        return {"ok": False, "error": scale.error_text or mapping.error_text or _osc_error_hint()}
    return {"ok": True, "scale": scale.first_string(), "mapping": mapping.first_string()}


@tool("Set the tuning folder", idempotent=True)
@edit
def set_tuning_folder(kind: str, path: str = "", reset: bool = False) -> dict[str, object]:
    """Select Surge's persistent default scl or kbm directory, or reset it to factory defaults."""
    if kind not in ("scl", "kbm") or bool(path.strip()) == reset:
        return {
            "ok": False,
            "error": "Choose scl or kbm and supply either a directory or reset=true.",
        }
    folder = Path(path).expanduser().resolve() if not reset else None
    if folder is not None and not folder.is_dir():
        return {"ok": False, "error": "Choose an existing directory visible to Surge XT."}
    address = f"/tuning/path/{kind}"
    synth = client()
    probe = synth.query(f"/tuning/{kind}")
    if probe.first_string() is None and probe.error_text != "No query available for 'tuning'":
        return {"ok": False, "error": probe.error_text or _osc_error_hint()}
    synth.send(address, str(folder) if folder is not None else "_reset")
    return {
        "ok": True,
        "delivery": "sent",
        "verified": False,
        "kind": kind,
        "directory": str(folder) if folder is not None else None,
        "reset": reset,
        "tip": "Use load_tuning with use_default_folder=true to check the resolved label.",
    }


@tool("Load a tuning file", idempotent=True)
@edit
def load_tuning(path: str, use_default_folder: bool = False) -> dict[str, object]:
    """Load a local .scl scale or .kbm keyboard mapping and read the active label."""
    target = Path(path.strip()).expanduser()
    if use_default_folder:
        if target.anchor or ".." in target.parts:
            return {
                "ok": False,
                "error": "Use a relative tuning file name inside the default folder.",
            }
    else:
        target = target.resolve()
    kind = target.suffix.lower().lstrip(".")
    if kind not in ("scl", "kbm") or (not use_default_folder and not target.is_file()):
        return {"ok": False, "error": "Select an existing .scl or .kbm file visible to Surge XT."}
    address = "/tuning/" + kind
    synth = client()
    before = synth.query(address)
    if before.error_text == "No query available for 'tuning'":
        synth.send(address, str(target.with_suffix("")))
        return {
            "ok": True,
            "delivery": "sent",
            "verified": False,
            "path": str(target),
            "observed": None,
            "tip": "Legacy OSC cannot query tuning labels. Check Surge XT's Tuning menu.",
        }
    if before.first_string() is None:
        return {"ok": False, "verified": False, "error": before.error_text or _osc_error_hint()}
    synth.send(address, str(target.with_suffix("")))
    return _confirm_tuning(synth, address, target, use_default_folder, before.first_string())


def _confirm_tuning(
    synth: SurgeOscClient,
    address: str,
    target: Path,
    use_default_folder: bool,
    observed: str | None,
) -> dict[str, object]:
    deadline = time.monotonic() + _VERIFY_DEADLINE_S
    while (remaining := deadline - time.monotonic()) > 0:
        result = synth.query(address, timeout=min(remaining, _VERIFY_QUERY_TIMEOUT_S))
        if result.error_text:
            return {"ok": False, "verified": False, "path": str(target), "error": result.error_text}
        if label := result.first_string():
            observed = label
            reported = Path(label)
            if use_default_folder:
                suffix = target.with_suffix("")
                matched = Path(*reported.parts[-len(suffix.parts) :]) == suffix
            else:
                matched = (
                    reported == target.with_suffix("")
                    if reported.is_absolute()
                    else reported.name.casefold() == target.stem.casefold()
                )
            if matched:
                return {"ok": True, "verified": True, "path": str(target), "observed": label}
        time.sleep(0.05)
    return {
        "ok": False,
        "verified": False,
        "path": str(target),
        "observed": observed,
        "error": "Tuning load sent once. Label unconfirmed. Check get_tuning and surge_status.",
    }


@tool("Restore standard tuning", idempotent=True)
@edit
def set_standard_tuning() -> dict[str, object]:
    """Load 12-tone equal temperament and concert A=440 Hz. Verify scale and mapping separately."""
    directory = Path(__file__).with_name("tunings")
    files = (directory / "12-tone-equal.scl", directory / "concert-a440.kbm")
    if not all(path.is_file() for path in files):
        return {"ok": False, "error": "Standard tuning files missing. Reinstall the MCP package."}
    applied: list[object] = []
    verified = True
    for path in files:
        result = load_tuning(str(path))
        if not result["ok"]:
            return {"ok": False, "verified": False, "applied": applied, "error": result["error"]}
        applied.append(result["observed"] or path.stem)
        verified = verified and bool(result.get("verified"))
    return {
        "ok": True,
        "verified": verified,
        "scale": applied[0],
        "mapping": applied[1],
        "concert_a_hz": 440,
        "tip": None if verified else "Scale and mapping sent. Check Surge XT's Tuning menu.",
    }


def _midi(note: str) -> int:
    return recipes.note_name_to_midi(note)


_MAX_AUDITION_SECONDS = 30.0
_PANIC_HANDOFF_SECONDS = 0.10
_MAX_CHORD_NOTES = 32
_MAX_MELODY_NOTES = 256
_SENT = {
    "ok": True,
    "delivery": "sent",
    "verified": False,
    "tip": "Check surge_status and audition the output. Performance messages have no receipt.",
}


def _audition(
    groups: list[list[float]], velocity: int, seconds: float, address: str
) -> dict[str, object]:
    if not 1 <= velocity <= 127 or not 0.05 <= seconds <= _MAX_AUDITION_SECONDS:
        return {"ok": False, "error": "Use velocity 1-127 and a duration of 0.05-30 seconds."}
    if len(groups) * seconds > _MAX_AUDITION_SECONDS:
        return {"ok": False, "error": "Keep the total audition at or below 30 seconds."}
    synth = client()
    stopped = _cancelled.get() or threading.Event()
    target = _target()
    with target.playback_lock:
        if target.changing_patch or target.playback is not None:
            return {
                "ok": False,
                "error": "Playback or a patch change is in progress. Use stop_notes or wait.",
            }
        target.playback = stopped
    try:
        for group in groups:
            held: list[performance.Voice] = []
            try:
                with target.playback_lock:
                    if stopped.is_set():
                        break
                    for pitch in group:
                        held.append(target.voices.start(synth.send, address, pitch, velocity))
                stopped.wait(seconds)
            finally:
                with target.playback_lock:
                    target.voices.release_owned(synth.send, held)
        return {**_SENT, "stopped": stopped.is_set()}
    finally:
        with target.playback_lock:
            target.playback = None


@tool("Hold a note")
def start_note(
    note: str | int | None = None,
    frequency_hz: float | None = None,
    velocity: int = 100,
    note_id: int | None = None,
) -> dict[str, object]:
    """Hold a MIDI note or frequency until release_note. Returns its independent voice ID."""
    try:
        address, pitch = performance.pitch_spec(note, frequency_hz)
        if note_id is not None:
            performance.check_id(note_id)
        if not 1 <= velocity <= 127:
            raise ValueError("Use velocity 1-127.")
        target = _target()
        with target.playback_lock:
            cancelled = _cancelled.get()
            if cancelled is not None and cancelled.is_set():
                return {"ok": False, "error": "Note start canceled."}
            if target.changing_patch:
                raise ValueError("Wait for the patch change before starting a note.")
            voice = target.voices.start(client().send, address, pitch, velocity, note_id)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {**_SENT, "note_id": voice.id, "address": address, "pitch": pitch, "velocity": velocity}


@tool("Shape a held note", idempotent=True)
def set_note_expression(
    note_id: int, parameter: str, value: float, external: bool = False
) -> dict[str, object]:
    """Change one voice: volume 0-4, pitch in semitones -120..120, pan/timbre/pressure 0-1.
    Use external=True for a voice started by another OSC controller."""
    try:
        if note_id != 0:
            performance.check_id(note_id)
        performance.check_expression(parameter, value)
        target = _target()
        with target.playback_lock:
            if note_id not in target.voices.held and not external:
                raise ValueError("Unknown held note ID. Use start_note or specify external=True.")
            client().send(f"/ne/{parameter}", float(note_id), float(value))
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {**_SENT, "note_id": note_id, "parameter": parameter, "value": value}


@tool("Release a held note")
def release_note(note_id: int, velocity: int = 0, external: bool = False) -> dict[str, object]:
    """Release one held note, preserving other voices. Release velocity is 0-127."""
    try:
        if note_id != 0:
            performance.check_id(note_id)
        if not 0 <= velocity <= 127:
            raise ValueError("Use release velocity 0-127.")
        target = _target()
        with target.playback_lock:
            voice = target.voices.held.get(note_id)
            if voice is not None:
                target.voices.release(client().send, voice, velocity)
            elif external:
                client().send("/mnote/rel", 0.0, float(velocity), float(note_id))
            else:
                raise ValueError("Unknown held note ID. Use held_notes to inspect local note-ons.")
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {**_SENT, "note_id": note_id, "release_velocity": velocity}


@tool("List held notes", read_only=True)
def held_notes() -> dict[str, object]:
    """List note-ons this server owns. The synth does not expose a sounding-voice query."""
    target = _target()
    with target.playback_lock:
        voices = [
            {"note_id": v.id, "address": v.address, "pitch": v.pitch}
            for v in target.voices.held.values()
        ]
        running = target.playback is not None
    return {
        "ok": True,
        "voices": voices,
        "timed_playback": running,
        "source": "local note tracking",
    }


def _perform(
    target: Instance,
    synth: SurgeOscClient,
    events: list[performance.ScoreEvent],
    run: performance.PlaybackRun,
) -> dict[str, object]:
    active: dict[int, performance.Voice] = {}
    error = None
    try:
        for event in events:
            run.stop.wait(max(0.0, run.started + event.seconds - time.monotonic()))
            with target.playback_lock:
                if run.stop.is_set():
                    break
                if event.action == "on":
                    active[event.voice] = target.voices.start(
                        synth.send, event.address, event.value, event.velocity
                    )
                elif event.action == "off":
                    target.voices.release(synth.send, active[event.voice], event.velocity)
                    del active[event.voice]
                else:
                    voice = active[event.voice]
                    if target.voices.held.get(voice.id) is voice:
                        synth.send(f"/ne/{event.address}", float(voice.id), event.value)
                run.processed += 1
    except (OSError, ValueError) as exc:
        error = f"Playback interrupted: {exc}. Check held_notes."
    finally:
        with target.playback_lock:
            try:
                target.voices.release_owned(synth.send, list(active.values()))
            except OSError as exc:
                error = f"Some note releases failed: {exc}. Check held_notes and use stop_notes."
            run.error = error
            run.finished = time.monotonic()
            run.state = "failed" if error else ("stopped" if run.stop.is_set() else "completed")
            target.playback = None
            run.done.set()
    return {**_SENT, **run.status(), "ok": error is None}


@tool("Play a score")
def play_performance(
    notes: performance.ScoreInput, bpm: float = 120.0, background: bool = False
) -> dict[str, object]:
    """Play polyphonic notes on a beat grid with per-note expression and release velocities.
    Each note takes at, duration, note or frequency_hz, optional velocity, release_velocity and
    expression points [{at, parameter, value}] relative to its start. For a long score use
    background=True, then performance_status or stop_performance with the returned ID."""
    try:
        events = performance.compile_score(notes, bpm)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    synth = client()
    stop = threading.Event() if background else (_cancelled.get() or threading.Event())
    target = _target()
    with target.playback_lock:
        if target.changing_patch or target.playback is not None:
            return {
                "ok": False,
                "error": "Playback or a patch change is in progress. Use stop_notes or wait.",
            }
        run = performance.PlaybackRun(len(notes), len(events), events[-1].seconds, stop)
        target.playback = stop
        target.last_performance = run
        if background:
            worker = threading.Thread(
                target=_perform, args=(target, synth, events, run), name="surge-score", daemon=True
            )
            try:
                worker.start()
            except RuntimeError as exc:
                run.state = "failed"
                run.error = str(exc)
                run.finished = time.monotonic()
                run.done.set()
                target.playback = None
                return {"ok": False, **run.status()}
            return {
                "ok": True,
                "delivery": "scheduled",
                "verified": False,
                **run.status(),
                "tip": "Use performance_status to check completion or interruptions.",
            }
    return _perform(target, synth, events, run)


@tool("Check score progress", read_only=True)
def performance_status(performance_id: str = "") -> dict[str, object]:
    """Inspect progress or the final result of the latest performance."""
    target = _target()
    with target.playback_lock:
        run = target.last_performance
        if performance_id and (run is None or run.id != performance_id):
            return {
                "ok": False,
                "error": "Unknown performance ID. Omit it to inspect the latest score.",
            }
        return {
            "ok": run is None or run.error is None,
            **(run.status() if run else {"state": "idle"}),
        }


@tool("Stop a score", idempotent=True)
def stop_performance(performance_id: str) -> dict[str, object]:
    """Stop the identified score and release its voices. Other held notes continue."""
    target = _target()
    with target.playback_lock:
        run = target.last_performance
        if run is None or run.id != performance_id:
            return {"ok": False, "error": "Unknown performance ID. Check performance_status."}
        if not run.done.is_set():
            run.state = "stopping"
            run.stop.set()
    run.done.wait(_VERIFY_DEADLINE_S)
    return performance_status(performance_id)


@tool("Play a note")
def play_note(note: str = "C3", velocity: int = 100, seconds: float = 1.0) -> dict[str, object]:
    """Play and release one note (C3, F#2, Bb4 or a MIDI number string)."""
    try:
        midi = _midi(note)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {
        **_audition([[float(midi)]], velocity, seconds, "/mnote"),
        "note": note,
        "midi": midi,
        "seconds": seconds,
    }


@tool("Play a chord")
def play_chord(notes: list[str], velocity: int = 90, seconds: float = 2.0) -> dict[str, object]:
    """Play and release up to 32 simultaneous notes."""
    if not 1 <= len(notes) <= _MAX_CHORD_NOTES:
        return {"ok": False, "error": "Supply 1-32 notes."}
    try:
        midis = [_midi(n) for n in notes]
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {
        **_audition([[float(n) for n in dict.fromkeys(midis)]], velocity, seconds, "/mnote"),
        "notes": notes,
        "midi": midis,
        "seconds": seconds,
    }


@tool("Play a melody")
def play_melody(
    notes: list[str], note_seconds: float = 0.4, velocity: int = 95
) -> dict[str, object]:
    """Play up to 256 notes in order for at most 30 seconds. stop_notes interrupts playback."""
    if not 1 <= len(notes) <= _MAX_MELODY_NOTES:
        return {"ok": False, "error": "Supply 1-256 notes."}
    try:
        midis = [_midi(n) for n in notes]
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {
        **_audition([[float(n)] for n in midis], velocity, note_seconds, "/mnote"),
        "notes": notes,
        "midi": midis,
    }


@tool("Play a frequency")
def play_frequency(hz: float, seconds: float = 1.0, velocity: int = 90) -> dict[str, object]:
    """Audition Hz between MIDI notes. Use set_standard_tuning for absolute concert pitch."""
    try:
        address, pitch = performance.pitch_spec(None, hz)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {**_audition([[pitch]], velocity, seconds, address), "hz": hz}


@tool("Stop all notes", idempotent=True)
def stop_notes(immediate: bool = False) -> dict[str, object]:
    """Interrupt the current audition and release notes. immediate=True also cuts sound tails."""
    release_error = None
    target = _target()
    with target.playback_lock:
        if target.playback is not None:
            target.playback.set()
        synth = client()
        try:
            target.voices.release_owned(synth.send, list(target.voices.held.values()))
        except OSError as exc:
            release_error = str(exc)
        if immediate:
            # Release gated keys first. Keep the hard cut available to send-only clients,
            # and keep concurrent MCP note-ons out of this handoff.
            try:
                synth.send("/allnotesoff")
                synth.query("/param/macro/1", timeout=_PANIC_HANDOFF_SECONDS)
            except OSError as exc:
                release_error = str(exc)
            synth.send("/allsoundoff")
        else:
            synth.send("/allnotesoff")
        target.voices.held.clear()
    return {**_SENT, "release_error": release_error}


def _send_channel_message(address: str, *args: float) -> dict[str, object]:
    synth = client()
    if synth.uses_legacy_protocol():
        return {
            "ok": False,
            "error": f"Legacy OSC lacks {address}. Use per-note expression for individual voices.",
        }
    synth.send(address, *args)
    return dict(_SENT)


@tool("Send a MIDI controller")
def send_midi_cc(controller: int, value: int, channel: int = 1) -> dict[str, object]:
    """Send a MIDI controller, e.g. modulation wheel CC1 or sustain CC64. Channels are 1-16."""
    if not (1 <= channel <= 16 and 0 <= controller <= 127 and 0 <= value <= 127):
        return {"ok": False, "error": "Use channel 1-16 and controller/value 0-127."}
    return _send_channel_message("/cc", float(channel - 1), float(controller), float(value))


@tool("Bend pitch", idempotent=True)
def pitch_bend(value: float = 0.0, channel: int = 1) -> dict[str, object]:
    """Bend a channel from -1 to 1. Zero returns the wheel to its center."""
    if not 1 <= channel <= 16 or not -1 <= value <= 1:
        return {"ok": False, "error": "Use channel 1-16 and bend -1 to 1."}
    return _send_channel_message("/pbend", float(channel - 1), float(value))


@tool("Send aftertouch", idempotent=True)
def send_aftertouch(value: int, channel: int = 1, note: str = "") -> dict[str, object]:
    """Send channel pressure, or polyphonic aftertouch for one named note."""
    if not 1 <= channel <= 16 or not 0 <= value <= 127:
        return {"ok": False, "error": "Use channel 1-16 and pressure 0-127."}
    if note:
        try:
            midi = _midi(note)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        return _send_channel_message("/poly_at", float(channel - 1), float(midi), float(value))
    return _send_channel_message("/chan_at", float(channel - 1), float(value))


@tool("Set a macro", idempotent=True)
@edit
def set_macro(number: int, value: float) -> dict[str, object]:
    """Move performance macro 1-8 to a normalized value 0.0-1.0. Macros are
    smoothed by Surge XT, so the result is verified by polling readback."""
    if not 1 <= number <= 8:
        return {"ok": False, "error": "Macro number must be 1-8."}
    if not 0.0 <= value <= 1.0:
        return {"ok": False, "error": "Value must be 0.0-1.0."}
    address = f"/param/macro/{number}"
    client().send(address, float(value))
    verified, observed, display = _verify(address, float(value), "float")
    if not verified:
        return {
            "ok": False,
            "macro": number,
            "value": value,
            "verified": False,
            "observed": observed,
            "display": display,
            "error": "Sent, but Surge XT did not confirm the macro value in time.",
        }
    return {
        "ok": True,
        "macro": number,
        "value": value,
        "verified": True,
        "observed": observed,
        "display": display,
    }


@tool("Render a WAV preview", destructive=True, live=False)
def render_preview(
    notes: list[str],
    seconds: float = 2.0,
    velocity: int = 100,
    patch_path: str = "",
    output_path: str = "preview.wav",
) -> dict[str, object]:
    """Render notes to a WAV file headlessly. Requires the optional surgepy
    bindings; without them this reports exactly how to enable rendering."""
    if not 0.1 <= seconds <= 30 or not 1 <= velocity <= 127 or len(notes) > _MAX_CHORD_NOTES:
        return {
            "ok": False,
            "rendered": False,
            "reason": "Use up to 32 notes, velocity 1-127 and duration 0.1-30 seconds.",
        }
    try:
        midis = [_midi(n) for n in notes] if notes else [48]
    except ValueError as exc:
        return {"ok": False, "rendered": False, "reason": str(exc)}
    return render.render_notes(
        midis,
        seconds=min(max(seconds, 0.1), 30.0),
        velocity=velocity,
        patch_path=patch_path,
        output_path=output_path,
    )


@mcp.resource("surge://guide")
def guide_resource() -> str:
    """Setup and sound-design guide for Surge XT over MCP."""
    config = _target().config
    return (
        "# Surge XT MCP guide\n\n"
        "1. Install Surge XT 1.3.4 and open it (standalone or DAW plugin).\n"
        f"2. Set OSC In to {config.osc_send_port} and OSC Out to {config.osc_recv_port}.\n"
        "For several synths use unique port pairs, then list_instances and pass instance by name.\n"
        "3. Call surge_status, then design_sound -> load_patch(start_patch) -> apply_recipe "
        "-> play_chord.\n"
        "4. Refine with set_filter / set_envelope / set_parameter, then save_patch.\n"
        "5. describe_patch summarizes any patch in one call. patch_info reads a file's author "
        "and comment offline.\n\n"
        "Floats are normalized. Integers use raw values. Use get_parameter to see "
        "Surge XT's display values in real units. Offline tools (patch browsing, "
        "recipes, catalog) work without Surge XT running. One server owns the OSC reply "
        "port; run the HTTP transport to share it between several MCP clients."
    )


@mcp.resource("surge://parameters")
def parameters_resource() -> str:
    """Curated parameter catalog as text."""
    lines = ["# Surge XT curated parameters", ""]
    for spec in catalog.CATALOG:
        lines.append(
            f"- {spec.key} -> {spec.address} [{spec.section}, {spec.kind}] {spec.description}"
        )
    return "\n".join(lines)


@mcp.resource("surge://performance")
def performance_resource() -> str:
    """Held note workflow, expression units and a beat-based polyphonic score example."""
    return (
        "start_note accepts a MIDI name/number or frequency_hz. Keep the returned note_id. "
        "set_note_expression changes that voice; release_note ends it. held_notes lists local "
        "note ownership. stop_notes interrupts a score and clears held notes.\n"
        "Expression values: volume 0-4, pitch -120..120 semitones, pan 0=left to 1=right, "
        "timbre/pressure 0-1. Route timbre or polyphonic aftertouch (pat) to hear those sources. "
        "Use set_standard_tuning for absolute concert-pitch Hz.\n"
        'play_performance example: {"bpm":100,"notes":[{"note":"F#3","duration":2,'
        '"expression":[{"at":1,"parameter":"pitch","value":2}]},'
        '{"at":0.5,"duration":1,"note":"A3","release_velocity":40}]}'
    )


@mcp.prompt(title="Design a sound")
def design_a_sound(description: str) -> str:
    """Guided sound-design session for a described sound."""
    return (
        f"Design this sound in Surge XT: {description}\n\n"
        "Steps: 1) surge_status to confirm the connection. "
        "2) design_sound with the description and review the recipe with me. "
        "3) If I approve, load_patch the recipe's start_patch so the result is predictable. "
        "4) apply_recipe with the steps and modulations, then play_chord to audition. "
        "5) Refine brightness with set_filter and shape with set_envelope. "
        "6) Offer to save_patch with a descriptive name. "
        "Explain each sonic choice in one short sentence as you go."
    )


@mcp.prompt(title="Explain the current patch")
def explain_current_patch() -> str:
    """Explain what the currently loaded patch is doing."""
    return (
        "Explain the current Surge XT patch. Call describe_patch once and read the "
        "oscillators, filters, envelopes, effects and modulation routes. Summarize the "
        "synthesis recipe (oscillators -> filter -> envelopes -> effects -> movement) in "
        "plain language, then suggest three one-move variations (darker, wider, punchier) "
        "using set_parameter or set_filter."
    )


@mcp.prompt(title="Find a patch")
def find_a_patch(description: str) -> str:
    """Search the installed library for patches that fit a description."""
    return (
        f"Find Surge XT patches for: {description}\n\n"
        "Steps: 1) list_patch_categories to see what is installed. "
        "2) list_patches with a fitting category and search words; page with next_offset. "
        "3) Offer me up to five candidates with patch_info details (author, comment). "
        "4) load_patch the one I pick and play_chord so I can hear it. "
        "Loading replaces unsaved edits, so ask before the first load."
    )


@mcp.prompt(title="Sound check")
def sound_check() -> str:
    """Verify the Surge XT connection end to end and play a test chord."""
    return (
        "Run a Surge XT sound check. 1) surge_doctor: report the server version, patch "
        "libraries found and the OSC ports. 2) If OSC is not connected, walk me through "
        "Menu -> OSC Settings in Surge XT and the reply-port hint, then stop. "
        "3) Otherwise report the current patch, play_chord C3 E3 G3 for two seconds and "
        "ask whether I heard it. 4) Finish with stop_notes."
    )


def main() -> None:
    """Console entry point: stdio by default, HTTP when MCP_TRANSPORT=http."""
    global _config, _instances
    parser = argparse.ArgumentParser(
        prog="surge-xt-mcp", description="Surge XT OSC control over MCP"
    )
    parser.add_argument("--version", action="version", version=f"surge-xt-mcp {__version__}")
    parser.add_argument("--doctor", action="store_true", help="Print JSON diagnostics and exit")
    parser.add_argument("--transport", choices=("stdio", "http"), default=_config.transport)
    parser.add_argument("--osc-host", default=_config.osc_host, help="Host running Surge XT")
    parser.add_argument(
        "--osc-send-port", type=int, default=_config.osc_send_port, help="Surge XT OSC In port"
    )
    parser.add_argument(
        "--osc-recv-port", type=int, default=_config.osc_recv_port, help="Surge XT OSC Out port"
    )
    args = parser.parse_args()
    if not all(1 <= port <= 65535 for port in (args.osc_send_port, args.osc_recv_port)):
        parser.error("OSC ports must be in 1-65535")
    _config = replace(
        _config,
        transport=args.transport,
        osc_host=args.osc_host.strip() or _config.osc_host,
        osc_send_port=args.osc_send_port,
        osc_recv_port=args.osc_recv_port,
    )
    try:
        _instances = InstanceRegistry(_config)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        if args.doctor:
            try:
                diagnosis = surge_doctor()
                print(json.dumps(diagnosis, indent=2))
                osc = diagnosis["osc"]
                if not isinstance(osc, dict) or not osc["connected"]:
                    raise SystemExit(1)
            except OSError as exc:
                print(json.dumps({"ok": False, "error": str(exc)}))
                raise SystemExit(1) from exc
        else:
            _run_transport()
    finally:
        _instances.close()
        _instances = None


def _run_transport() -> None:
    if _config.transport == "http":
        mcp.run(transport="streamable-http")
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
