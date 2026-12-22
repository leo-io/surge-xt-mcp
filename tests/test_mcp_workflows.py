"""Client protocol checks. The opt-in synth test requires a disposable Surge instance."""

from __future__ import annotations

import asyncio
import json
import math
import os
import socket
import subprocess
import sys
import time
import uuid
import wave
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from test_osc_and_server import FakeSurge


def _python() -> str:
    return os.environ.get("SURGE_TEST_SERVER_PYTHON", sys.executable)


@asynccontextmanager
async def session(transport: str, env: dict[str, str]) -> AsyncIterator[ClientSession]:
    args = ["-m", "surge_xt_mcp", "--transport", transport]
    if transport == "stdio":
        async with (
            stdio_client(StdioServerParameters(command=_python(), args=args, env=env)) as streams,
            ClientSession(*streams) as remote,
        ):
            await remote.initialize()
            yield remote
        return
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with subprocess.Popen(
        [_python(), *args],
        env={
            **os.environ,
            **env,
            "MCP_HTTP_HOST": "127.0.0.1",
            "MCP_HTTP_PUBLIC_HOST": "studio.example",
            "MCP_HTTP_PORT": str(port),
        },
    ) as proc:
        try:
            deadline = time.monotonic() + 15
            while True:
                try:
                    _, writer = await asyncio.open_connection("127.0.0.1", port)
                except OSError:
                    if proc.poll() is not None or time.monotonic() >= deadline:
                        pytest.fail("HTTP MCP server did not start")
                    await asyncio.sleep(0.05)
                else:
                    writer.close()
                    await writer.wait_closed()
                    break
            async with (
                httpx.AsyncClient(headers={"Host": f"studio.example:{port}"}, timeout=15) as http,
                streamable_http_client(f"http://127.0.0.1:{port}/mcp", http_client=http) as (
                    read,
                    write,
                    _,
                ),
                ClientSession(read, write) as remote,
            ):
                await remote.initialize()
                yield remote
        finally:
            proc.terminate()
            proc.wait(timeout=10)


async def call(remote: ClientSession, tool_name: str, **args: object) -> dict[str, Any]:
    result = await remote.call_tool(tool_name, args)
    assert not result.isError, result.content
    assert result.structuredContent is not None, result.content
    return result.structuredContent


@pytest.mark.parametrize("transport", ["stdio", "http"])
async def test_protocol_workflows(transport: str, tmp_path: Path) -> None:
    (tmp_path / "Copper.fxp").touch()
    async with session(transport, {"SURGE_PATCH_DIRS": str(tmp_path)}) as remote:
        names = {t.name for t in (await remote.list_tools()).tools}
        assert {
            "discover_parameters",
            "capture_parameters",
            "list_effects",
            "get_tuning",
            "play_frequency",
        } <= names
        assert (await call(remote, "list_patches", source="extra"))["patches"][0][
            "name"
        ] == "Copper"
        assert (await call(remote, "design_sound", description="dark bass"))["title"] == "Bass"
        assert (await call(remote, "play_note", note="H2"))["ok"] is False
        assert (await remote.read_resource("surge://guide")).contents
        assert (await remote.read_resource("surge://performance")).contents
        assert (await remote.get_prompt("explain_current_patch")).messages


async def _two_servers_share(env: dict[str, str]) -> dict[str, Any]:
    """Start a server per client, as two MCP clients do. Return the survivor's last status."""
    if "PYTHONPATH" in os.environ:
        env = {**env, "PYTHONPATH": os.environ["PYTHONPATH"]}
    ready, leave = asyncio.Event(), asyncio.Event()
    first: dict[str, Any] = {}

    async def first_client() -> None:
        async with session("stdio", env) as remote:
            first.update(await call(remote, "surge_status"))
            ready.set()
            await leave.wait()

    task = asyncio.create_task(first_client())
    try:
        await asyncio.wait_for(ready.wait(), 60)
        assert first["connected"] and first["reply_port_mode"] == "direct", first
        async with session("stdio", env) as remote:
            status = await call(remote, "surge_status")
            assert status["connected"] and status["reply_port_mode"] == "shared", status
            assert status["current_patch"] == first["current_patch"]
            read = await call(remote, "get_parameter", parameter="/param/a/filter/1/cutoff")
            assert read["ok"] and isinstance(read["value"], float), read
            # The first client goes away. The second server must carry on by itself.
            leave.set()
            await task
            deadline = time.monotonic() + 15
            while True:
                status = await call(remote, "surge_status")
                if status["connected"] and status["reply_port_mode"] == "direct":
                    return status
                assert time.monotonic() < deadline, status
                await asyncio.sleep(0.2)
    finally:
        leave.set()
        await task


async def test_two_servers_share_one_synth() -> None:
    synth = FakeSurge()
    synth.start()
    try:
        status = await _two_servers_share(
            {
                "SURGE_OSC_SEND_PORT": str(synth.in_port),
                "SURGE_OSC_RECV_PORT": str(synth.out_port),
                "SURGE_OSC_TIMEOUT": "1",
            }
        )
    finally:
        synth.stop()
    assert status["current_patch"] == "Factory/Test Patch" and status["listen_error"] is None


@pytest.mark.skipif(
    os.environ.get("SURGE_TEST_DISPOSABLE") != "1",
    reason="Requires a disposable running Surge XT with explicit OSC ports",
)
async def test_two_servers_share_the_disposable_synth() -> None:
    env = {k: os.environ[k] for k in ("SURGE_OSC_SEND_PORT", "SURGE_OSC_RECV_PORT")}
    for key in ("SURGE_OSC_HOST", "SURGE_OSC_LISTEN_HOST"):
        if key in os.environ:
            env[key] = os.environ[key]
    status = await _two_servers_share(env)
    assert status["current_patch"] and status["osc_protocol"] == "typed"


@pytest.mark.skipif(
    os.environ.get("SURGE_TEST_DISPOSABLE") != "1",
    reason="Requires a disposable running Surge XT with explicit OSC ports",
)
async def test_disposable_synth(tmp_path: Path) -> None:
    """This test changes patches and tuning and auditions notes on the selected synth."""
    env = {k: os.environ[k] for k in ("SURGE_OSC_SEND_PORT", "SURGE_OSC_RECV_PORT")}
    for key in (
        "PYTHONPATH",
        "SURGE_DATA_DIR",
        "SURGE_USER_PATCH_DIR",
        "SURGE_OSC_HOST",
        "SURGE_OSC_LISTEN_HOST",
        "SURGE_PATCH_TIMEOUT",
    ):
        if key in os.environ:
            env[key] = os.environ[key]
    async with session("stdio", env) as remote:
        registered = {t.name for t in (await remote.list_tools()).tools}
        called: set[str] = set()

        async def invoke(tool_name: str, **args: object) -> dict[str, Any]:
            result = await call(remote, tool_name, **args)
            called.add(tool_name)
            return result

        async def checked(tool_name: str, **args: object) -> dict[str, Any]:
            result = await invoke(tool_name, **args)
            assert result.get("ok"), f"{tool_name} returned {result}"
            return result

        assert (await checked("surge_status"))["connected"]
        assert (await checked("list_instances"))["instances"][0]["connected"]
        await checked("select_instance", name="default")
        # Exercise registration without contacting any other endpoint.
        duplicate = await invoke(
            "register_instance",
            name="duplicate",
            send_port=int(env["SURGE_OSC_SEND_PORT"]),
            recv_port=int(env["SURGE_OSC_RECV_PORT"]),
        )
        assert not duplicate["ok"]
        assert (await invoke("list_patches", search="Init Saw", limit=3))["count"] > 0
        assert (await invoke("list_patch_categories"))["categories"]
        assert (await invoke("list_parameters", search="cutoff"))["parameters"]
        assert (await invoke("surge_doctor"))["surge_found"]
        await checked("load_patch", name="Init Saw")
        from pythonosc.udp_client import SimpleUDPClient

        baseline = await checked(
            "poll_osc_changes", prefix="/patch", watch_address="/patch", limit=512
        )
        # A second controller loads a different patch while no MCP query is in flight.
        target = (await invoke("list_patches", search="Init Sine", source="factory"))["patches"][0][
            "path"
        ]
        other = SimpleUDPClient(
            env.get("SURGE_OSC_HOST", "127.0.0.1"), int(env["SURGE_OSC_SEND_PORT"])
        )
        try:
            other.send_message("/patch/load", str(Path(target).with_suffix("")))
            cursor = baseline["next_cursor"]
            deadline = time.monotonic() + 5
            while True:
                remaining = deadline - time.monotonic()
                assert remaining > 0, "Missing external patch change on OSC Out."
                notice = await checked(
                    "poll_osc_changes",
                    cursor=cursor,
                    prefix="/patch",
                    watch_address="/patch",
                    wait_seconds=remaining,
                )
                if any("Init Sine" in str(event["args"]) for event in notice["events"]):
                    break
                cursor = notice["next_cursor"]
        finally:
            other.close()
        await checked("load_patch", name="Init Saw")
        home_patch = (await checked("surge_status"))["current_patch"]
        category = (await checked("next_patch", category=True))["current_patch"]
        assert Path(home_patch).parent != Path(category).parent
        previous = (await checked("next_patch", category=True, previous=True))["current_patch"]
        assert Path(previous).parent != Path(category).parent
        await checked("load_patch", name="Init Saw")
        assert (await checked("set_standard_tuning"))["verified"]
        # Every documented /ne kind is sent to an independently identified sounding note.
        lead = await checked("start_note", note="C4", velocity=80)
        harmony = await checked("start_note", frequency_hz=329.63, velocity=75)
        assert lead["note_id"] != harmony["note_id"]
        for key, val in (
            ("pan", 0.8),
            ("volume", 0.6),
            ("pitch", -5.0),
            ("pressure", 0.5),
            ("timbre", 0.25),
        ):
            moved = await checked(
                "set_note_expression", note_id=lead["note_id"], parameter=key, value=val
            )
            assert moved["delivery"] == "sent" and not moved["verified"]
        await checked("release_note", note_id=lead["note_id"], velocity=42)
        assert [v["note_id"] for v in (await checked("held_notes"))["voices"]] == [
            harmony["note_id"]
        ]
        await checked("release_note", note_id=harmony["note_id"])
        phrase = await checked(
            "play_performance",
            bpm=180,
            notes=[
                {
                    "note": "F#3",
                    "duration": 0.5,
                    "expression": [{"at": 0.25, "parameter": "pitch", "value": 2}],
                },
                {"note": "A3", "at": 0.25, "duration": 0.5},
                {"frequency_hz": 277.18, "at": 0.5, "duration": 0.5},
            ],
        )
        assert phrase["events_processed"] == 7 and not (await checked("held_notes"))["voices"]
        run = await checked(
            "play_performance", background=True, notes=[{"note": "C4", "duration": 32}]
        )
        assert run["delivery"] == "scheduled"
        assert (await checked("performance_status", performance_id=run["performance_id"]))[
            "state"
        ] == "playing"
        assert (await checked("stop_performance", performance_id=run["performance_id"]))[
            "state"
        ] == "stopped"
        lfo = "/param/a/vlfo/1/deform"
        await checked("set_parameter", parameter="/param/a/vlfo/1/type", value=0)
        assert "2" in (await checked("get_parameter", parameter=lfo))["deform_modes"]
        opt = lfo + "/deform+"
        option_snapshot = await checked("capture_parameters", parameters=[opt])
        assert (await checked("set_parameter", parameter=opt, value=1))["observed"] == 1
        assert (await checked("get_parameter", parameter=opt))["value"] == 1
        await checked("apply_recipe", steps=option_snapshot["steps"])
        assert (await checked("set_parameter_option", parameter=lfo, option="deform", value=2))[
            "observed"
        ] == 2
        assert not (await invoke("set_parameter_option", parameter=lfo, option="deform", value=3))[
            "ok"
        ]

        catalog = await checked("discover_parameters", include_disabled=True, limit=1)
        assert catalog["observed"] > 500
        effects = await checked("list_effects")
        assert len(effects["slots"]) == 16
        # The designed sound must arrive in the units the recipe names, on the real engine.
        recipe = await invoke("design_sound", description="wide evolving pad with reverb")
        await checked("load_patch", name=recipe["start_patch"])
        designed = await checked(
            "apply_recipe", steps=recipe["steps"], modulations=recipe["modulations"]
        )
        assert designed["verified"] == designed["expected"] == len(recipe["steps"])
        assert [route["verified"] for route in designed["modulations"]] == [True]
        summary = await checked("describe_patch")
        assert summary["name"] == "Init Saw" and list(summary["scenes"]) == ["a"]
        scene = summary["scenes"]["a"]
        assert scene["oscillators"][0]["controls"]["Unison Voices"] == "7 voices"
        assert scene["oscillators"][0]["controls"]["Unison Detune"] == "24.00 cents"
        assert [osc["muted"] for osc in scene["oscillators"]] == [False, False, True]
        assert scene["filters"][0]["type"] == "LP 24 dB"
        assert scene["filters"][0]["cutoff"] == "900.00 Hz"
        assert scene["amp_envelope"]["attack"] == "700.0 ms"
        assert scene["amp_envelope"]["release"] == "3.00 s"
        assert [(fx["type"], fx["bypassed"]) for fx in summary["effects"]] == [("Reverb 2", False)]
        assert summary["effects"][0]["controls"]["Mix"] == "30.00 %"
        # The engine reports the route with its modulator index.
        assert summary["modulation"][0]["source"].startswith("a/vlfo_1")
        assert summary["lfos"][0]["source"] == "a/vlfo_1"
        assert summary["lfos"][0]["rate"] == "0.100 Hz"
        # A numbered control is checked against the algorithm chosen earlier in the same recipe.
        fm_bell = (await invoke("design_sound", description="bell"))["steps"]
        assert (await checked("apply_recipe", steps=fm_bell))["verified"] == len(fm_bell)
        ratio = await checked("get_parameter", parameter="/param/a/osc/1/param2")
        assert ratio["doc"]["name"] == "M1 Ratio" and ratio["display"] == "C : 5"
        details = await checked("patch_info", name="Init Saw")
        assert details["author"] == "Surge Synth Team" and details["category"] == "Templates"
        packs = await invoke("list_patches", source="thirdparty", limit=1)
        if packs["patches"]:
            pack = packs["patches"][0]["pack"]
            assert pack and (await invoke("list_patches", search=pack, limit=1))["count"] == 1
        await checked("load_patch", name=recipe["start_patch"])
        await checked("set_effect", chain="b", slot=2, effect_type="Rotary")
        await checked("set_effect", chain="b", slot=2, effect_type="Off")
        capture = await checked("capture_parameters", parameters=["filter1_cutoff", "macro_1"])
        await checked("set_filter", cutoff=0.75, resonance=0.2)
        await checked("set_envelope", release=0.22)
        await checked("set_macro", number=1, value=0.4)
        await checked("apply_recipe", steps=capture["steps"])
        await checked("set_parameter_option", parameter="filter1_cutoff", option="extend", value=1)
        await checked("set_effect", chain="a", slot=1, effect_type="Delay", bypass=True)
        routes = dict(source="vlfo_1", target="filter1_cutoff", scene="a")
        await checked("set_modulation", **routes, depth=0.3)
        assert any(
            r["target"] == "/param/a/filter/1/cutoff"
            for r in (await checked("list_modulations"))["routes"]
        )
        route_state = await checked("get_modulation", **routes)
        assert route_state["depth"] == pytest.approx(0.3, abs=0.0001) and not route_state["muted"]
        await checked("set_modulation", **routes, depth=1.0, mute=True)
        assert (await checked("get_modulation", **routes))["muted"]
        await checked("set_modulation", **routes, depth=0.0, mute=True)
        await checked("set_parameter", parameter="osc_type", value=2)
        wt = await checked("get_wavetable")
        if wt["id"] < 0:
            wt = await checked("cycle_wavetable")
        await checked("cycle_wavetable")
        await checked("set_wavetable", wavetable_id=int(wt["id"]))
        for name, args in [
            ("play_note", dict(note="C3", seconds=0.1)),
            ("play_chord", dict(notes=["C3", "Eb3", "G3"], seconds=0.1)),
            ("play_melody", dict(notes=["C3", "D3"], note_seconds=0.1)),
            ("play_frequency", dict(hz=440.0, seconds=0.1)),
            ("send_midi_cc", dict(controller=1, value=0)),
            ("send_aftertouch", dict(value=0)),
            ("pitch_bend", dict(value=0)),
            ("stop_notes", dict(immediate=True)),
        ]:
            assert (await checked(name, **args))["delivery"] == "sent"
        mappings = await checked("list_tunings", search="Concert A", kind="kbm", limit=1)
        await checked("load_tuning", path=mappings["tunings"][0]["path"])
        scale = tmp_path / "MCP test.scl"
        scale.write_text("! test scale\nTest\n2\n700.0\n2/1\n", encoding="ascii")
        for kind, file in (("scl", scale), ("kbm", Path(mappings["tunings"][0]["path"]))):
            custom = tmp_path / ("custom scale." + kind)
            custom.write_bytes(file.read_bytes())
            changed = await checked("set_tuning_folder", kind=kind, path=str(tmp_path))
            assert changed["delivery"] == "sent" and not changed["verified"]
            try:
                listing = await checked("list_tunings", kind=kind, directory=str(tmp_path))
                assert any(item["path"] == str(custom) for item in listing["tunings"])
                assert (await checked("load_tuning", path=custom.name, use_default_folder=True))[
                    "verified"
                ]
            finally:
                await checked("set_tuning_folder", kind=kind, reset=True)
            factory_folder = "SCL" if kind == "scl" else "KBM Concert Pitch"
            factory_root = Path(mappings["tunings"][0]["path"]).parent.parent / factory_folder
            pick = next(factory_root.rglob("*." + kind))
            assert (
                await checked(
                    "load_tuning", path=str(pick.relative_to(factory_root)), use_default_folder=True
                )
            )["verified"]
        await checked("load_tuning", path=str(scale))
        assert "MCP test" in (await checked("get_tuning"))["scale"]
        assert (await checked("set_standard_tuning"))["concert_a_hz"] == 440
        target = tmp_path / "MCP bass.fxp"
        await checked("save_patch", name=str(target), user=False)
        assert target.read_bytes().startswith(b"CcnK")
        assert not (await invoke("save_patch", name=str(target), user=False))["ok"]
        await checked("save_patch", name=str(target), user=False, overwrite=True)
        if "SURGE_USER_PATCH_DIR" in env:
            # Run native-folder writes only against the explicitly disposable test library.
            category_dir = f"MCP verification {uuid.uuid4().hex}"
            relative = f"{category_dir}/First.fxp"
            native = await checked("save_patch", name=relative, use_synth_user_folder=True)
            shared = Path(env["SURGE_USER_PATCH_DIR"]) / relative
            assert Path(native["path"]) == shared and shared.read_bytes()[:4] == b"CcnK"
            assert (
                await checked(
                    "save_patch", name=relative, use_synth_user_folder=True, overwrite=True
                )
            )["via"] == "save_user"
            await checked("load_patch", path=relative, use_synth_user_folder=True)
            assert not (await invoke("save_patch", name=relative, use_synth_user_folder=True))["ok"]
            singleton = await invoke("next_patch")
            assert not singleton["ok"] and "only one patch" in singleton["error"]
            second = f"{category_dir}/Second.fxp"
            await checked("save_patch", name=second, use_synth_user_folder=True)
            await checked("load_patch", path=relative, use_synth_user_folder=True)
            for reverse, wanted in ((False, second), (True, relative)):
                selected = await checked("next_patch", previous=reverse)
                assert Path(selected["current_patch"]).with_suffix(".fxp") == (
                    Path(env["SURGE_USER_PATCH_DIR"]) / wanted
                )
        factory_start = await checked("load_patch", name="Init Saw")
        forward = await checked("next_patch")
        backward = await checked("next_patch", previous=True)
        original = Path(factory_start["path"])
        assert Path(forward["current_patch"]).parent == original.parent
        assert Path(forward["current_patch"]).stem != original.stem
        assert Path(backward["current_patch"]).with_suffix(".fxp") == original
        await checked("random_patch")
        await checked("load_patch", path=str(target))
        assert (await checked("get_parameter", parameter="osc_type"))["value"] == 2
        bad = await invoke("set_parameter", parameter="/param/missing_control", value=0.5)
        assert not bad["ok"] and "missing_control" in bad["error"]
        if os.environ.get("SURGE_TEST_RENDER") == "1":
            output = tmp_path / "preview.wav"
            rendered = await checked(
                "render_preview",
                notes=["C3", "G3"],
                seconds=0.25,
                patch_path=str(target),
                output_path=str(output),
            )
            assert rendered["rms"] > 0 and not rendered["silent"]
            with wave.open(str(output)) as wav:
                assert (
                    wav.getnchannels(),
                    wav.getsampwidth(),
                    wav.getframerate(),
                    wav.getnframes(),
                ) == (2, 2, 44100, 11025)

        if "SURGE_USER_PATCH_DIR" in env:
            await checked("load_patch", name="Init Saw")
            root = Path(env["SURGE_USER_PATCH_DIR"])
            before = {f: f.stat().st_mtime_ns for f in root.rglob("*.fxp")}
            metadata_save = await checked("save_patch", overwrite=True)
            assert metadata_save["verified"] and Path(metadata_save["path"]).is_file()
            deadline = time.monotonic() + 15
            while True:
                changed = [f for f in root.rglob("*.fxp") if f.stat().st_mtime_ns != before.get(f)]
                if any(f.read_bytes()[:4] == b"CcnK" for f in changed):
                    break
                assert time.monotonic() < deadline, "No file appeared for the metadata-named save"
                await asyncio.sleep(0.05)
        if "render_preview" not in called:
            result = await invoke(
                "render_preview",
                notes=["C4"],
                seconds=0.25,
                output_path=str(tmp_path / "optional.wav"),
            )
            assert result.get("ok") or result.get("reason")
        assert called == registered, (registered - called, called - registered)

    # A client without shared libraries uses the synth's native step commands in both directions.
    hidden_root = str(tmp_path / "no-shared-library")
    remote_env = {**env, "SURGE_DATA_DIR": hidden_root, "SURGE_USER_PATCH_DIR": hidden_root}
    async with session("stdio", remote_env) as remote:
        for _ in range(16):
            moved = await call(remote, "next_patch", category=True)
            assert moved["ok"], moved
            first = Path(moved["current_patch"])
            if len(list(first.parent.glob("*.fxp"))) > 1:
                break
        else:
            pytest.fail("Expected an installed category containing multiple patches")
        step = await call(remote, "next_patch")
        back = await call(remote, "next_patch", previous=True)
        assert step["ok"] and back["ok"], (step, back)
        assert Path(step["current_patch"]).parent == first.parent
        assert Path(step["current_patch"]).stem != first.stem
        assert Path(back["current_patch"]).with_suffix(".fxp") == first.with_suffix(".fxp")


def test_cli_doctor_failure_is_json() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as unused:
        unused.bind(("127.0.0.1", 0))
        proc = subprocess.run(
            [
                _python(),
                "-m",
                "surge_xt_mcp",
                "--doctor",
                "--osc-send-port",
                str(unused.getsockname()[1]),
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env={**os.environ, "SURGE_OSC_HOST": "127.0.0.1", "SURGE_OSC_TIMEOUT": "0.1"},
        )
    assert proc.returncode == 1
    state = json.loads(proc.stdout)
    assert state["osc"]["connected"] is False and state["osc"]["hint"]


@pytest.mark.skipif(
    os.environ.get("SURGE_TEST_DISPOSABLE") != "1" or not os.environ.get("SURGE_TEST_JACK_PORTS"),
    reason="Requires an isolated live synth with its two JACK output ports selected",
)
async def test_note_expression_audio() -> None:
    """Measure this synth's digital output, including routed per-note pressure and timbre."""
    import jack
    import numpy as np

    left, right = os.environ["SURGE_TEST_JACK_PORTS"].split(",")
    env = {
        key: os.environ[key]
        for key in ("SURGE_OSC_SEND_PORT", "SURGE_OSC_RECV_PORT", "SURGE_DATA_DIR")
    }
    meter = jack.Client("surge_mcp_meter")
    try:
        ports = [meter.inports.register(name) for name in ("left", "right")]
        blocks: deque[Any] = deque(maxlen=math.ceil(0.22 * meter.samplerate / meter.blocksize))

        @meter.set_process_callback
        def capture(frames: int) -> None:
            blocks.append(np.stack([p.get_array() for p in ports], axis=1))

        meter.activate()
        for source, port in zip((left, right), ports, strict=True):
            meter.connect(source, port)

        async def measure() -> dict[str, float]:
            blocks.clear()
            await asyncio.sleep(0.42)
            captured = list(blocks)
            assert len(captured) == blocks.maxlen
            data = np.concatenate(captured)
            means = np.sqrt(np.mean(data**2, axis=0))
            chan = data[:, np.argmax(means)]
            spectrum = abs(np.fft.rfft(chan * np.hanning(len(chan)), 65536))
            return {
                "left": float(means[0]),
                "right": float(means[1]),
                "hz": float((20 + np.argmax(spectrum[20:])) * meter.samplerate / 65536),
            }

        async with session("stdio", env) as remote:

            async def checked(tool_name: str, **args: object) -> dict[str, Any]:
                result = await call(remote, tool_name, **args)
                assert result.get("ok"), f"{tool_name} returned {result}"
                return result

            await checked("stop_notes", immediate=True)
            await checked("load_patch", name="Init Sine")
            assert (await checked("set_standard_tuning"))["concert_a_hz"] == 440
            await checked("set_envelope", attack=0.0, sustain=1.0, release=0.0)
            voice = (await checked("start_note", note="A4", velocity=95))["note_id"]
            baseline = await measure()
            await checked("set_note_expression", note_id=voice, parameter="pitch", value=12)
            octave = await measure()
            await checked("set_note_expression", note_id=voice, parameter="pan", value=0)
            panned_left = await measure()
            await checked("set_note_expression", note_id=voice, parameter="pan", value=1)
            panned_right = await measure()
            await checked("set_note_expression", note_id=voice, parameter="volume", value=0)
            muted = await measure()
            await checked("release_note", note_id=voice, velocity=62)
            assert abs(baseline["hz"] - 440) < 3 and abs(octave["hz"] - 880) < 5
            assert (
                panned_left["left"] > 2 * panned_left["right"]
                and panned_right["right"] > 2 * panned_right["left"]
            )
            assert max(muted["left"], muted["right"]) < baseline["left"] * 0.05
            routed = {}
            for parameter, source in (("pressure", "pat"), ("timbre", "timbre")):
                await checked("set_modulation", source=source, target="osc_pitch", depth=0.35)
                note = (await checked("start_note", note="A4", velocity=95))["note_id"]
                await checked("set_note_expression", note_id=note, parameter=parameter, value=1)
                routed[parameter] = await measure()
                await checked("release_note", note_id=note)
                await checked("set_modulation", source=source, target="osc_pitch", depth=0)
                assert routed[parameter]["hz"] > baseline["hz"] * 1.05, routed
            note = (await checked("start_note", frequency_hz=432, velocity=95))["note_id"]
            microtonal = await measure()
            await checked("release_note", note_id=note)
            released = await measure()
            assert (
                abs(microtonal["hz"] - 432) < 3 and max(released["left"], released["right"]) < 0.001
            )
            print(
                "OSC audio observations",
                json.dumps(
                    {
                        "baseline": baseline,
                        "octave": octave,
                        "left_pan": panned_left,
                        "right_pan": panned_right,
                        "muted": muted,
                        "routed": routed,
                        "microtonal": microtonal,
                        "released": released,
                    },
                    sort_keys=True,
                ),
            )
    finally:
        meter.close()


@pytest.mark.skipif(
    os.environ.get("SURGE_TEST_DISPOSABLE") != "1" or os.environ.get("SURGE_TEST_SURFACE") != "1",
    reason="Requires an explicit live OSC surface sweep on a disposable synth",
)
async def test_instrument_control_surface() -> None:
    """Read the catalog and exercise each deform family on a disposable patch."""
    env = {k: os.environ[k] for k in ("SURGE_OSC_SEND_PORT", "SURGE_OSC_RECV_PORT")}
    if "SURGE_DATA_DIR" in os.environ:
        env["SURGE_DATA_DIR"] = os.environ["SURGE_DATA_DIR"]
    async with session("stdio", env) as remote:

        async def checked(tool_name: str, **args: object) -> dict[str, Any]:
            r = await call(remote, tool_name, **args)
            assert r.get("ok"), (tool_name, args, r)
            return r

        await checked("load_patch", name="Init Saw")
        rows = {}
        offset = 0
        while True:
            page = await checked(
                "discover_parameters", offset=offset, limit=500, include_disabled=True
            )
            for row in page["parameters"]:
                assert row["address"] not in rows
                rows[row["address"]] = row["value"]
            if page["next_offset"] is None:
                break
            offset = page["next_offset"]
        assert len(rows) >= 774
        for address, expected in rows.items():
            current = await checked("get_parameter", parameter=address)
            assert current["address"] == address and abs(current["value"] - expected) <= 0.001, (
                address
            )
        count = 0

        async def deform(address: str, value: int) -> None:
            nonlocal count
            r = await checked("get_parameter", parameter=address)
            assert "deform" in r["options"]
            choices = r["deform_modes"]
            assert choices is None or str(value) in choices
            assert (
                await checked(
                    "set_parameter_option", parameter=address, option="deform", value=value
                )
            )["observed"] == value
            count += 1

        for scene in ("a", "b"):
            for suffix, v in (
                ("highpass", 3),
                ("mixer/noise/color", 1),
                ("aeg/release", 1),
                ("mixer/rm1x2/volume", 6),
                ("mixer/rm2x3/volume", 12),
                ("filter/feedback", 1),
            ):
                await deform(f"/param/{scene}/{suffix}", v)
        for i, v in enumerate((2, 2, 0, 2, 0, 1, 2, 1, 0, 2)):
            await checked("set_parameter", parameter="/param/b/slfo/2/type", value=i)
            await deform("/param/b/slfo/2/deform", v)
        for alg, number, v in (
            (1, 2, 1),
            (5, 7, 1),
            (6, 7, 1),
            (8, 3, 3074),
            (9, 2, 20),
            (9, 7, 128),
            (11, 3, 1),
        ):
            await checked("set_parameter", parameter="osc_type", scene="b", osc=2, value=alg)
            await deform(f"/param/b/osc/2/param{number}", v)
        for alg, number, v in (("Delay", 3, 3), ("Tape", 1, 3), ("Bonsai", 2, 1)):
            await checked("set_effect", chain="global", slot=2, effect_type=alg)
            await deform(f"/param/fx/global/2/param{number}", v)
        for parameter, option, value in (
            ("/param/a/portamento", "gliss", 1),
            ("/param/a/portamento", "retrig", 1),
            ("/param/a/portamento", "const_rate", 1),
            ("/param/a/portamento", "curve", -1),
            ("/param/a/vlfo/1/rate", "tempo_sync", 1),
            ("/param/a/highpass", "enable", 1),
            ("/param/a/osc/1/param6", "abs", 1),
            ("/param/a/filter/1/cutoff", "extend", 1),
        ):
            assert (
                await checked(
                    "set_parameter_option", parameter=parameter, option=option, value=value
                )
            )["observed"] == value
        await checked("load_patch", name="Init Saw")
        print(f"OSC surface: {len(rows)} reads, {count} deform writes, 9 option families")


RECIPE_REQUESTS = (
    "dark punchy reese bass",
    "808 sub",
    "snappy pluck with delay",
    "glassy bell",
    "wide evolving cinematic pad with reverb",
    "lush strings",
    "brass stab",
    "drawbar organ with chorus",
    "electric piano keys",
    "screaming distorted lead with glide",
    "noisy drone",
    "wobble bass",
    "an unusual sound",
)


@pytest.mark.skipif(
    os.environ.get("SURGE_TEST_DISPOSABLE") != "1" or os.environ.get("SURGE_TEST_SURFACE") != "1",
    reason="Requires a disposable Surge XT. Loads the template and edits it for each request.",
)
async def test_every_recipe_family_is_confirmed_by_the_engine() -> None:
    """Each family, modifier, effect and route must be accepted and read back by Surge XT."""
    env = {k: os.environ[k] for k in ("SURGE_OSC_SEND_PORT", "SURGE_OSC_RECV_PORT")}
    if "SURGE_DATA_DIR" in os.environ:
        env["SURGE_DATA_DIR"] = os.environ["SURGE_DATA_DIR"]
    async with session("stdio", env) as remote:
        titles = set()
        for request in RECIPE_REQUESTS:
            recipe = await call(remote, "design_sound", description=request)
            titles.add(recipe["title"])
            assert (await call(remote, "load_patch", name=recipe["start_patch"]))["ok"]
            result = await call(
                remote, "apply_recipe", steps=recipe["steps"], modulations=recipe["modulations"]
            )
            assert result["ok"], (request, result)
            assert result["verified"] == len(recipe["steps"]), (request, result["failures"])
            assert all(route["verified"] for route in result["modulations"]), request
            summary = await call(remote, "describe_patch")
            first = summary["scenes"]["a"]["filters"][0]
            assert first["type"] in ("LP 12 dB", "LP 24 dB"), (request, first)
            cutoff = next(s["reason"] for s in recipe["steps"] if s["address"].endswith("/cutoff"))
            hertz = float(first["cutoff"].split()[0])
            assert f"Cutoff {hertz:.0f} Hz" in cutoff, (request, first["cutoff"], cutoff)
        assert len(titles) == 11
        # A scene B recipe makes scene B the sounding scene of a Single-mode patch.
        recipe = await call(remote, "design_sound", description="808 sub", scene="b")
        assert (await call(remote, "load_patch", name=recipe["start_patch"]))["ok"]
        result = await call(
            remote, "apply_recipe", steps=recipe["steps"], modulations=recipe["modulations"]
        )
        assert result["ok"] and result["verified"] == len(recipe["steps"]), result
        summary = await call(remote, "describe_patch")
        assert summary["active_scene"] == "b" and list(summary["scenes"]) == ["b"]
        assert summary["scenes"]["b"]["oscillators"][0]["type"] == "Sine"
        assert (await call(remote, "load_patch", name="Init Saw"))["ok"]
