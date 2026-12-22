"""MCP dispatch and independent OSC streams for several synths in one DAW."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator

import pytest

from surge_xt_mcp import server
from surge_xt_mcp.config import ServerConfig
from surge_xt_mcp.instances import InstanceRegistry
from test_mcp_workflows import call, session
from test_osc_and_server import FakeSurge


@pytest.fixture
def pair() -> Iterator[tuple[FakeSurge, FakeSurge]]:
    bass, pad = FakeSurge(), FakeSurge()
    bass.patch, pad.patch = "Bass", "Pad"
    bass.start()
    pad.start()
    try:
        yield bass, pad
    finally:
        bass.stop()
        pad.stop()


@pytest.mark.parametrize("transport", ["stdio", "http"])
async def test_named_tools(transport: str, pair: tuple[FakeSurge, FakeSurge]) -> None:
    bass, pad = pair
    env = {
        "SURGE_INSTANCE_NAME": "bass",
        "SURGE_OSC_SEND_PORT": str(bass.in_port),
        "SURGE_OSC_RECV_PORT": str(bass.out_port),
        "SURGE_OSC_TIMEOUT": "0.5",
    }
    async with session(transport, env) as remote:
        assert (
            await call(
                remote,
                "register_instance",
                name="pad",
                send_port=pad.in_port,
                recv_port=pad.out_port,
            )
        )["ok"]
        listed = await call(remote, "list_instances")
        assert listed["selected"] == "bass"
        assert [
            (row["name"], row["connected"], row["current_patch"]) for row in listed["instances"]
        ] == [("bass", True, "Bass"), ("pad", True, "Pad")]
        assert (await call(remote, "select_instance", name="PAD"))["selected"] == "pad"
        assert not (await call(remote, "select_instance", name="typo"))["ok"]
        assert not (await call(remote, "stop_notes", instance="typo"))["ok"]
        first, second = await asyncio.gather(
            call(remote, "surge_status", instance="bass"), call(remote, "surge_status")
        )
        assert first["current_patch"] == "Bass" and second["current_patch"] == "Pad"
        assert first["osc_send_port"] == bass.in_port and second["osc_recv_port"] == pad.out_port
        # set_filter calls apply_recipe internally. The entire edit must keep the override.
        result = await call(remote, "set_filter", instance="bass", cutoff=0.42)
        assert result["ok"] and result["instance"] == "bass", result
        assert (await call(remote, "surge_status"))["instance"] == "pad"
        cutoff = "/param/a/filter/1/cutoff"
        assert any(addr == cutoff for addr, _ in bass.received)
        assert not any(cutoff in addr for addr, _ in pad.received)
        assert not any(addr == "/allnotesoff" for addr, _ in bass.received + pad.received)
        cursor = (await call(remote, "poll_osc_changes", instance="bass"))["next_cursor"]
        assert not (await call(remote, "poll_osc_changes", cursor=cursor))["ok"]


def test_playback_isolation_and_shutdown(
    pair: tuple[FakeSurge, FakeSurge], monkeypatch: pytest.MonkeyPatch
) -> None:
    bass, pad = pair
    monkeypatch.setenv("SURGE_INSTANCE_NAME", "bass")
    monkeypatch.setenv("SURGE_OSC_SEND_PORT", str(bass.in_port))
    monkeypatch.setenv("SURGE_OSC_RECV_PORT", str(bass.out_port))
    monkeypatch.setenv("SURGE_INSTANCES", f"pad:{pad.in_port}:{pad.out_port}")
    registry = InstanceRegistry(ServerConfig.from_env())
    monkeypatch.setattr(server, "_instances", registry)
    try:
        assert server.start_note("C2", instance="bass", note_id=123)["ok"]
        assert server.start_note("C4", instance="pad", note_id=123)["ok"]
        assert server.release_note(123, instance="bass")["ok"]
        assert not server.held_notes()["voices"]
        assert server.held_notes(instance="pad")["voices"][0]["pitch"] == 60
        notes = [{"note": "D4", "duration": 60}]
        a = server.play_performance(notes, instance="bass", background=True)
        b = server.play_performance(notes, instance="pad", background=True)
        assert a["ok"] and b["ok"]
        assert server.select_instance("pad")["ok"]
        assert not server.stop_performance(a["performance_id"])["ok"]
        assert server.stop_notes(instance="bass")["ok"]
        assert server.stop_performance(a["performance_id"], instance="bass")["state"] == "stopped"
        assert server.performance_status(b["performance_id"])["state"] == "playing"
        assert server.stop_performance(b["performance_id"])["state"] == "stopped"
        assert len(server.held_notes()["voices"]) == 1
    finally:
        registry.close()
    assert pad.note_off.wait(1)
    assert all(target.osc is None and not target.voices.held for target in registry.snapshot())
    assert not any(addr == "/allnotesoff" for addr, _ in pad.received)


def test_session_selection_and_invalid_registrations(monkeypatch: pytest.MonkeyPatch) -> None:
    class Session:
        pass

    registry = InstanceRegistry(ServerConfig(extra_instances="pad:53282:53283"))
    monkeypatch.setattr(server, "_instances", registry)
    first, second = Session(), Session()
    registry.select(first, "pad")
    assert registry.resolve(first).name == "pad"
    assert registry.resolve(second).name == "default"
    for name, incoming, outgoing in [
        (" ", 1, 2),
        ("pad", 1, 2),
        ("keys", 0, 2),
        ("keys", 1, 65536),
        ("keys", 42, 42),
        ("keys", 53281, 3),
        ("keys", 1, 53282),
    ]:
        result = server.register_instance(name, incoming, outgoing)
        assert not result["ok"] and result["error"]
    assert len(registry.snapshot()) == 2
    assert not server.play_note(instance="missing")["ok"]
    assert all(target.osc is None for target in registry.snapshot())
    with pytest.raises(ValueError, match="SURGE_INSTANCES"):
        InstanceRegistry(ServerConfig(extra_instances="pad:not-a-port:2"))


async def test_only_live_tools_have_an_optional_selector() -> None:
    offline = {
        "list_patch_categories",
        "list_patches",
        "patch_info",
        "list_parameters",
        "design_sound",
        "list_tunings",
        "render_preview",
        "register_instance",
        "list_instances",
        "select_instance",
    }
    for tool in await server.mcp.list_tools():
        schema = tool.inputSchema
        assert ("instance" in schema["properties"]) == (tool.name not in offline), tool.name
        assert "instance" not in schema.get("required", [])


def test_offline_instance_does_not_hide_connected_peer(
    pair: tuple[FakeSurge, FakeSurge], monkeypatch: pytest.MonkeyPatch
) -> None:
    bass, pad = pair
    registry = InstanceRegistry(
        ServerConfig(
            instance_name="bass",
            osc_send_port=bass.in_port,
            osc_recv_port=bass.out_port,
            osc_timeout=0.3,
        )
    )
    monkeypatch.setattr(server, "_instances", registry)
    # A second plug-in receives the query but has OSC Out disabled.
    pad.patch = None
    try:
        assert server.register_instance("pad", pad.in_port, pad.out_port)["ok"]
        rows = server.list_instances()["instances"]
        assert rows[0]["connected"] and not rows[1]["connected"]
        assert str(pad.in_port) in rows[1]["hint"] and str(pad.out_port) in rows[1]["hint"]
    finally:
        registry.close()
