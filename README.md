<p align="center">
  <img src="assets/banner.svg" alt="Surge XT MCP: AI sound design and live control for the Surge XT synthesizer" width="100%">
</p>

<p align="center">
  <a href="https://github.com/RandyNorthrup/surge-xt-mcp/actions/workflows/ci.yml"><img src="https://github.com/RandyNorthrup/surge-xt-mcp/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://pypi.org/project/surge-xt-mcp/"><img src="https://img.shields.io/pypi/v/surge-xt-mcp?label=pypi&color=6e56cf" alt="Version on PyPI"></a>
  <a href="https://github.com/RandyNorthrup/surge-xt-mcp/releases"><img src="https://img.shields.io/github/downloads/RandyNorthrup/surge-xt-mcp/total?label=downloads&color=0ea5e9" alt="Downloads"></a>
  <a href="https://github.com/RandyNorthrup/surge-xt-mcp/stargazers"><img src="https://img.shields.io/github/stars/RandyNorthrup/surge-xt-mcp?style=flat&label=stars&color=f59e0b" alt="GitHub stars"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/RandyNorthrup/surge-xt-mcp?color=22c55e" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.11%20to%203.14-3776ab?logo=python&logoColor=white" alt="Python 3.11 to 3.14">
  <img src="https://img.shields.io/badge/MCP-stdio%20%2B%20HTTP-6e56cf" alt="MCP transports: stdio and Streamable HTTP">
  <img src="https://img.shields.io/badge/Surge%20XT-1.3.4-ec4899" alt="Tested with Surge XT 1.3.4">
</p>

<p align="center"><strong>Describe a sound in plain English. Hear it in Surge XT seconds later.</strong></p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#add-the-server-to-your-mcp-client">Install</a> ·
  <a href="#tools-54">Tools</a> ·
  <a href="#troubleshooting">Troubleshooting</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

Surge XT MCP is a [Model Context Protocol](https://modelcontextprotocol.io/) server that lets an AI assistant design sounds, browse patches and play notes on [Surge XT](https://surge-synthesizer.github.io/), the free open-source hybrid synthesizer. It drives your running synth through Surge XT's own OSC interface, in the standalone app or inside your DAW, and reads every change back, so the assistant tells you what Surge XT did.

<p align="center">
  <img src="assets/workflow.svg" alt="A request for a wide evolving pad with reverb becomes a recipe in real units, and Surge XT confirms every step." width="100%">
</p>

## What you can do

- **Design a sound from a sentence.** `design_sound` turns "dark punchy reese bass" or "wide evolving pad with reverb" into a recipe you can read: every step names its value in Hz, seconds, cents or dB and says why. `apply_recipe` sends it and confirms each step with Surge XT.
- **Understand any patch.** `describe_patch` reads the whole sound in one call: oscillators, filters, envelopes, effects, macros and modulation, in Surge XT's own units.
- **Shape it live.** Friendly controls for filters, envelopes, macros, effects, wavetables and modulation, plus direct access to all 770+ Surge XT parameters.
- **Play it.** Notes, chords, melodies, microtonal pitches and timed polyphonic scores with per-note pitch, pan, volume, timbre and pressure.
- **Browse the library offline.** Search the factory, third-party and user patches (over 3,000 on a standard install) by name, category or author pack, then load, step, randomize and save.
- **Retune it.** Browse and load Scala scales and keyboard mappings, and return to concert pitch in one call.
- **Render to WAV.** Optional headless rendering through the `surgepy` bindings. Without them the tool says so. It never fakes audio.

## Quick start

### 1. Set up Surge XT

Install [Surge XT 1.3.4](https://surge-synthesizer.github.io/) and open it, standalone or as a plugin. In **Menu → OSC Settings** enable:

- **OSC In** on port `53280`
- **OSC Out** to `127.0.0.1` on port `53281`

Keep Surge XT open while you use the live tools. Patch browsing, recipes and the parameter catalog work without it.

### 2. Install uv

The server runs through [uv](https://docs.astral.sh/uv/getting-started/installation/), which fetches it from [PyPI](https://pypi.org/project/surge-xt-mcp/) together with its Python on first start. Nothing else to install.

### 3. Add the server to your MCP client

Every client runs the same command:

```console
uvx surge-xt-mcp
```

Pick your client under [Add the server to your MCP client](#add-the-server-to-your-mcp-client) for the exact setup.

### 4. Run a sound check

Ask your assistant:

> Run a Surge XT sound check.

It reports the server version, the patch libraries it found and the OSC connection, then plays a C major chord. If you hear it, you are ready:

> Design a dark punchy bass in Surge XT, play a low riff so I can hear it, then save it as *Midnight Reese*.

## Add the server to your MCP client

Most clients share one JSON shape. Where a section below says "the standard block", it means this:

```json
{
  "mcpServers": {
    "surge-xt": {
      "command": "uvx",
      "args": ["surge-xt-mcp"]
    }
  }
}
```

If Surge XT uses other OSC ports, append them to `args`: `"--osc-send-port", "48000", "--osc-recv-port", "48001"`.

The `claude`, `codex`, `gemini`, `grok`, `opencode` and `code` commands below were run with these arguments against scratch configurations. The other entries follow each client's documentation as of November 2026.

<details>
<summary><strong>Claude Desktop</strong></summary>

Open **Settings → Developer → Edit Config**, add the standard block to `claude_desktop_config.json` and restart Claude Desktop. [Example file](examples/claude_desktop_config.json)

</details>

<details>
<summary><strong>Claude Code</strong></summary>

```console
claude mcp add surge-xt -- uvx surge-xt-mcp
```

Add `--scope user` to use it in every project. To share it with a repository, put the standard block in `.mcp.json` at the repository root.

</details>

<details>
<summary><strong>Cursor</strong></summary>

Add the standard block to `~/.cursor/mcp.json`, or to `.cursor/mcp.json` in a project. [Example file](examples/cursor_mcp.json)

</details>

<details>
<summary><strong>VS Code (GitHub Copilot)</strong></summary>

```console
code --add-mcp '{"name":"surge-xt","command":"uvx","args":["surge-xt-mcp"]}'
```

The quotes above suit Bash and Zsh. To add it by hand, put this in `.vscode/mcp.json`, which uses a `servers` key. [Example file](examples/vscode_mcp.json)

```json
{
  "servers": {
    "surge-xt": {
      "type": "stdio",
      "command": "uvx",
      "args": ["surge-xt-mcp"]
    }
  }
}
```

Current VS Code builds also read the standard block from `.mcp.json` at the workspace root.

</details>

<details>
<summary><strong>Codex CLI</strong></summary>

```console
codex mcp add surge-xt -- uvx surge-xt-mcp
```

Or add it to `~/.codex/config.toml`:

```toml
[mcp_servers.surge-xt]
command = "uvx"
args = ["surge-xt-mcp"]
```

</details>

<details>
<summary><strong>Gemini CLI</strong></summary>

```console
gemini mcp add surge-xt uvx surge-xt-mcp
```

This writes `.gemini/settings.json` in the current project, and Gemini CLI asks you to trust the folder first. Add `-s user` before the name to install it for every project. By hand, add the standard block to `~/.gemini/settings.json`.

</details>

<details>
<summary><strong>Grok CLI</strong></summary>

```console
grok mcp add surge-xt uvx surge-xt-mcp
```

</details>

<details>
<summary><strong>OpenCode</strong></summary>

```console
opencode mcp add surge-xt -- uvx surge-xt-mcp
```

This writes your global `opencode.jsonc`. By hand, the entry looks like this:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "surge-xt": {
      "type": "local",
      "command": ["uvx", "surge-xt-mcp"]
    }
  }
}
```

</details>

<details>
<summary><strong>Windsurf (Devin Desktop)</strong></summary>

Open **Customize → MCPs → Open MCP config file** and add the standard block. Current builds keep it in `~/.config/devin/mcp_config.json` (`%APPDATA%\devin\mcp_config.json` on Windows). Older Windsurf builds use `~/.codeium/windsurf/mcp_config.json`.

</details>

<details>
<summary><strong>Cline</strong></summary>

Click the **MCP Servers** icon, open the **Configure** tab, choose **Configure MCP Servers** and add the standard block to `cline_mcp_settings.json`.

</details>

<details>
<summary><strong>Zed</strong></summary>

Add this to `settings.json` (**Settings → AI → MCP Servers → Add Local Server** opens the same entry). Zed uses a `context_servers` key.

```json
{
  "context_servers": {
    "surge-xt": {
      "command": "uvx",
      "args": ["surge-xt-mcp"]
    }
  }
}
```

</details>

<details>
<summary><strong>Goose</strong></summary>

Add this under `extensions` in `~/.config/goose/config.yaml` (`%APPDATA%\Block\goose\config\config.yaml` on Windows), or run `goose configure` and choose **Add Extension → Command-line Extension**. Goose calls the keys `cmd` and `envs`.

```yaml
extensions:
  surge-xt:
    name: surge-xt
    type: stdio
    enabled: true
    cmd: uvx
    args: ["surge-xt-mcp"]
    timeout: 300
```

</details>

<details>
<summary><strong>Continue</strong></summary>

Add this to `~/.continue/config.yaml`. Continue lists servers and runs MCP tools in agent mode.

```yaml
mcpServers:
  - name: surge-xt
    type: stdio
    command: uvx
    args:
      - "surge-xt-mcp"
```

</details>

<details>
<summary><strong>JetBrains AI Assistant and Junie</strong></summary>

In AI Assistant, open **Settings → Tools → AI Assistant → Model Context Protocol (MCP)**, choose **Add** and paste the standard block. For Junie, put the standard block in `~/.junie/mcp/mcp.json`, or `.junie/mcp/mcp.json` in a project.

</details>

<details>
<summary><strong>Kiro and Amazon Q Developer CLI</strong></summary>

Add the standard block to `~/.kiro/settings/mcp.json`, or `.kiro/settings/mcp.json` in a workspace. The Amazon Q Developer CLI is now the Kiro CLI and reads the same file.

</details>

<details>
<summary><strong>LM Studio</strong></summary>

In the **Program** tab choose **Install → Edit mcp.json** and add the standard block. Needs LM Studio 0.3.17 or later.

</details>

<details>
<summary><strong>Warp</strong></summary>

Open **Settings → Agents → MCP servers**, choose **Add** and paste the standard block.

</details>

<details>
<summary><strong>Any other client</strong></summary>

Register a stdio server whose command is `uvx` with the single argument `surge-xt-mcp`. A client that only speaks HTTP can use the [shared server](#several-clients-at-once) at `http://127.0.0.1:8000/mcp`.

</details>

### Update

`uvx` reuses the version it first downloaded. To move to the newest release, run this once and restart your client:

```console
uvx surge-xt-mcp@latest --version
```

### Install once

To install the server as a permanent command instead of running it through `uvx`:

```console
uv tool install surge-xt-mcp
```

Then use `surge-xt-mcp` as the command, with no arguments, in any block above. `pip install surge-xt-mcp` works too if you manage your own Python environment.

## Example prompts

- "What is this patch doing? Then make it darker and wider."
- "Find me five warm pads from the third-party packs and play each one."
- "Design a plucky bell with delay, then route the mod wheel to the filter cutoff."
- "Add a spring reverb to scene A and show me its controls."
- "Play a slow four-bar progression in D minor with this patch."
- "Load a 19-tone equal temperament scale and play an ascending run."
- "Watch the synth and tell me which knobs I move."

## Tools (54)

| Workflow | Tools |
| --- | --- |
| Manage named synths | `list_instances`, `select_instance`, `register_instance` |
| Check the connection and installed libraries | `surge_status`, `surge_doctor` |
| Design and apply a sound | `design_sound`, `apply_recipe` |
| Understand the current sound | `describe_patch`, `get_parameter`, `list_modulations`, `get_modulation`, `list_effects`, `get_wavetable`, `get_tuning` |
| Browse, load and save patches | `list_patch_categories`, `list_patches`, `patch_info`, `load_patch`, `next_patch`, `random_patch`, `save_patch` |
| Find controls | `list_parameters` (curated, offline), `discover_parameters` (live, searchable, paginated) |
| Edit controls and compare versions | `set_parameter`, `set_parameter_option`, `set_filter`, `set_envelope`, `set_macro`, `capture_parameters` |
| Effects, modulation and wavetables | `set_effect`, `set_modulation`, `set_wavetable`, `cycle_wavetable` |
| Tuning | `list_tunings`, `load_tuning`, `set_tuning_folder`, `set_standard_tuning` |
| Audition | `play_note`, `play_chord`, `play_melody`, `play_frequency`, `stop_notes` |
| Perform with controllers | `send_midi_cc`, `pitch_bend`, `send_aftertouch` |
| Hold and shape individual voices | `start_note`, `set_note_expression`, `held_notes`, `release_note` |
| Play a polyphonic score | `play_performance`, `performance_status`, `stop_performance` |
| Follow edits made in Surge XT or another controller | `poll_osc_changes` |
| Render a stereo WAV from a saved patch | `render_preview` |

Each tool carries a title and read-only, destructive and idempotent hints, so clients can label it and skip confirmation for the 21 tools that only read.

**Prompts:** `sound_check`, `design_a_sound`, `explain_current_patch`, `find_a_patch`. **Resources:** `surge://guide`, `surge://parameters`, `surge://performance`.

### Good to know

- **Values.** Float controls take normalized values from 0 to 1, integer controls take raw indices and switches take 0 or 1. Every read returns Surge XT's display text, such as `900.00 Hz` or `700.0 ms`. [Unit ranges](docs/OSC.md#real-units-behind-normalized-values)
- **Recipes.** `design_sound` suggests a factory template as `start_patch`. Load it first for a predictable result. Applied to another patch, a recipe keeps that patch's effects, routes and untouched controls.
- **Confirmation.** Edits report `verified` when Surge XT read the value back. Notes and MIDI controller messages have no receipt in OSC, so those tools report `delivery: "sent"`.
- **Saving.** Saving over an existing patch needs `overwrite=true`. Omit the name to save under the patch's own name and category.
- **A/B comparison.** `capture_parameters` returns steps you can pass back to `apply_recipe` to restore the earlier values.
- **Stopping.** `stop_notes` interrupts any audition. `immediate=true` also cuts the tails.

### Expressive performance

Start two notes of the same pitch with `start_note`. Each result has its own `note_id`. Pass one ID to `set_note_expression` to bend that voice, pan it, change its volume or vary timbre and pressure. `release_note` accepts a release velocity.

`play_performance` plays overlapping voices on a beat grid. Times are in beats, and expression times count from the start of their note.

```json
{
  "bpm": 100,
  "notes": [
    {"note": "F#3", "duration": 2, "velocity": 94,
     "expression": [{"at": 1, "parameter": "pitch", "value": 2}]},
    {"at": 0.5, "note": "A3", "duration": 1.5, "release_velocity": 48}
  ]
}
```

For a longer score, pass `background=true`. The tool returns a performance ID at once. `performance_status` reports progress, and `stop_performance` releases only that score's voices.

### Following the synth

To follow a patch loaded from the Surge XT window or another controller, call `poll_osc_changes` with `watch_address="/patch"` and `prefix="/patch"`, then pass the returned cursor on the next call. Each event says whether it was pushed by the synth or found by reading the address back.

## Configuration

Set these as environment variables in your client's server entry (most clients accept an `env` object next to `command` and `args`). [`.env.example`](.env.example) lists them with comments.

| Variable | Default | Meaning |
| --- | --- | --- |
| `SURGE_INSTANCE_NAME` | `default` | Name for the primary synth on the usual send and receive ports |
| `SURGE_INSTANCES` | None | Additional synths on the same host, separated by commas, each written as `name:in:out` |
| `SURGE_OSC_HOST` | `127.0.0.1` | Host running Surge XT |
| `SURGE_OSC_SEND_PORT` | `53280` | Surge XT OSC In port |
| `SURGE_OSC_RECV_PORT` | `53281` | Surge XT OSC Out port, where replies arrive |
| `SURGE_OSC_LISTEN_HOST` | `127.0.0.1` | Local IPv4 address that receives replies. For a synth on another machine, use this machine's LAN address |
| `SURGE_OSC_TIMEOUT` | `2.0` | Seconds to wait for a reply |
| `SURGE_PATCH_TIMEOUT` | `15.0` | Seconds allowed for patch loads, saves and library refreshes, up to 30 |
| `SURGE_DATA_DIR` | Platform default | Surge XT factory data folder, for portable or relocated installs |
| `SURGE_USER_PATCH_DIR` | Platform default | Surge XT user patch folder |
| `SURGE_PATCH_DIRS` | None | Extra patch folders, separated like `PATH` |
| `MCP_TRANSPORT` | `stdio` | `stdio` or `http` (Streamable HTTP) |
| `MCP_HTTP_HOST` | `127.0.0.1` | HTTP bind address |
| `MCP_HTTP_PORT` | `8000` | HTTP port |
| `MCP_HTTP_PUBLIC_HOST` | None | Extra hostname accepted from an HTTP client or reverse proxy |

Command-line flags override the matching variables: `--osc-host`, `--osc-send-port`, `--osc-recv-port` and `--transport`. `--version` prints the version. `--doctor` prints the diagnosis as JSON and exits with status 1 when the OSC round trip fails.

### Several synths in one DAW

Give every Surge XT plug-in two unique ports under **Menu → OSC Settings**. For example, use In `53280` and Out `53281` for Bass, In `53282` and Out `53283` for Keys, and In `53284` and Out `53285` for Pad. Enable both directions and send replies to `127.0.0.1` on the same machine.

Set `SURGE_INSTANCE_NAME=bass` and `SURGE_INSTANCES=keys:53282:53283,pad:53284:53285` in your MCP server environment. Restart the server and call `list_instances`. Check each row's `connected` flag and patch against the plug-in before making edits. Names refer to port pairs and stay the same when you reorder DAW tracks.

All live tools accept an optional `instance`. For example, call `set_filter(instance="bass", cutoff=0.42)` to change just Bass. Use `select_instance(name="pad")` to direct subsequent calls in this MCP session to Pad. An explicit target overrides that choice for one call. Keep the same target for note IDs, scores and change cursors.

To add a synth until server restart, call `register_instance(name="lead", send_port=53286, recv_port=53287)`, then `surge_status(instance="lead")`. Registration is shared across sessions and leaves your selection unchanged. Add the entry to `SURGE_INSTANCES` to keep it across restarts.

### Several clients at once

Every MCP client can start its own server. Surge XT sends its replies to one port, so the first server to start owns that port and passes a copy of each reply to the other servers on the same machine. When it exits, one of the others takes the port over. `surge_status` reports `reply_port_mode` as `direct` for the owner and `shared` for the rest.

A client on another machine, or one that only speaks HTTP, can use one shared server instead:

```console
uvx surge-xt-mcp --transport http
```

Then point each client at `http://127.0.0.1:8000/mcp` as a Streamable HTTP server.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| `No reply from Surge XT` | Open Surge XT and enable both OSC In and OSC Out in **Menu → OSC Settings**. The two ports must match the server's. Ask the assistant to run `surge_doctor`. |
| `Could not bind OSC reply port` | A program that does not share the port holds it. Servers from 0.2.1 on share it with each other, so [update](#update) and restart any client that still runs an older one. For any other program, close it or pick another pair of ports. |
| `surge-xt-cli` exits while notes play | The command-line player in the 1.3.4 release runs OSC notes on two threads at once. The standalone application and the plug-ins do not. To run headless, build the player with the upstream fix: [`tests/build-surge-xt-cli.sh`](tests/build-surge-xt-cli.sh). |
| Ports refuse to open on Windows | Hyper-V and WSL can reserve the default ports. Pick a free pair such as `48000` and `48001` in Surge XT and pass `--osc-send-port` and `--osc-recv-port`. [Details](docs/OSC.md#setup) |
| The client cannot find `uvx` | Desktop apps do not always see your shell's `PATH`. Use the full path to `uvx` as the command. |
| Tools report `sent` but you hear nothing | Notes have no receipt in OSC. Check Surge XT's audio output, or the track's input monitoring in your DAW. |
| `legacy_text` protocol in `surge_status` | Surge XT 1.3.0 answers in an older format. Update to 1.3.4 for patch queries and modulation readback. |

## Optional: render WAV files

`render_preview` renders notes from a saved patch to a stereo WAV without a running synth. It needs NumPy and the Surge XT Python bindings (`surgepy`), which are built from the [Surge XT source](https://github.com/surge-synthesizer/surge/tree/release_xt_1.3.4/src/surge-python) and are not part of the standard installer. When they are missing, the tool explains how to enable it and the live tools keep working. Results include the sample rate, peak, RMS and a silence flag. An existing file is replaced only after a render succeeds.

## How it works

```text
MCP client (Claude, Cursor, VS Code, Codex, ...)
        |  MCP over stdio or Streamable HTTP
        v
surge-xt-mcp (Python)
   |-- patch library scan (.fxp files on disk, offline)
   |-- recipe engine (words -> steps in real units)
   |-- OSC client --UDP 53280--> Surge XT 1.3.4 (standalone or in a DAW)
   |<-- replies and display values --UDP 53281--|
   `-- optional surgepy engine -> WAV files
```

The server uses only Surge XT's documented OSC interface. [OSC reference](docs/OSC.md) · [Product brief](PROJECT_BRIEF.md) · [Delivery plan](PLAN.md)

## Development

```console
uv sync --locked --extra dev
uv run pytest
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy
```

The default suite needs no synth: it uses real UDP sockets and real MCP clients over both transports. Opt-in tests drive a disposable Surge XT instance through every tool, every parameter and every recipe family. [Contributing](CONTRIBUTING.md) · [Verification results](docs/verification/release-0.2.0.md)

## Roadmap

- Move to version 2 of the MCP Python SDK.
- List the server in the MCP registry.
- Count PyPI installs in the downloads badge once the download statistics services list the package.

## License

[MIT](LICENSE). Surge XT itself is GPL-3.0-or-later software by the Surge Synth Team. This project communicates with it over OSC and redistributes no Surge XT code. It is not affiliated with the Surge Synth Team. [Notice](NOTICE) · [Security](SECURITY.md)
