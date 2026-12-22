# Plan — Surge XT MCP

Product contract: [`PROJECT_BRIEF.md`](PROJECT_BRIEF.md). This file records architecture, verified research, milestones, gates, and delivery evidence.

## Named synth instances (unreleased)

The registry assigns one OSC client and independent edit, voice and playback state to each port pair. A request binds its target before entering the edit lock, including nested recipe calls. Background scores retain the target that started them. The server shares the registry across clients and tracks the selected name per MCP session.

`tests/test_instances.py` exercises two UDP peers over stdio and HTTP, explicit and default routing, simultaneous playback, invalid names, conflicting ports and shutdown. A real DAW still requires separate OSC In and Out settings in each plug-in.

## Research and version verification (2026-11-28)

- **Surge XT control surfaces** (Surge XT source + manual, fetched this session): full two-way OSC since 1.3.0. Defaults from `src/common/globals.h`: OSC In `53280`, OSC Out `53281`, out IP `127.0.0.1`. Dispatcher in `src/surge-xt/osc/OpenSoundControl.cpp` confirms: `/param/...` normalized floats with `/q` query prefix and `/doc/...` replies; `/q/all_params`, `/q/all_mods`; `/mnote`, `/fnote`, `/pbend`, `/cc`, `/ne`; `/allnotesoff`; `/patch/load|load_user|save|save_user|random|incr|decr` plus `/q/patch`; `/wavetable/<a|b>/osc/<1-3>/...`; `/mod/[mute/][a|b/]<source>[/index]` with (target-address, depth) args; extended options (`abs+`, `enable+`, `extend+`, `tempo_sync+`, `deform+`, portamento options).
- **surgepy** (stubs in `src/surge-python/surgepy`): `createSurge(sampleRate)`, `loadPatch`, `playNote`, `releaseNote`, `process`, `getOutput`, `createMultiBlock`, `processMultiBlock`, `savePatch`. Not in the standard installer; built with `SURGE_BUILD_PYTHON_BINDINGS=ON`. Therefore optional, never required.
- **Patch library** (verified on this machine): `C:\ProgramData\Surge XT\patches_factory` with bundled `.fxp` files across Basses/Brass/Chords/FX/Keys/Leads/MPE/Pads/Percussion/Plucks/Polysynths/Sequences/Splits/Templates/Tutorials; user patches under `Documents\Surge XT\Patches`. `.fxp` is a binary container with embedded XML — the server loads/saves through Surge XT itself rather than writing FXP bytes.
- **MCP SDK:** official Python SDK (`mcp`, Tier 1) with FastMCP; `python-osc` (pure Python) for OSC; Pydantic validation. Transports: stdio default, Streamable HTTP optional. Tested with the MCP Inspector pattern and an in-process tool-registry test.
- **Local toolchain:** Python 3.14 (project supports 3.11+), Node 24, uv 0.12, gh 2.87 authenticated as RandyNorthrup. Surge XT data dirs present on this machine.

## Architecture

- `config.py` — env config with Surge-accurate defaults and defensive parsing.
- `osc_client.py` — threaded UDP reply listener + query collector (settle window for Surge's multi-message replies). All note/CC values sent as floats per Surge's type checks.
- `catalog.py` — curated friendly parameters; raw `/param/...` passthrough for the full set; live discovery is the authority (documented beta limitation).
- `patches.py` — cross-platform library scan (factory/thirdparty/user/extra).
- `recipes.py` — deterministic English→recipe rules; note-name parsing with strict validation.
- `render.py` — optional surgepy bridge; explicit unavailable reporting.
- `server.py` — FastMCP tools/resources/prompts; structured dict results; no silent success (readback tips, doctor guidance).

## Milestones

### M1 — Beta core (v0.1.0b0) — original beta

- Scope: all modules above, 20+ tools, resources/prompts, tests, CI, README/banner/social assets, examples.
- Acceptance: pytest green (catalog/recipes negative cases, temp-library scan, fake-Surge OSC round-trip, MCP registry ≥18 tools); ruff + mypy strict green; server lists tools via MCP client; README commands executed.
- Red drills: invalid note names rejected; unknown parameters rejected; recipe values clamped; OSC timeout reported (not faked) when no Surge replies; render without surgepy reports unavailable.
- Gates: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`. Security gates since 0.2.1: `uvx pip-audit` on the locked runtime requirements in CI and locally, `gitleaks git` on the history, and on GitHub CodeQL with the security and quality queries for Python and the workflows, secret scanning with push protection, and Dependabot alerts and security updates.

### M2 — Live-catalog hardening (v0.1.x)

- Sync full catalog from `/q/all_params` + `/doc` replies; type curated helpers from live data; FX-chain helpers; modulation inspection (`/q/mod`, `/q/all_mods`).

### M3 — Distribution (v0.2)

- PyPI publish as `surge-xt-mcp` (owner account action), `uvx surge-xt-mcp` one-liner, release automation, SBOM if demanded.

## Definition of done (per milestone)

Tests + gates green in this session, docs match behavior, CHANGELOG updated, no placeholder production code, deferred gates named with owner and reason.

## Release review after M2

The historical M2 checkpoint is preserved at commit `59afcac`. The current ledger extends the instrument workflows. RC2 corrects legacy-protocol diagnostics and OSC query deadlines. Its release review compares the published package, the local wheel, and the upstream OSC surface. Hosted CI builds the source distribution and tests its installed wheel on each configured platform. [Release review](docs/verification/ship-review.md)

## M2 acceptance and verification

The M2 checkout targeted 0.2.0rc1. The installed Windows library contains 637 factory patches and 2,371 third-party patches. Verification covers standalone discovery, a disposable official CLI synth, native audio and both MCP transports. See [readiness](docs/verification/readiness.md) and [verification results](docs/verification/results.md).

## Complete instrument controls

Extend the canonical tools with every documented 1.3.4 OSC command family. Test held-note independence, timed expression, category changes, deformation modes, route inspection and relative tuning loads on an isolated synth. Maintain a command-family map with verification results. [Instrument controls](docs/verification/instrument-controls.md)

## 0.2.0 release readiness

Make a described sound arrive as described, let a client explain any patch in one call, and ship a release that any MCP client can install. Recipes are written in real units and set every control they rely on. `apply_recipe` validates a numbered control after the engine confirms its algorithm and can add modulation routes. `describe_patch` and `patch_info` are new. Tools carry titles and hints, a blocked reply port recovers, and the handshake reports this server's version. [Release verification](docs/verification/release-0.2.0.md)

Distribution (M3): a tag-driven workflow publishes the wheel, source archive and checksums to GitHub Releases, then uploads the same files to PyPI through trusted publishing. Clients run `uvx surge-xt-mcp`. [PyPI publishing checks](docs/verification/pypi-publishing.md)

Several servers (0.2.1): servers on one machine share Surge XT's reply port, so every MCP client's own server reads and follows the synth. The synth tests run against a Surge XT 1.3.4 player built with the upstream fix for OSC notes. [0.2.1 verification](docs/verification/release-0.2.1.md)

```quality-ledger
{
  "schema_version": 1,
  "work": {
    "id": "M2",
    "title": "Production synth workflows",
    "scope_revision": 11,
    "brief": "PROJECT_BRIEF.md",
    "brief_reason": null,
    "rules": [
      {"path": "AGENTS.md", "revision": "1"}
    ],
    "inputs": [
      "pyproject.toml",
      "uv.lock"
    ],
    "environment": {
      "platform": "windows",
      "tools": {
        "pytest": "9.2.0",
        "ruff": "0.17.6",
        "mypy": "2.4.1",
        "python-osc": "1.10.3",
        "mcp": "1.30.0",
        "python": "3.12.14"
      }
    }
  },
  "requirements": [
    {
      "id": "REQ-M2",
      "statement": "Support reliable discovery, editing, performance, and persistence on the standard OSC engine alongside offline tools. Cover the full documented instrument control surface.",
      "priority": "critical",
      "acceptance": [
        "AC-M2"
      ],
      "superseded_by": null
    },
    {
      "id": "REQ-R020",
      "statement": "A described sound arrives in Surge XT as described, a client can explain any patch in one call, and every mainstream MCP client can install a published release whose documentation matches the code.",
      "priority": "critical",
      "acceptance": [
        "AC-R020",
        "AC-PYPI",
        "AC-SHARE"
      ],
      "superseded_by": null
    }
  ],
  "acceptance": [
    {
      "id": "AC-M2",
      "requirement": "REQ-M2",
      "given": "An MCP session, the installed synth or a controlled UDP peer, and a writable patch destination",
      "when": "Users inspect or edit synth state, audition, and save or reload a patch",
      "then": "Tools provide observed state or explicit delivery limits, reject invalid input and expose actionable failures. Users can perform polyphonic note expression, select categories and tuning folders, set supported deform modes and inspect an individual modulation route. Background scores can be monitored and stopped independently. Captured raw options can be restored, and concert tuning can be restored after custom mappings. External changes are observable through independent cursors and exact-address readback.",
      "checks": [
        "behavior",
        "red"
      ],
      "manual_reason": null
    },
    {
      "id": "AC-R020",
      "requirement": "REQ-R020",
      "given": "An MCP session, the installed synth or a controlled UDP peer, the installed patch library and the built wheel",
      "when": "A user designs a sound from words, applies it, asks what a patch is doing, searches the library, or starts a second server on the same reply port",
      "then": "Recipes use real units, set the algorithm, unison voices, filter type and mutes they depend on, match whole words and name a start template. The engine confirms every step and route, and a numbered control is validated against the algorithm chosen earlier in the recipe or the recipe stops and reports what was applied. One call summarizes the sounding patch in display units, patch files yield author and comment offline, and search matches the pack folder. Tools carry titles and hints, the handshake reports this server's version, a taken reply port is named and recovers when freed, and the README, examples and figure agree with the registered tools and the release URL.",
      "checks": [
        "behavior",
        "red"
      ],
      "manual_reason": null
    },
    {
      "id": "AC-PYPI",
      "requirement": "REQ-R020",
      "given": "A version tag with its GitHub Release, and a PyPI trusted publisher for the release workflow of this repository in the pypi environment",
      "when": "The tag is pushed, or the workflow is run by hand for an existing release, and a user runs uvx surge-xt-mcp",
      "then": "The workflow uploads the checksum-verified files of the GitHub Release to PyPI with a short-lived OIDC token and no stored credential, skipping files PyPI already has. uvx runs the published package. The package description has no relative link or image and points at the files of the matching tag, and the README and examples install from PyPI without a version or URL.",
      "checks": [
        "behavior",
        "red"
      ],
      "manual_reason": null
    },
    {
      "id": "AC-SHARE",
      "requirement": "REQ-R020",
      "given": "Two or more server processes on one machine configured for the same Surge XT, and a Surge XT 1.3.4 player built with the upstream fix for OSC notes",
      "when": "A second MCP client starts its own server, the server that owns the reply port closes, is killed or falls silent, another program holds the port, or the synth tests play notes",
      "then": "Every server reads and follows the synth. The first owns the reply port and copies each reply to the others, for this machine and this synth only. A guest binds the port when its owner is gone and keeps its own socket until then. A pushed value that repeats the last one seen is not reported as a change, and a full dump reports the values it finds changed. A port held by another program, a reserved port and a non-IPv4 reply address are each named. The synth tests complete repeatedly without losing the synth.",
      "checks": [
        "behavior",
        "red"
      ],
      "manual_reason": null
    }
  ],
  "tasks": [
    {
      "id": "TASK-M2",
      "purpose": "Extend the existing synth workflows and verify them through MCP, UDP and filesystem checks.",
      "acceptance": [
        "AC-M2"
      ],
      "depends_on": [],
      "changes": [
        {"path": "src/surge_xt_mcp/osc_client.py", "action": "modify"},
        {"path": "src/surge_xt_mcp/config.py", "action": "modify"},
        {"path": "src/surge_xt_mcp/server.py", "action": "modify"},
        {"path": "src/surge_xt_mcp/catalog.py", "action": "modify"},
        {"path": "src/surge_xt_mcp/patches.py", "action": "modify"},
        {"path": "src/surge_xt_mcp/render.py", "action": "modify"},
        {"path": "tests/test_osc_and_server.py", "action": "modify"},
        {"path": "tests/test_patches_config.py", "action": "modify"},
        {"path": "tests/test_catalog_recipes.py", "action": "modify"},
        {"path": ".github/workflows/ci.yml", "action": "modify"},
        {"path": "README.md", "action": "modify"},
        {"path": "docs/OSC.md", "action": "modify"},
        {"path": "CHANGELOG.md", "action": "modify"},
        {"path": ".env.example", "action": "modify"},
        {"path": "tests/test_mcp_workflows.py", "action": "create"},
        {"path": "src/surge_xt_mcp/__init__.py", "action": "modify"},
        {"path": "pyproject.toml", "action": "modify"},
        {"path": "uv.lock", "action": "modify"},
        {"path": "src/surge_xt_mcp/performance.py", "action": "create"},
        {"path": "tests/test_performance_controls.py", "action": "create"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "action": "create"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "action": "create"},
        {"path": "tests/native-macos.sh", "action": "create"},
        {"path": "docs/verification/ship-review.md", "action": "modify"}
      ],
      "status": "verified",
      "evidence": [
        "R022B-FLOW",
        "R022B-VOICE-DRILL"
      ],
      "blocker": null,
      "superseded_by": null
    },
    {
      "id": "TASK-R020",
      "purpose": "Rework the recipe engine on live ranges, add the patch summary and offline patch details, harden reply-port ownership, describe the tools to clients, and prepare an installable, documented release.",
      "acceptance": [
        "AC-R020",
        "AC-PYPI"
      ],
      "depends_on": [
        "TASK-M2"
      ],
      "changes": [
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "action": "modify"},
        {"path": ".github/dependabot.yml", "action": "modify"},
        {"path": ".github/workflows/release.yml", "action": "create"},
        {"path": "CONTRIBUTING.md", "action": "create"},
        {"path": "LICENSE", "action": "modify"},
        {"path": "NOTICE", "action": "create"},
        {"path": "SECURITY.md", "action": "create"},
        {"path": "assets/banner.png", "action": "modify"},
        {"path": "assets/banner.svg", "action": "modify"},
        {"path": "assets/workflow.svg", "action": "create"},
        {"path": "examples/claude_desktop_config.json", "action": "modify"},
        {"path": "examples/cursor_mcp.json", "action": "modify"},
        {"path": "examples/vscode_mcp.json", "action": "create"},
        {"path": "src/surge_xt_mcp/recipes.py", "action": "modify"},
        {"path": "tests/test_docs.py", "action": "create"}
      ],
      "status": "verified",
      "evidence": [
        "R022B-FLOW",
        "R022B-RECIPE-DRILL",
        "R022B-DESCRIPTION-DRILL"
      ],
      "blocker": null,
      "superseded_by": null
    },
    {
      "id": "TASK-SHARE",
      "purpose": "Let the servers of several MCP clients share Surge XT's reply port, and run the synth tests against a player that does not exit under OSC notes.",
      "acceptance": [
        "AC-SHARE"
      ],
      "depends_on": [
        "TASK-R020"
      ],
      "changes": [
        {"path": "tests/build-surge-xt-cli.sh", "action": "create"},
        {"path": ".github/workflows/codeql.yml", "action": "create"}
      ],
      "status": "verified",
      "evidence": [
        "R022B-FLOW",
        "R022B-SHARING-DRILL"
      ],
      "blocker": null,
      "superseded_by": null
    }
  ],
  "evidence": [
    {
      "id": "REVIEW-M2",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Read the source, baseline tests, product contract and the matching Surge release dispatcher. Checked live dump and empty modulation behavior.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "1a2eb5b7176c0db4bd3720304a266cf2b26a7fdd7ba8b17d5aceb2d211319305"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "4f24dc498f03c632ec7737ec8a279cb1635c13756032af5f706d75b20e1bae48"},
        {"path": "pyproject.toml", "sha256": "d9c5d330947d2234fcbc73f765b191fd075403fbadc30b76f2eb3dc9d15dfcf4"},
        {"path": "uv.lock", "sha256": "88fc644046703bed0ba1430dfc4f7ae90c846226c6beda21d2b7d41ad983a374"}
      ],
      "scope_sha256": "0c690f2f6b3e599e06af023e72d477c7f8fadf7da5a0a1432dc256a114d52b7c",
      "red": null,
      "reason": "The packaging inputs changed. The current review covers dependency compatibility and isolated wheel verification."
    },
    {
      "id": "REVIEW-M2-RC1",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Reviewed package compatibility against python-osc 1.9.0 and the installed 1.10.3. Reviewed live data, query correlation, separate synth test targets and native render acceptance.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "96f724e63dca19ebf167c7206ac5e2a3703a049049e144d7a1a9d1d6f536c942"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "pyproject.toml", "sha256": "cd67e858b3ae298cdf56a3243333c43c87815cff91efcb1c0e5b4e705b75c09b"},
        {"path": "uv.lock", "sha256": "77692e935551793373232fb0fac557283d973f71fe0dec678833fbda70e009ac"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": null,
      "reason": "HTTP host configuration and SDK compatibility changed. Repeat readiness and the package, transport and stale-save checks."
    },
    {
      "id": "TEST-M2-RC1",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Ran the full suite using an installed wheel as the MCP server, both transports, a disposable Surge XT CLI instance, and the real native renderer. Inspected the saved patch and decoded the resulting WAV.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/results.md", "sha256": "c243f774e08fba782e8eaadb6189e8402888270f99ee0206be43749afe48298a"},
      "inputs": [
        {"path": ".env.example", "sha256": "47d1212dd6d704abb91d0de594b2578ce5963d54308f66ff68b5dddd47dc8a97"},
        {"path": ".github/workflows/ci.yml", "sha256": "106208580d4340b6e303fe4bb37c0c99c30c8c4b7ef996bcb358197052992cb6"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "1877ddadd37dc2c383fb3ec0616e35089d4bf6dee706145ca8f160f1f3bb97f2"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "README.md", "sha256": "4ba486a80d252694f7576eda938e2fadd0354ef3a6729f2cb84afe3d593405a5"},
        {"path": "docs/OSC.md", "sha256": "8bb0f165b48c53a7223ffe260123521e29fa72a624f30c49c0aaaca139c9316a"},
        {"path": "pyproject.toml", "sha256": "cd67e858b3ae298cdf56a3243333c43c87815cff91efcb1c0e5b4e705b75c09b"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "f89226b0ba29132aa9c69788b975a37110bdddcaad455a5ad617060239186454"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "0eb06e1f36efbf53f1df83709fedef76af78f1c3ab47d9f215dd8465b5b6bc52"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "4c62a00a5e1e5f5c92278641ec4904557a362aff67f77cec1e3411cab5d6a7a2"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "ddb5bd7c2e911ca7e805fb1fc38cf127a403d2fc41c78a543094833327daabb3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "ceb860f8141df70c3c6177f329b5d7e46919a3eaaff671bff87d243d25952583"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6b838a25ae6760594263074121c4e4f66c499179598b66d33e83e86d2b0efa13"},
        {"path": "tests/test_osc_and_server.py", "sha256": "95ccac2d45c3e15e6a9fb7d507eb48f7832564b15a07254377ec7f699f52029d"},
        {"path": "tests/test_patches_config.py", "sha256": "0dff3be123dbc015025b3bfde6a417c3232a1f132499b0cde5f6f7806e2be6d2"},
        {"path": "uv.lock", "sha256": "77692e935551793373232fb0fac557283d973f71fe0dec678833fbda70e009ac"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": null,
      "reason": "HTTP host configuration and SDK compatibility changed. Repeat readiness and the package, transport and stale-save checks."
    },
    {
      "id": "DRILL-M2-RC1",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "python",
        "-"
      ],
      "method": "Ran the same stale-file test against baseline, mutated and restored byte-identical source in a disposable working directory.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/save-regression.md", "sha256": "4e637e9b1224ae8ec86e8f2bb952c280e06e8e012e38f2fbfd0ba882cfe2cce6"},
      "inputs": [
        {"path": ".env.example", "sha256": "47d1212dd6d704abb91d0de594b2578ce5963d54308f66ff68b5dddd47dc8a97"},
        {"path": ".github/workflows/ci.yml", "sha256": "106208580d4340b6e303fe4bb37c0c99c30c8c4b7ef996bcb358197052992cb6"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "1877ddadd37dc2c383fb3ec0616e35089d4bf6dee706145ca8f160f1f3bb97f2"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "README.md", "sha256": "4ba486a80d252694f7576eda938e2fadd0354ef3a6729f2cb84afe3d593405a5"},
        {"path": "docs/OSC.md", "sha256": "8bb0f165b48c53a7223ffe260123521e29fa72a624f30c49c0aaaca139c9316a"},
        {"path": "pyproject.toml", "sha256": "cd67e858b3ae298cdf56a3243333c43c87815cff91efcb1c0e5b4e705b75c09b"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "f89226b0ba29132aa9c69788b975a37110bdddcaad455a5ad617060239186454"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "0eb06e1f36efbf53f1df83709fedef76af78f1c3ab47d9f215dd8465b5b6bc52"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "4c62a00a5e1e5f5c92278641ec4904557a362aff67f77cec1e3411cab5d6a7a2"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "ddb5bd7c2e911ca7e805fb1fc38cf127a403d2fc41c78a543094833327daabb3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "ceb860f8141df70c3c6177f329b5d7e46919a3eaaff671bff87d243d25952583"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6b838a25ae6760594263074121c4e4f66c499179598b66d33e83e86d2b0efa13"},
        {"path": "tests/test_osc_and_server.py", "sha256": "95ccac2d45c3e15e6a9fb7d507eb48f7832564b15a07254377ec7f699f52029d"},
        {"path": "tests/test_patches_config.py", "sha256": "0dff3be123dbc015025b3bfde6a417c3232a1f132499b0cde5f6f7806e2be6d2"},
        {"path": "uv.lock", "sha256": "77692e935551793373232fb0fac557283d973f71fe0dec678833fbda70e009ac"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": {
        "mutation": "Remove the before/after file identity comparison for FXP verification.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert not server.save_patch(str(target), user=False, overwrite=True)[\"saved\"]",
        "observed_diagnostic": "assert not server.save_patch(str(target), user=False, overwrite=True)[\"saved\"]",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "ceb860f8141df70c3c6177f329b5d7e46919a3eaaff671bff87d243d25952583"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "a9ba276ccf0900e89f0ddd3bdaf3617edbe459e73385bbedea3290b34dd3def9"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "ceb860f8141df70c3c6177f329b5d7e46919a3eaaff671bff87d243d25952583"}
        ]
      },
      "reason": "HTTP host configuration and SDK compatibility changed. Repeat readiness and the package, transport and stale-save checks."
    },
    {
      "id": "REVIEW-M2-HTTP",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Checked the runtime dependency floor, configured HTTP bind and advertised authority, and repeated the stdio/HTTP client tests.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "0065344ec528fb258d13b6223bd2b555ca4839a8922aa602ff969b69de023f5b"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "pyproject.toml", "sha256": "e579c72fa867d79b1c36fd45829b6807d5549a49eb8121e6648efa2de7cc8b26"},
        {"path": "uv.lock", "sha256": "ee1861574af1f3054e21c71d4c6357ffd4b8bacbc80fe221a7f5694bfc7b7503"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": null,
      "reason": "The instrument functionality scope changed. Run the expanded workflow and tests."
    },
    {
      "id": "TEST-M2-FINAL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Ran the suite with the final wheel, configured HTTP authority, real disposable synth and native renderer. Repeated the portable tests on Windows and Linux and inspected the results.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/results.md", "sha256": "b8efa48b6097559f5680b0c16b5417da49452987355e18b9b75246faf194058e"},
      "inputs": [
        {"path": ".env.example", "sha256": "059728c9d3ddca81903e8c2ee5e7fddc4ae55323894f1f3433b4e2e97b1d4cd7"},
        {"path": ".github/workflows/ci.yml", "sha256": "106208580d4340b6e303fe4bb37c0c99c30c8c4b7ef996bcb358197052992cb6"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "1877ddadd37dc2c383fb3ec0616e35089d4bf6dee706145ca8f160f1f3bb97f2"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "README.md", "sha256": "b8c53c470609a89438f62e676fb9f7adbafc76555466b70dca7252cb23b7e381"},
        {"path": "docs/OSC.md", "sha256": "8bb0f165b48c53a7223ffe260123521e29fa72a624f30c49c0aaaca139c9316a"},
        {"path": "pyproject.toml", "sha256": "e579c72fa867d79b1c36fd45829b6807d5549a49eb8121e6648efa2de7cc8b26"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "f89226b0ba29132aa9c69788b975a37110bdddcaad455a5ad617060239186454"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "afb7f4fba9ab5b698c2a956eb814b54373290f15a047d4c16f98bb4d30434217"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "4c62a00a5e1e5f5c92278641ec4904557a362aff67f77cec1e3411cab5d6a7a2"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "ddb5bd7c2e911ca7e805fb1fc38cf127a403d2fc41c78a543094833327daabb3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "60b4a1790c4a8e532cc59762d1b299fed00ca61030fdedc066ee06feeb8b96f9"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "9b9d28a22f3e6b9f1162ae88a0159e1a69eb10ebd437eb99545971129605089c"},
        {"path": "tests/test_osc_and_server.py", "sha256": "95ccac2d45c3e15e6a9fb7d507eb48f7832564b15a07254377ec7f699f52029d"},
        {"path": "tests/test_patches_config.py", "sha256": "0dff3be123dbc015025b3bfde6a417c3232a1f132499b0cde5f6f7806e2be6d2"},
        {"path": "uv.lock", "sha256": "ee1861574af1f3054e21c71d4c6357ffd4b8bacbc80fe221a7f5694bfc7b7503"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": null,
      "reason": "The tuning readback implementation and its regression test changed. Re-run the installed-wheel workflow, platform tests and lost-reply drill."
    },
    {
      "id": "DRILL-M2-FINAL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "python",
        "-"
      ],
      "method": "Removed stale-file protection from a disposable final source copy. The same assertion failed and passed after restoration.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/save-regression.md", "sha256": "6c5ac29cd80ac34bf16836740edcc2f951218b9474db510fed41639bb4571dfd"},
      "inputs": [
        {"path": ".env.example", "sha256": "059728c9d3ddca81903e8c2ee5e7fddc4ae55323894f1f3433b4e2e97b1d4cd7"},
        {"path": ".github/workflows/ci.yml", "sha256": "106208580d4340b6e303fe4bb37c0c99c30c8c4b7ef996bcb358197052992cb6"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "1877ddadd37dc2c383fb3ec0616e35089d4bf6dee706145ca8f160f1f3bb97f2"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "README.md", "sha256": "b8c53c470609a89438f62e676fb9f7adbafc76555466b70dca7252cb23b7e381"},
        {"path": "docs/OSC.md", "sha256": "8bb0f165b48c53a7223ffe260123521e29fa72a624f30c49c0aaaca139c9316a"},
        {"path": "pyproject.toml", "sha256": "e579c72fa867d79b1c36fd45829b6807d5549a49eb8121e6648efa2de7cc8b26"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "f89226b0ba29132aa9c69788b975a37110bdddcaad455a5ad617060239186454"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "afb7f4fba9ab5b698c2a956eb814b54373290f15a047d4c16f98bb4d30434217"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "4c62a00a5e1e5f5c92278641ec4904557a362aff67f77cec1e3411cab5d6a7a2"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "ddb5bd7c2e911ca7e805fb1fc38cf127a403d2fc41c78a543094833327daabb3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "60b4a1790c4a8e532cc59762d1b299fed00ca61030fdedc066ee06feeb8b96f9"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "9b9d28a22f3e6b9f1162ae88a0159e1a69eb10ebd437eb99545971129605089c"},
        {"path": "tests/test_osc_and_server.py", "sha256": "95ccac2d45c3e15e6a9fb7d507eb48f7832564b15a07254377ec7f699f52029d"},
        {"path": "tests/test_patches_config.py", "sha256": "0dff3be123dbc015025b3bfde6a417c3232a1f132499b0cde5f6f7806e2be6d2"},
        {"path": "uv.lock", "sha256": "ee1861574af1f3054e21c71d4c6357ffd4b8bacbc80fe221a7f5694bfc7b7503"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": {
        "mutation": "Remove the before/after file identity comparison for FXP verification.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert not server.save_patch(str(target), user=False, overwrite=True)[\"saved\"]",
        "observed_diagnostic": "assert not server.save_patch(str(target), user=False, overwrite=True)[\"saved\"]",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "60b4a1790c4a8e532cc59762d1b299fed00ca61030fdedc066ee06feeb8b96f9"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "d328b1a3a5f8a5c820b74392421a741766d1f7f61e9fb00505ef699ed7a4744d"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "60b4a1790c4a8e532cc59762d1b299fed00ca61030fdedc066ee06feeb8b96f9"}
        ]
      },
      "reason": "The tuning readback implementation and its regression test changed. Re-run the installed-wheel workflow, platform tests and lost-reply drill."
    },
    {
      "id": "TEST-M2-TUNING",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "59 tests passed against the installed wheel and real audio engine. Repeated the live journey twice more and ran 58 portable tests per runtime on Windows and Linux. Confirmed all 14 installed keyboard mapping labels individually.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/results.md", "sha256": "70e4b9f57c0e6b2d7c48d570c4f9f0d23eaba31cfd5ba9347bf7d20de88a80ed"},
      "inputs": [
        {"path": ".env.example", "sha256": "059728c9d3ddca81903e8c2ee5e7fddc4ae55323894f1f3433b4e2e97b1d4cd7"},
        {"path": ".github/workflows/ci.yml", "sha256": "106208580d4340b6e303fe4bb37c0c99c30c8c4b7ef996bcb358197052992cb6"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "05d7c50fe03722f19f1e96ba2194deb221735bc12fd503332e0e9fe1b66c1ce8"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "README.md", "sha256": "b8c53c470609a89438f62e676fb9f7adbafc76555466b70dca7252cb23b7e381"},
        {"path": "docs/OSC.md", "sha256": "8bb0f165b48c53a7223ffe260123521e29fa72a624f30c49c0aaaca139c9316a"},
        {"path": "pyproject.toml", "sha256": "e579c72fa867d79b1c36fd45829b6807d5549a49eb8121e6648efa2de7cc8b26"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "f89226b0ba29132aa9c69788b975a37110bdddcaad455a5ad617060239186454"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "afb7f4fba9ab5b698c2a956eb814b54373290f15a047d4c16f98bb4d30434217"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "4c62a00a5e1e5f5c92278641ec4904557a362aff67f77cec1e3411cab5d6a7a2"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "ddb5bd7c2e911ca7e805fb1fc38cf127a403d2fc41c78a543094833327daabb3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "66d0d3dcda10ec359d9106e302eeaf86b32f808d926cf7d0100c1b2facced8e6"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "c1e8665ef35cce1faea0c3aaa3cde4dc93e0696ca903dd5b50ee27728c59ce11"},
        {"path": "tests/test_osc_and_server.py", "sha256": "5dd458ffa1c35b5ee078553fb88947584bfd4016e80ee17940cf0b15770e84f4"},
        {"path": "tests/test_patches_config.py", "sha256": "0dff3be123dbc015025b3bfde6a417c3232a1f132499b0cde5f6f7806e2be6d2"},
        {"path": "uv.lock", "sha256": "ee1861574af1f3054e21c71d4c6357ffd4b8bacbc80fe221a7f5694bfc7b7503"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": null,
      "reason": "The instrument functionality scope changed. Run the expanded workflow and tests."
    },
    {
      "id": "DRILL-M2-TUNING",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "python",
        "-"
      ],
      "method": "The isolated mutation aborted on a single missing reply. The assertion failed with the mutation and passed after byte-for-byte restoration.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/tuning-regression.md", "sha256": "a0f426a80a837cb57a1dbd33566a8429001cf6c2d3a5930aba65528182a7660b"},
      "inputs": [
        {"path": ".env.example", "sha256": "059728c9d3ddca81903e8c2ee5e7fddc4ae55323894f1f3433b4e2e97b1d4cd7"},
        {"path": ".github/workflows/ci.yml", "sha256": "106208580d4340b6e303fe4bb37c0c99c30c8c4b7ef996bcb358197052992cb6"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "05d7c50fe03722f19f1e96ba2194deb221735bc12fd503332e0e9fe1b66c1ce8"},
        {"path": "PROJECT_BRIEF.md", "sha256": "aa82c75588525c64d475bac1d60a6461f9db6ceafa4d2673388e1eba19b3dd77"},
        {"path": "README.md", "sha256": "b8c53c470609a89438f62e676fb9f7adbafc76555466b70dca7252cb23b7e381"},
        {"path": "docs/OSC.md", "sha256": "8bb0f165b48c53a7223ffe260123521e29fa72a624f30c49c0aaaca139c9316a"},
        {"path": "pyproject.toml", "sha256": "e579c72fa867d79b1c36fd45829b6807d5549a49eb8121e6648efa2de7cc8b26"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "f89226b0ba29132aa9c69788b975a37110bdddcaad455a5ad617060239186454"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "afb7f4fba9ab5b698c2a956eb814b54373290f15a047d4c16f98bb4d30434217"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "4c62a00a5e1e5f5c92278641ec4904557a362aff67f77cec1e3411cab5d6a7a2"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "ddb5bd7c2e911ca7e805fb1fc38cf127a403d2fc41c78a543094833327daabb3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "66d0d3dcda10ec359d9106e302eeaf86b32f808d926cf7d0100c1b2facced8e6"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "c1e8665ef35cce1faea0c3aaa3cde4dc93e0696ca903dd5b50ee27728c59ce11"},
        {"path": "tests/test_osc_and_server.py", "sha256": "5dd458ffa1c35b5ee078553fb88947584bfd4016e80ee17940cf0b15770e84f4"},
        {"path": "tests/test_patches_config.py", "sha256": "0dff3be123dbc015025b3bfde6a417c3232a1f132499b0cde5f6f7806e2be6d2"},
        {"path": "uv.lock", "sha256": "ee1861574af1f3054e21c71d4c6357ffd4b8bacbc80fe221a7f5694bfc7b7503"}
      ],
      "scope_sha256": "87be41acbae34908acf9d85e69246dc15360c0d3b23705d04ccc3a25d9deb327",
      "red": {
        "mutation": "Return failure immediately after the first missing tuning readback packet.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert server.load_tuning(str(path))[\"verified\"]",
        "observed_diagnostic": "assert server.load_tuning(str(path))[\"verified\"]",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "66d0d3dcda10ec359d9106e302eeaf86b32f808d926cf7d0100c1b2facced8e6"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "d41c5c0f91bcca60e94fbfa3254a47136d9f029a6a1b9edf75d55084ad7bf140"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "66d0d3dcda10ec359d9106e302eeaf86b32f808d926cf7d0100c1b2facced8e6"}
        ]
      },
      "reason": "The instrument functionality scope changed. Run the expanded workflow and tests."
    },
    {
      "id": "REVIEW-INSTRUMENT",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Compared the canonical modules, OSC dispatch branches, live receipts and control-specific UI semantics with the requested instrument coverage.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "29ee5f3d366b742317a9a68beec4abadc67b055e7b2ff665bc78ad6d75bc4a56"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "dd98d757a3f68254aac98fe8b6fbba9184b0337ecce074b06fefb7e61f159230"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "30c0011ebc6e5967ec4f5b2e16599dca4e0f1c8af64206796a9872ead7669625",
      "red": null,
      "reason": "Scope now includes dynamic score control, native user-directory saves, raw options and standard tuning. Recheck readiness and behavior."
    },
    {
      "id": "REVIEW-FULL-OSC",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Reviewed upstream dispatcher coverage, passive notifications, recorded audio, raw option validation, file-backed standard tuning and the independent native synth fixtures.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "666b1085a1ca5b4aab3a1eaa78a344b82c5a9cc8fa589f5a346b1ebd86af4540"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "162c05966fa277edbd0cef96ba688d81be715c88b6b9689848d73bff62f81d40"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "e8af2e4f32b3c64dad2775f5428b4fc9fb1aa41dd05df9d71b311b2c0f3ac962",
      "red": null,
      "reason": "External change observation and the note-release handoff were added. Validate the extended instrument surface."
    },
    {
      "id": "REVIEW-OSC-OBSERVATION",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Reviewed bounded cursor behavior, missing unsolicited notifications, independent timed and held voices, the authentic synth data and measured digital output.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "aa297dd4a8882a9b664a0257403bd895f9949f8abdc029ce44c5b82e99dfe00e"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "d2eda313376c20f5e56ac433ec8895c53686f56811d300f5b2dd3e734dbcd657"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "3edbd13d3947972bc98c90ef223c6785b3ebac2616dd2d797b26957d699ef566",
      "red": null,
      "reason": "The 0.2.0 release-readiness work changed the bound sources, brief and package inputs. The checks were repeated and recorded as the RELEASE-020 receipts."
    },
    {
      "id": "INSTRUMENT-BEHAVIOR",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "python",
        "-m",
        "pytest",
        "--tb=short",
        "-rP"
      ],
      "method": "Ran the entire Windows suite against the installed wheel, with real surgepy and the official OSC synth. Ran the full Linux suite with the native synth, two private JACK output channels and the control sweep. Confirmed the VST3 workflow, session recall and audio meters inside Ardour.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/instrument-controls.md", "sha256": "3f621dfe0308584b31676faa39d6f947bbcd09790e0eb123ed1ba206aac4de22"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "77f1a292d2fe2db2806104714518596f9f359feb1ec00709771c13f8cdaae53b"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "9470c22f5988b0b7e26db1ebe1efda1345ec615dd1e6641275201879bfc0c78a"},
        {"path": "PROJECT_BRIEF.md", "sha256": "d2eda313376c20f5e56ac433ec8895c53686f56811d300f5b2dd3e734dbcd657"},
        {"path": "README.md", "sha256": "9509d75633e26392c67ff8b398df39606c0bb821a1350a0677aef2641cd58816"},
        {"path": "docs/OSC.md", "sha256": "83c429a8164a73ec45f42f3afe86a93ef35541870e9d82e21f7d1ad241af207f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "b77c771142b0a4ae0dc8abb5c959fc8a7ce8a92ed21b75f19823e5aea64fe149"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "8f69848829761616e171dbc862795d8dcfa5d9ee2023abe3221fda532f4fc4c8"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "bfbe308b410b7d1cc975388f1ec802423d1f3813c820c784ad791d997db47e69"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "3671701203d4464b3928c863d810ee4335d9d5455d8dd1dc82b24b13ab449c7d"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "1b1eb659876820df3804e78f24d39897acba48930be8392aebc2e2c8a50adc85"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "58b404c345f387a74be6839bf6c0468549fa6f9ef5df75fc2455395b0cd041c4"},
        {"path": "tests/test_osc_and_server.py", "sha256": "1f2ae91e1f07abd0693ded8d0de0b967caa9b297929008fe13c4a95bc9134835"},
        {"path": "tests/test_patches_config.py", "sha256": "d056efe370a2d206183049bbcb52663f7cc0d469241f88bb48fdfe79834d732b"},
        {"path": "tests/test_performance_controls.py", "sha256": "e02a1983f87e92e183a783e99fa5fa695eb9f55b12579809f035975e4930db11"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "3edbd13d3947972bc98c90ef223c6785b3ebac2616dd2d797b26957d699ef566",
      "red": null,
      "reason": "The empty-score validation text changed. The portable and real-synth workflow tests and identity drill were rerun."
    },
    {
      "id": "INSTRUMENT-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "--no-sync",
        "python",
        "build/instrument-test/drill.py"
      ],
      "method": "Mutated the outgoing voice ID in an isolated copy. The independent voice assertion failed as expected. Restored the exact bytes and retested.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/voice-id-drill.md", "sha256": "bca8bf4efe67665c3742aab8694c59485f215b6aec3cc7c1dd28535945c3d563"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "77f1a292d2fe2db2806104714518596f9f359feb1ec00709771c13f8cdaae53b"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "9470c22f5988b0b7e26db1ebe1efda1345ec615dd1e6641275201879bfc0c78a"},
        {"path": "PROJECT_BRIEF.md", "sha256": "d2eda313376c20f5e56ac433ec8895c53686f56811d300f5b2dd3e734dbcd657"},
        {"path": "README.md", "sha256": "9509d75633e26392c67ff8b398df39606c0bb821a1350a0677aef2641cd58816"},
        {"path": "docs/OSC.md", "sha256": "83c429a8164a73ec45f42f3afe86a93ef35541870e9d82e21f7d1ad241af207f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "b77c771142b0a4ae0dc8abb5c959fc8a7ce8a92ed21b75f19823e5aea64fe149"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "8f69848829761616e171dbc862795d8dcfa5d9ee2023abe3221fda532f4fc4c8"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "bfbe308b410b7d1cc975388f1ec802423d1f3813c820c784ad791d997db47e69"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "3671701203d4464b3928c863d810ee4335d9d5455d8dd1dc82b24b13ab449c7d"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "1b1eb659876820df3804e78f24d39897acba48930be8392aebc2e2c8a50adc85"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "58b404c345f387a74be6839bf6c0468549fa6f9ef5df75fc2455395b0cd041c4"},
        {"path": "tests/test_osc_and_server.py", "sha256": "1f2ae91e1f07abd0693ded8d0de0b967caa9b297929008fe13c4a95bc9134835"},
        {"path": "tests/test_patches_config.py", "sha256": "d056efe370a2d206183049bbcb52663f7cc0d469241f88bb48fdfe79834d732b"},
        {"path": "tests/test_performance_controls.py", "sha256": "e02a1983f87e92e183a783e99fa5fa695eb9f55b12579809f035975e4930db11"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "3edbd13d3947972bc98c90ef223c6785b3ebac2616dd2d797b26957d699ef566",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "12c67e374edf4bca431719c6a16c792f5b48e6e391cda986864b47348d2cf977"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"}
        ]
      },
      "reason": "The empty-score validation text changed. The portable and real-synth workflow tests and identity drill were rerun."
    },
    {
      "id": "INSTRUMENT-CLIENT-CHECK",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "--no-sync",
        "python",
        "build/instrument-test/with_host.py",
        "-m",
        "pytest",
        "tests/test_mcp_workflows.py",
        "-k",
        "disposable_synth",
        "--tb=short"
      ],
      "method": "Rechecked the documented empty-score error, the portable suite and all registered MCP calls on the real Windows synth after the wording correction. The report also records the full platform, DAW and digital-audio observations.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/instrument-controls.md", "sha256": "85eee71951bb21e9b2f6de6b6d1aafd8d060223f39514724af931cc9253901c9"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "77f1a292d2fe2db2806104714518596f9f359feb1ec00709771c13f8cdaae53b"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "9470c22f5988b0b7e26db1ebe1efda1345ec615dd1e6641275201879bfc0c78a"},
        {"path": "PROJECT_BRIEF.md", "sha256": "d2eda313376c20f5e56ac433ec8895c53686f56811d300f5b2dd3e734dbcd657"},
        {"path": "README.md", "sha256": "9509d75633e26392c67ff8b398df39606c0bb821a1350a0677aef2641cd58816"},
        {"path": "docs/OSC.md", "sha256": "83c429a8164a73ec45f42f3afe86a93ef35541870e9d82e21f7d1ad241af207f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "b77c771142b0a4ae0dc8abb5c959fc8a7ce8a92ed21b75f19823e5aea64fe149"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "8f69848829761616e171dbc862795d8dcfa5d9ee2023abe3221fda532f4fc4c8"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "bfbe308b410b7d1cc975388f1ec802423d1f3813c820c784ad791d997db47e69"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "1b1eb659876820df3804e78f24d39897acba48930be8392aebc2e2c8a50adc85"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "58b404c345f387a74be6839bf6c0468549fa6f9ef5df75fc2455395b0cd041c4"},
        {"path": "tests/test_osc_and_server.py", "sha256": "1f2ae91e1f07abd0693ded8d0de0b967caa9b297929008fe13c4a95bc9134835"},
        {"path": "tests/test_patches_config.py", "sha256": "d056efe370a2d206183049bbcb52663f7cc0d469241f88bb48fdfe79834d732b"},
        {"path": "tests/test_performance_controls.py", "sha256": "e02a1983f87e92e183a783e99fa5fa695eb9f55b12579809f035975e4930db11"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "3edbd13d3947972bc98c90ef223c6785b3ebac2616dd2d797b26957d699ef566",
      "red": null,
      "reason": "Local category stepping and cross-platform path comparisons changed. Rechecked the registered tools, live browse directions and voice identity."
    },
    {
      "id": "INSTRUMENT-FINAL-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "--no-sync",
        "python",
        "build/instrument-test/drill.py"
      ],
      "method": "Repeated the two-voice mutation test against the final source copy, saw the expected assertion and restored the original bytes.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/voice-id-drill.md", "sha256": "7c57b9c5e4014d50078c138910d7dbc5b76b85a7af96a3756af02b44b7a4248a"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "77f1a292d2fe2db2806104714518596f9f359feb1ec00709771c13f8cdaae53b"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "9470c22f5988b0b7e26db1ebe1efda1345ec615dd1e6641275201879bfc0c78a"},
        {"path": "PROJECT_BRIEF.md", "sha256": "d2eda313376c20f5e56ac433ec8895c53686f56811d300f5b2dd3e734dbcd657"},
        {"path": "README.md", "sha256": "9509d75633e26392c67ff8b398df39606c0bb821a1350a0677aef2641cd58816"},
        {"path": "docs/OSC.md", "sha256": "83c429a8164a73ec45f42f3afe86a93ef35541870e9d82e21f7d1ad241af207f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "b77c771142b0a4ae0dc8abb5c959fc8a7ce8a92ed21b75f19823e5aea64fe149"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "8f69848829761616e171dbc862795d8dcfa5d9ee2023abe3221fda532f4fc4c8"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "bfbe308b410b7d1cc975388f1ec802423d1f3813c820c784ad791d997db47e69"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "1b1eb659876820df3804e78f24d39897acba48930be8392aebc2e2c8a50adc85"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "58b404c345f387a74be6839bf6c0468549fa6f9ef5df75fc2455395b0cd041c4"},
        {"path": "tests/test_osc_and_server.py", "sha256": "1f2ae91e1f07abd0693ded8d0de0b967caa9b297929008fe13c4a95bc9134835"},
        {"path": "tests/test_patches_config.py", "sha256": "d056efe370a2d206183049bbcb52663f7cc0d469241f88bb48fdfe79834d732b"},
        {"path": "tests/test_performance_controls.py", "sha256": "e02a1983f87e92e183a783e99fa5fa695eb9f55b12579809f035975e4930db11"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "3edbd13d3947972bc98c90ef223c6785b3ebac2616dd2d797b26957d699ef566",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "12c67e374edf4bca431719c6a16c792f5b48e6e391cda986864b47348d2cf977"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "25de81ce2fb811c56b8ca4b0993060c08b07532b665f1161bcda44aa40167659"}
        ]
      },
      "reason": "Local category stepping and cross-platform path comparisons changed. Rechecked the registered tools, live browse directions and voice identity."
    },
    {
      "id": "INSTRUMENT-BROWSE-FLOW",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Verified the installed Windows package and the Linux suite with the real synth, including direct and native library browsing, all registered tools and the parameter sweep. Verified the complete workflow separately in the Ardour VST3 session.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/instrument-controls.md", "sha256": "215f00050019a782491f512da483042f411fb39d9e9c067151631af5b930cdb5"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "77f1a292d2fe2db2806104714518596f9f359feb1ec00709771c13f8cdaae53b"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "8e4101b4b7efbca3104ea06bf68c1e2e696db62e29b2558ce0ef6f3c6827a3da"},
        {"path": "PROJECT_BRIEF.md", "sha256": "d2eda313376c20f5e56ac433ec8895c53686f56811d300f5b2dd3e734dbcd657"},
        {"path": "README.md", "sha256": "829421a68a344c5ffca177fde6673b969252d0b5f99c2b808ba11643144982eb"},
        {"path": "docs/OSC.md", "sha256": "b1d7b8f2dd87bdbb6aa91b771cd46ca863166677875a3cbff150ad9e314dc17d"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "b77c771142b0a4ae0dc8abb5c959fc8a7ce8a92ed21b75f19823e5aea64fe149"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "8f69848829761616e171dbc862795d8dcfa5d9ee2023abe3221fda532f4fc4c8"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b1bdc6d81e40e8f57cf58168554b2947beb10635b5cd82a96480e796f8860b86"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "3303d8c588e128e672e0bde8ac00d6d29b0bad5dc0c75dadd207bb801ef8307c"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "1b1eb659876820df3804e78f24d39897acba48930be8392aebc2e2c8a50adc85"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "0e197e07b9e2c4ef589a0ce78143e767907b0456cd2d696a177bc54305734cc5"},
        {"path": "tests/test_osc_and_server.py", "sha256": "1f2ae91e1f07abd0693ded8d0de0b967caa9b297929008fe13c4a95bc9134835"},
        {"path": "tests/test_patches_config.py", "sha256": "d056efe370a2d206183049bbcb52663f7cc0d469241f88bb48fdfe79834d732b"},
        {"path": "tests/test_performance_controls.py", "sha256": "738c033ef67a311b4e3253fa85b7a7c0b009676b51fbe91c562373e698d2e7c6"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "3edbd13d3947972bc98c90ef223c6785b3ebac2616dd2d797b26957d699ef566",
      "red": null,
      "reason": "The 0.2.0 release-readiness work changed the bound sources, brief and package inputs. The checks were repeated and recorded as the RELEASE-020 receipts."
    },
    {
      "id": "INSTRUMENT-BROWSE-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "--no-sync",
        "python",
        "build/instrument-test/drill.py"
      ],
      "method": "The disposable fixed-ID mutation fails the independent voices check. Restoring the original source restores a pass.",
      "environment": {
        "platform": "windows",
        "tools": {
          "mcp": "1.30.0",
          "mypy": "2.4.1",
          "pytest": "9.2.0",
          "python": "3.12.14",
          "python-osc": "1.10.3",
          "ruff": "0.17.6"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/voice-id-drill.md", "sha256": "d5512f50237f88d62afdc2f00ff15c0501172f4814b2ad1f1619652105458dc3"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "77f1a292d2fe2db2806104714518596f9f359feb1ec00709771c13f8cdaae53b"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "8e4101b4b7efbca3104ea06bf68c1e2e696db62e29b2558ce0ef6f3c6827a3da"},
        {"path": "PROJECT_BRIEF.md", "sha256": "d2eda313376c20f5e56ac433ec8895c53686f56811d300f5b2dd3e734dbcd657"},
        {"path": "README.md", "sha256": "829421a68a344c5ffca177fde6673b969252d0b5f99c2b808ba11643144982eb"},
        {"path": "docs/OSC.md", "sha256": "b1d7b8f2dd87bdbb6aa91b771cd46ca863166677875a3cbff150ad9e314dc17d"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "cca21747c2c6ed199d3103406903612c9a9c38b9fcc1ab14a3d2a41d90ef4cae"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "b77c771142b0a4ae0dc8abb5c959fc8a7ce8a92ed21b75f19823e5aea64fe149"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "8f69848829761616e171dbc862795d8dcfa5d9ee2023abe3221fda532f4fc4c8"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b1bdc6d81e40e8f57cf58168554b2947beb10635b5cd82a96480e796f8860b86"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "3303d8c588e128e672e0bde8ac00d6d29b0bad5dc0c75dadd207bb801ef8307c"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "1b1eb659876820df3804e78f24d39897acba48930be8392aebc2e2c8a50adc85"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "1af6dd9c7142e771d640034cb4173711c0770426c6a8eee254ec699e0366d288"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "0e197e07b9e2c4ef589a0ce78143e767907b0456cd2d696a177bc54305734cc5"},
        {"path": "tests/test_osc_and_server.py", "sha256": "1f2ae91e1f07abd0693ded8d0de0b967caa9b297929008fe13c4a95bc9134835"},
        {"path": "tests/test_patches_config.py", "sha256": "d056efe370a2d206183049bbcb52663f7cc0d469241f88bb48fdfe79834d732b"},
        {"path": "tests/test_performance_controls.py", "sha256": "738c033ef67a311b4e3253fa85b7a7c0b009676b51fbe91c562373e698d2e7c6"},
        {"path": "uv.lock", "sha256": "746b55c6ad0d453e0ef7d6496e6f8790758d20cdb586d644e156fb468fec8363"}
      ],
      "scope_sha256": "3edbd13d3947972bc98c90ef223c6785b3ebac2616dd2d797b26957d699ef566",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "3303d8c588e128e672e0bde8ac00d6d29b0bad5dc0c75dadd207bb801ef8307c"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "3ba8f1780f5a47e1d52a26395706b7e9313c7811330b76819b0d4188f321b406"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "3303d8c588e128e672e0bde8ac00d6d29b0bad5dc0c75dadd207bb801ef8307c"}
        ]
      },
      "reason": "The 0.2.0 release-readiness work changed the bound sources, brief and package inputs. The checks were repeated and recorded as the RELEASE-020 receipts."
    },
    {
      "id": "REVIEW-R020",
      "acceptance": [
        "AC-M2",
        "AC-R020"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Reviewed the upstream 1.3.4 OSC specification, a live Init Saw parameter dump with its documented ranges, the recipe rules, reply-port ownership and client metadata against the request before changing code.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "4407966e36113d7add816169cfc3ffd3c7380221f6f1c1d2681b8f70f3e4d1fc"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "1b22c47f37f2155a709498961ee5014ed3efa761d9ad1358fdb62b88904a6994"},
        {"path": "pyproject.toml", "sha256": "160832b81961850226bfc6688d0443bb11aaa6cd6fc27d134a9ca09c965b5c45"},
        {"path": "uv.lock", "sha256": "edb5f2dcd213ce6e9bd921758881e645403dc1b4f8c0dd27e8496847e86be3f2"}
      ],
      "scope_sha256": "d6a9fde32ea88f8472ee8e8bfdff41ab5ac59a5f018be91ad4a2a3031c751c0f",
      "red": null,
      "reason": "PyPI publishing changed the package metadata, the release workflow, the README and the brief. The checks were repeated and recorded as the PYPI-021 receipts."
    },
    {
      "id": "RELEASE-020-FLOW",
      "acceptance": [
        "AC-M2",
        "AC-R020"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Ran the suite against the installed 0.2.0 wheel with a disposable Surge XT 1.3.4 CLI and real surgepy: 149 passed, 1 JACK-only test skipped. Every registered tool was called, 774 parameters were read, and thirteen recipe requests were confirmed step by step. Repeated the portable suite on Python 3.11, 3.13 and 3.14 and measured rendered audio for sixteen recipes.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-0.2.0.md", "sha256": "a31c3b5edacb109c2e43f2827e2eb786023aaaf34e429b97b2233fd82dde7755"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "2bb1567aa6220a6b19dbd76af1b96a25a9827dcf754173968949f3b822699fc2"},
        {"path": ".github/workflows/release.yml", "sha256": "74504e337c80e2a03d82e39eb074fc6833d78da120601f675e01f172c22acbac"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "4e4ff1983e9c6861fa23f1e8cbce14ee94cf60a02919f93ede82431ddf20f0d6"},
        {"path": "CONTRIBUTING.md", "sha256": "3b658a6812f30d595c8accf6738a5d52881554ae35738f7b9b9e09e762720a45"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "1b22c47f37f2155a709498961ee5014ed3efa761d9ad1358fdb62b88904a6994"},
        {"path": "README.md", "sha256": "df3aafbd1cb0efb8ed3eab8482a4e7b19cb0175706e731675b7460c996262dc1"},
        {"path": "SECURITY.md", "sha256": "7fed122a04af12e7660768aac32ff09d9e0c0d5b90975a1213b71f26e6132d69"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "0bbe1b23083ff3ed6037afb0679490b620b9527e92107b70eae25488f34b889f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "dde0f3ddc5e0a3fb6a9cb61629635101a6504fa44a53be5301fb54f23130a28f"},
        {"path": "examples/cursor_mcp.json", "sha256": "dde0f3ddc5e0a3fb6a9cb61629635101a6504fa44a53be5301fb54f23130a28f"},
        {"path": "examples/vscode_mcp.json", "sha256": "58359614a5d0d0185432365e15101158aa6d8bbda807c607c341cdd99a3db47e"},
        {"path": "pyproject.toml", "sha256": "160832b81961850226bfc6688d0443bb11aaa6cd6fc27d134a9ca09c965b5c45"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "25e82c0dcdf9a4aba7f4a4179b5712851b31a9de440728b590fa75501648d799"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "773862c15f31e8b9c14a4f0d7bfaaeb8db9d93685d9de6d575e5fac085af0609"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "4b48fea14f84b15294fc098269e549c2739e33f324b59074e77f0fc9419df26d"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "642e616203273df8b8825dd8358aedea386f419a533693b5e2fb18a2a18555a4"},
        {"path": "tests/test_docs.py", "sha256": "3aa556bb02205811a6e87c916b0798820cf5dbe1bd8e592b7b1ea9857e8efef6"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "2282a46aaf8f8015ca921ea6649a5b9af80845765f27da27fc30771620385e49"},
        {"path": "tests/test_osc_and_server.py", "sha256": "120051e721cb66b3ed3d961eafe899060ee8e75edb88988afa98e1f48fa46e7d"},
        {"path": "tests/test_patches_config.py", "sha256": "98985facacd6f740a85561d96642bea5b3b087e0c28450bc4bc8babdc9c41926"},
        {"path": "tests/test_performance_controls.py", "sha256": "8f687ad0541410bf9e3d95922eafb5748650086e91f756f68f75589ddc7d1a8c"},
        {"path": "uv.lock", "sha256": "edb5f2dcd213ce6e9bd921758881e645403dc1b4f8c0dd27e8496847e86be3f2"}
      ],
      "scope_sha256": "d6a9fde32ea88f8472ee8e8bfdff41ab5ac59a5f018be91ad4a2a3031c751c0f",
      "red": null,
      "reason": "PyPI publishing changed the package metadata, the release workflow, the README and the brief. The checks were repeated and recorded as the PYPI-021 receipts."
    },
    {
      "id": "RELEASE-020-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "A fixed note ID in a disposable source copy failed the independent-voices test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "a9f270ebd849eb1056f728f520a73602ada49880853c5a56dd3738a930443a20"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "2bb1567aa6220a6b19dbd76af1b96a25a9827dcf754173968949f3b822699fc2"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "4e4ff1983e9c6861fa23f1e8cbce14ee94cf60a02919f93ede82431ddf20f0d6"},
        {"path": "PROJECT_BRIEF.md", "sha256": "1b22c47f37f2155a709498961ee5014ed3efa761d9ad1358fdb62b88904a6994"},
        {"path": "README.md", "sha256": "df3aafbd1cb0efb8ed3eab8482a4e7b19cb0175706e731675b7460c996262dc1"},
        {"path": "docs/OSC.md", "sha256": "0bbe1b23083ff3ed6037afb0679490b620b9527e92107b70eae25488f34b889f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "160832b81961850226bfc6688d0443bb11aaa6cd6fc27d134a9ca09c965b5c45"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "25e82c0dcdf9a4aba7f4a4179b5712851b31a9de440728b590fa75501648d799"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "773862c15f31e8b9c14a4f0d7bfaaeb8db9d93685d9de6d575e5fac085af0609"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "4b48fea14f84b15294fc098269e549c2739e33f324b59074e77f0fc9419df26d"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "642e616203273df8b8825dd8358aedea386f419a533693b5e2fb18a2a18555a4"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "2282a46aaf8f8015ca921ea6649a5b9af80845765f27da27fc30771620385e49"},
        {"path": "tests/test_osc_and_server.py", "sha256": "120051e721cb66b3ed3d961eafe899060ee8e75edb88988afa98e1f48fa46e7d"},
        {"path": "tests/test_patches_config.py", "sha256": "98985facacd6f740a85561d96642bea5b3b087e0c28450bc4bc8babdc9c41926"},
        {"path": "tests/test_performance_controls.py", "sha256": "8f687ad0541410bf9e3d95922eafb5748650086e91f756f68f75589ddc7d1a8c"},
        {"path": "uv.lock", "sha256": "edb5f2dcd213ce6e9bd921758881e645403dc1b4f8c0dd27e8496847e86be3f2"}
      ],
      "scope_sha256": "47abd330bf5976c5fd4790cd45975aa35624932cacf476d38cf1bfe702398e7a",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "bf756114f54dd9ceac810629c576235fef05e33e7eef1877f50c7dd40d759b84"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"}
        ]
      },
      "reason": "PyPI publishing changed the package metadata, the release workflow, the README and the brief. The checks were repeated and recorded as the PYPI-021 receipts."
    },
    {
      "id": "RELEASE-020-RECIPE-DRILL",
      "acceptance": [
        "AC-R020"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Forcing one unison voice in a disposable source copy failed the audible-recipe test. The restored bytes passed. The same run drilled deferred validation and reply-port recovery.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "a9f270ebd849eb1056f728f520a73602ada49880853c5a56dd3738a930443a20"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "2bb1567aa6220a6b19dbd76af1b96a25a9827dcf754173968949f3b822699fc2"},
        {"path": ".github/workflows/release.yml", "sha256": "74504e337c80e2a03d82e39eb074fc6833d78da120601f675e01f172c22acbac"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "4e4ff1983e9c6861fa23f1e8cbce14ee94cf60a02919f93ede82431ddf20f0d6"},
        {"path": "CONTRIBUTING.md", "sha256": "3b658a6812f30d595c8accf6738a5d52881554ae35738f7b9b9e09e762720a45"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "1b22c47f37f2155a709498961ee5014ed3efa761d9ad1358fdb62b88904a6994"},
        {"path": "README.md", "sha256": "df3aafbd1cb0efb8ed3eab8482a4e7b19cb0175706e731675b7460c996262dc1"},
        {"path": "SECURITY.md", "sha256": "7fed122a04af12e7660768aac32ff09d9e0c0d5b90975a1213b71f26e6132d69"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "0bbe1b23083ff3ed6037afb0679490b620b9527e92107b70eae25488f34b889f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "dde0f3ddc5e0a3fb6a9cb61629635101a6504fa44a53be5301fb54f23130a28f"},
        {"path": "examples/cursor_mcp.json", "sha256": "dde0f3ddc5e0a3fb6a9cb61629635101a6504fa44a53be5301fb54f23130a28f"},
        {"path": "examples/vscode_mcp.json", "sha256": "58359614a5d0d0185432365e15101158aa6d8bbda807c607c341cdd99a3db47e"},
        {"path": "pyproject.toml", "sha256": "160832b81961850226bfc6688d0443bb11aaa6cd6fc27d134a9ca09c965b5c45"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "25e82c0dcdf9a4aba7f4a4179b5712851b31a9de440728b590fa75501648d799"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "773862c15f31e8b9c14a4f0d7bfaaeb8db9d93685d9de6d575e5fac085af0609"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "4b48fea14f84b15294fc098269e549c2739e33f324b59074e77f0fc9419df26d"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "642e616203273df8b8825dd8358aedea386f419a533693b5e2fb18a2a18555a4"},
        {"path": "tests/test_docs.py", "sha256": "3aa556bb02205811a6e87c916b0798820cf5dbe1bd8e592b7b1ea9857e8efef6"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "2282a46aaf8f8015ca921ea6649a5b9af80845765f27da27fc30771620385e49"},
        {"path": "tests/test_osc_and_server.py", "sha256": "120051e721cb66b3ed3d961eafe899060ee8e75edb88988afa98e1f48fa46e7d"},
        {"path": "tests/test_patches_config.py", "sha256": "98985facacd6f740a85561d96642bea5b3b087e0c28450bc4bc8babdc9c41926"},
        {"path": "tests/test_performance_controls.py", "sha256": "8f687ad0541410bf9e3d95922eafb5748650086e91f756f68f75589ddc7d1a8c"},
        {"path": "uv.lock", "sha256": "edb5f2dcd213ce6e9bd921758881e645403dc1b4f8c0dd27e8496847e86be3f2"}
      ],
      "scope_sha256": "d6a9fde32ea88f8472ee8e8bfdff41ab5ac59a5f018be91ad4a2a3031c751c0f",
      "red": {
        "mutation": "Leave every oscillator at one unison voice, as the earlier recipes did.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "observed_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "before": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "bebf3a5c7dabd3abf5359e64eabbebe7c77a538e0878a748459465f5a62df412"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"}
        ]
      },
      "reason": "PyPI publishing changed the package metadata, the release workflow, the README and the brief. The checks were repeated and recorded as the PYPI-021 receipts."
    },
    {
      "id": "REVIEW-PYPI",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Reviewed how the README renders outside the repository, what the publishing job may upload, the permissions it needs and how a release can be published once or retried, before changing the workflow and package metadata.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "e7c151110410d474abe27d9e6c6f6640dd99a04dbcd915fb5a1ce987440ea777"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "891de28679454dd76c019127d232c2b24cc8b3e474ffa4c851ab2523e6dc83ec"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "1910ec0d8f68ea6b22f917dc872ae6b83241f719934fca159f85df0e2bb3762d",
      "red": null,
      "reason": "Sharing the reply port changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the SHARE-021 receipts."
    },
    {
      "id": "PYPI-021-FLOW",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Ran the suite against the installed 0.2.1 wheel with a disposable Surge XT 1.3.4 CLI and real surgepy. Observed the publishing job upload the 0.2.0 release files to PyPI, compared their hashes with the GitHub Release, and ran the package through uvx, uv tool install and pip from PyPI.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/pypi-publishing.md", "sha256": "1d003bdc0bbeddee74e756afb1af43e13848550be6c5baccdcec502b001bef08"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "3ae226b0323d12cd7fa930bb662aabe87ce6a8f3846b3182a29359c5ab064779"},
        {"path": ".github/workflows/release.yml", "sha256": "f9d0f30abed62c40e9d63589d1dd131e56347380c5bd29c58e309fc992aaed4e"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "6b848a59fb2912259af0c2e06755b8417c06396353458082e626b070618e1382"},
        {"path": "CONTRIBUTING.md", "sha256": "b2bbe6f49c066a2d418d50be9b761e774bad02b7d9f1867623cec54f0f0bb53b"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "891de28679454dd76c019127d232c2b24cc8b3e474ffa4c851ab2523e6dc83ec"},
        {"path": "README.md", "sha256": "a2a324f8090293c38c558f7c5b27a48fa1850f76f65deb9db8bc0849cfb0e1a9"},
        {"path": "SECURITY.md", "sha256": "7fed122a04af12e7660768aac32ff09d9e0c0d5b90975a1213b71f26e6132d69"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "0bbe1b23083ff3ed6037afb0679490b620b9527e92107b70eae25488f34b889f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "25e82c0dcdf9a4aba7f4a4179b5712851b31a9de440728b590fa75501648d799"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "773862c15f31e8b9c14a4f0d7bfaaeb8db9d93685d9de6d575e5fac085af0609"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "4b48fea14f84b15294fc098269e549c2739e33f324b59074e77f0fc9419df26d"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "642e616203273df8b8825dd8358aedea386f419a533693b5e2fb18a2a18555a4"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "2282a46aaf8f8015ca921ea6649a5b9af80845765f27da27fc30771620385e49"},
        {"path": "tests/test_osc_and_server.py", "sha256": "120051e721cb66b3ed3d961eafe899060ee8e75edb88988afa98e1f48fa46e7d"},
        {"path": "tests/test_patches_config.py", "sha256": "98985facacd6f740a85561d96642bea5b3b087e0c28450bc4bc8babdc9c41926"},
        {"path": "tests/test_performance_controls.py", "sha256": "8f687ad0541410bf9e3d95922eafb5748650086e91f756f68f75589ddc7d1a8c"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "1910ec0d8f68ea6b22f917dc872ae6b83241f719934fca159f85df0e2bb3762d",
      "red": null,
      "reason": "Sharing the reply port changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the SHARE-021 receipts."
    },
    {
      "id": "PYPI-021-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "A fixed note ID in a disposable source copy failed the independent-voices test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "66e40a2a8ffd294b2c814c6a46972b26fddf75ac2aaf51c24326d9dd2edc720d"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "3ae226b0323d12cd7fa930bb662aabe87ce6a8f3846b3182a29359c5ab064779"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "6b848a59fb2912259af0c2e06755b8417c06396353458082e626b070618e1382"},
        {"path": "PROJECT_BRIEF.md", "sha256": "891de28679454dd76c019127d232c2b24cc8b3e474ffa4c851ab2523e6dc83ec"},
        {"path": "README.md", "sha256": "a2a324f8090293c38c558f7c5b27a48fa1850f76f65deb9db8bc0849cfb0e1a9"},
        {"path": "docs/OSC.md", "sha256": "0bbe1b23083ff3ed6037afb0679490b620b9527e92107b70eae25488f34b889f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "25e82c0dcdf9a4aba7f4a4179b5712851b31a9de440728b590fa75501648d799"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "773862c15f31e8b9c14a4f0d7bfaaeb8db9d93685d9de6d575e5fac085af0609"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "4b48fea14f84b15294fc098269e549c2739e33f324b59074e77f0fc9419df26d"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "642e616203273df8b8825dd8358aedea386f419a533693b5e2fb18a2a18555a4"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "2282a46aaf8f8015ca921ea6649a5b9af80845765f27da27fc30771620385e49"},
        {"path": "tests/test_osc_and_server.py", "sha256": "120051e721cb66b3ed3d961eafe899060ee8e75edb88988afa98e1f48fa46e7d"},
        {"path": "tests/test_patches_config.py", "sha256": "98985facacd6f740a85561d96642bea5b3b087e0c28450bc4bc8babdc9c41926"},
        {"path": "tests/test_performance_controls.py", "sha256": "8f687ad0541410bf9e3d95922eafb5748650086e91f756f68f75589ddc7d1a8c"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "ca4d6f112c3873c6813daca9ee046caa1e2e366156f1bdcbc25c32aa6aee42a7",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "bf756114f54dd9ceac810629c576235fef05e33e7eef1877f50c7dd40d759b84"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"}
        ]
      },
      "reason": "Sharing the reply port changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the SHARE-021 receipts."
    },
    {
      "id": "PYPI-021-RECIPE-DRILL",
      "acceptance": [
        "AC-R020"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Forcing one unison voice in a disposable source copy failed the audible-recipe test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "66e40a2a8ffd294b2c814c6a46972b26fddf75ac2aaf51c24326d9dd2edc720d"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "3ae226b0323d12cd7fa930bb662aabe87ce6a8f3846b3182a29359c5ab064779"},
        {"path": ".github/workflows/release.yml", "sha256": "f9d0f30abed62c40e9d63589d1dd131e56347380c5bd29c58e309fc992aaed4e"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "6b848a59fb2912259af0c2e06755b8417c06396353458082e626b070618e1382"},
        {"path": "CONTRIBUTING.md", "sha256": "b2bbe6f49c066a2d418d50be9b761e774bad02b7d9f1867623cec54f0f0bb53b"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "891de28679454dd76c019127d232c2b24cc8b3e474ffa4c851ab2523e6dc83ec"},
        {"path": "README.md", "sha256": "a2a324f8090293c38c558f7c5b27a48fa1850f76f65deb9db8bc0849cfb0e1a9"},
        {"path": "SECURITY.md", "sha256": "7fed122a04af12e7660768aac32ff09d9e0c0d5b90975a1213b71f26e6132d69"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "0bbe1b23083ff3ed6037afb0679490b620b9527e92107b70eae25488f34b889f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "25e82c0dcdf9a4aba7f4a4179b5712851b31a9de440728b590fa75501648d799"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "773862c15f31e8b9c14a4f0d7bfaaeb8db9d93685d9de6d575e5fac085af0609"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "4b48fea14f84b15294fc098269e549c2739e33f324b59074e77f0fc9419df26d"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "642e616203273df8b8825dd8358aedea386f419a533693b5e2fb18a2a18555a4"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "2282a46aaf8f8015ca921ea6649a5b9af80845765f27da27fc30771620385e49"},
        {"path": "tests/test_osc_and_server.py", "sha256": "120051e721cb66b3ed3d961eafe899060ee8e75edb88988afa98e1f48fa46e7d"},
        {"path": "tests/test_patches_config.py", "sha256": "98985facacd6f740a85561d96642bea5b3b087e0c28450bc4bc8babdc9c41926"},
        {"path": "tests/test_performance_controls.py", "sha256": "8f687ad0541410bf9e3d95922eafb5748650086e91f756f68f75589ddc7d1a8c"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "1910ec0d8f68ea6b22f917dc872ae6b83241f719934fca159f85df0e2bb3762d",
      "red": {
        "mutation": "Leave every oscillator at one unison voice, as the earlier recipes did.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "observed_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "before": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "bebf3a5c7dabd3abf5359e64eabbebe7c77a538e0878a748459465f5a62df412"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"}
        ]
      },
      "reason": "Sharing the reply port changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the SHARE-021 receipts."
    },
    {
      "id": "PYPI-021-DESCRIPTION-DRILL",
      "acceptance": [
        "AC-PYPI"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Removing the Markdown link rewrite in a disposable copy, rebuilding the wheel and importing that build failed the package-description test. The restored build passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "66e40a2a8ffd294b2c814c6a46972b26fddf75ac2aaf51c24326d9dd2edc720d"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "3ae226b0323d12cd7fa930bb662aabe87ce6a8f3846b3182a29359c5ab064779"},
        {"path": ".github/workflows/release.yml", "sha256": "f9d0f30abed62c40e9d63589d1dd131e56347380c5bd29c58e309fc992aaed4e"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "6b848a59fb2912259af0c2e06755b8417c06396353458082e626b070618e1382"},
        {"path": "CONTRIBUTING.md", "sha256": "b2bbe6f49c066a2d418d50be9b761e774bad02b7d9f1867623cec54f0f0bb53b"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "891de28679454dd76c019127d232c2b24cc8b3e474ffa4c851ab2523e6dc83ec"},
        {"path": "README.md", "sha256": "a2a324f8090293c38c558f7c5b27a48fa1850f76f65deb9db8bc0849cfb0e1a9"},
        {"path": "SECURITY.md", "sha256": "7fed122a04af12e7660768aac32ff09d9e0c0d5b90975a1213b71f26e6132d69"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "0bbe1b23083ff3ed6037afb0679490b620b9527e92107b70eae25488f34b889f"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "25e82c0dcdf9a4aba7f4a4179b5712851b31a9de440728b590fa75501648d799"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "773862c15f31e8b9c14a4f0d7bfaaeb8db9d93685d9de6d575e5fac085af0609"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "e12c4febce75aa485ee8c8d84f543bf46af423f855a0e5b87db3864679e30846"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "9638537c27beec006141c22743348284e3e3c0872c9798737b2c878a18837829"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "4b48fea14f84b15294fc098269e549c2739e33f324b59074e77f0fc9419df26d"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "642e616203273df8b8825dd8358aedea386f419a533693b5e2fb18a2a18555a4"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "2282a46aaf8f8015ca921ea6649a5b9af80845765f27da27fc30771620385e49"},
        {"path": "tests/test_osc_and_server.py", "sha256": "120051e721cb66b3ed3d961eafe899060ee8e75edb88988afa98e1f48fa46e7d"},
        {"path": "tests/test_patches_config.py", "sha256": "98985facacd6f740a85561d96642bea5b3b087e0c28450bc4bc8babdc9c41926"},
        {"path": "tests/test_performance_controls.py", "sha256": "8f687ad0541410bf9e3d95922eafb5748650086e91f756f68f75589ddc7d1a8c"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "1910ec0d8f68ea6b22f917dc872ae6b83241f719934fca159f85df0e2bb3762d",
      "red": {
        "mutation": "Stop rewriting relative Markdown links in the package description.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert not re.findall(",
        "observed_diagnostic": "assert not re.findall(",
        "before": [
          {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"}
        ],
        "mutated": [
          {"path": "pyproject.toml", "sha256": "607272a2222200e804802934cebf20b73f36491beda12b4c00ab060d615cdf2c"}
        ],
        "after": [
          {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"}
        ]
      },
      "reason": "Sharing the reply port changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the SHARE-021 receipts."
    },
    {
      "id": "REVIEW-SHARE",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020",
        "AC-SHARE"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Reviewed the two problems that had only been written down, a reply port one server could own and a synth fixture that exited at random, their causes, the failure behavior of a shared port and what the change feed must then report, before changing the OSC client and the test fixture.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "d0a216c10eed0a7fa427fe4564fa75530d1be1a5b36f013c40d300fecf9f2d6c"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": null,
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022 receipts."
    },
    {
      "id": "SHARE-021-FLOW",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020",
        "AC-SHARE"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Ran the suite against the installed 0.2.1 wheel with real surgepy and a Surge XT 1.3.4 player built with the upstream note fix, repeated the synth tests five times, stressed the released and the fixed player with the same note traffic, and killed the process that owned the reply port while three guest processes queried the synth.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-0.2.1.md", "sha256": "a01caf6b0e0b1f6ce5accc5e53e82d46e7b8eb26f69ce3850a6db183fa7706c8"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/codeql.yml", "sha256": "0839d287427599c274c186e34474f3a772f7d8be512ee4153e456542a4941143"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "21cdf2b9c85d26bd9f94284321833309ec72bbabfcc6e2c66ab14c64c9a98ea4"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "01b4ad061a978ec984991661abf7d2199a8b40a3c0f5e1851f37a5aa122f5471"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "c108ff807fe52a8509588054df33abe9bfe0bdb1050fa9722cb69c49f61f633c"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "96947349456618eb0e17ea11b15fc5207bce5ad69e8da1dd2276e655bcd0c656"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/build-surge-xt-cli.sh", "sha256": "153088fc7e0dd3730617da8210a44ce45dea65c0fb8da4c3720f0da65dc8cd9f"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "fbb3963b8ea00adb29b2f81084e35ca4c3ea7cffd627a86f05a21faa5cc1a80e"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "02a2c970c716aed5f11d90c3bf49d453dc6e842b2217822be550f25354ef563e"},
        {"path": "tests/test_osc_and_server.py", "sha256": "84eb220f6c96a54a850cf642effc7063af70b1c0203a693c4238fbe84cebd3db"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": null,
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022 receipts."
    },
    {
      "id": "SHARE-021-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "A fixed note ID in a disposable source copy failed the independent-voices test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "aa852769f5ad4a1863f36a9161b8d6620b6252cf117b3a5aee3094ea8884a612"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "21cdf2b9c85d26bd9f94284321833309ec72bbabfcc6e2c66ab14c64c9a98ea4"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "docs/OSC.md", "sha256": "01b4ad061a978ec984991661abf7d2199a8b40a3c0f5e1851f37a5aa122f5471"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "c108ff807fe52a8509588054df33abe9bfe0bdb1050fa9722cb69c49f61f633c"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "96947349456618eb0e17ea11b15fc5207bce5ad69e8da1dd2276e655bcd0c656"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "fbb3963b8ea00adb29b2f81084e35ca4c3ea7cffd627a86f05a21faa5cc1a80e"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "02a2c970c716aed5f11d90c3bf49d453dc6e842b2217822be550f25354ef563e"},
        {"path": "tests/test_osc_and_server.py", "sha256": "84eb220f6c96a54a850cf642effc7063af70b1c0203a693c4238fbe84cebd3db"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "91a1fb8051c0eacc1f345878e125656035abda2e3c9758d045d351bb63ae8058",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "96947349456618eb0e17ea11b15fc5207bce5ad69e8da1dd2276e655bcd0c656"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "0a82ae3b7d00c201ce0cfd1b432a2c9a95d1a1ba5c360aa488b17a258ccef0d0"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "96947349456618eb0e17ea11b15fc5207bce5ad69e8da1dd2276e655bcd0c656"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022 receipts."
    },
    {
      "id": "SHARE-021-RECIPE-DRILL",
      "acceptance": [
        "AC-R020"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Forcing one unison voice in a disposable source copy failed the audible-recipe test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "aa852769f5ad4a1863f36a9161b8d6620b6252cf117b3a5aee3094ea8884a612"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "21cdf2b9c85d26bd9f94284321833309ec72bbabfcc6e2c66ab14c64c9a98ea4"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "01b4ad061a978ec984991661abf7d2199a8b40a3c0f5e1851f37a5aa122f5471"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "c108ff807fe52a8509588054df33abe9bfe0bdb1050fa9722cb69c49f61f633c"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "96947349456618eb0e17ea11b15fc5207bce5ad69e8da1dd2276e655bcd0c656"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "fbb3963b8ea00adb29b2f81084e35ca4c3ea7cffd627a86f05a21faa5cc1a80e"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "02a2c970c716aed5f11d90c3bf49d453dc6e842b2217822be550f25354ef563e"},
        {"path": "tests/test_osc_and_server.py", "sha256": "84eb220f6c96a54a850cf642effc7063af70b1c0203a693c4238fbe84cebd3db"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "b59f9aef0b5d5146737670d0f32ad8a88ba1618efc80e551c645416235bc2d10",
      "red": {
        "mutation": "Leave every oscillator at one unison voice, as the earlier recipes did.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "observed_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "before": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "4c6943336ca89eddc81b270d997a0e2306da3eaa9e68ec9a43e05b43a70e2a90"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022 receipts."
    },
    {
      "id": "SHARE-021-DESCRIPTION-DRILL",
      "acceptance": [
        "AC-PYPI"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Removing the Markdown link rewrite in a disposable copy, rebuilding the wheel and importing that build failed the package-description test. The restored build passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "aa852769f5ad4a1863f36a9161b8d6620b6252cf117b3a5aee3094ea8884a612"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "21cdf2b9c85d26bd9f94284321833309ec72bbabfcc6e2c66ab14c64c9a98ea4"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "01b4ad061a978ec984991661abf7d2199a8b40a3c0f5e1851f37a5aa122f5471"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "c108ff807fe52a8509588054df33abe9bfe0bdb1050fa9722cb69c49f61f633c"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "96947349456618eb0e17ea11b15fc5207bce5ad69e8da1dd2276e655bcd0c656"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "fbb3963b8ea00adb29b2f81084e35ca4c3ea7cffd627a86f05a21faa5cc1a80e"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "02a2c970c716aed5f11d90c3bf49d453dc6e842b2217822be550f25354ef563e"},
        {"path": "tests/test_osc_and_server.py", "sha256": "84eb220f6c96a54a850cf642effc7063af70b1c0203a693c4238fbe84cebd3db"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "b59f9aef0b5d5146737670d0f32ad8a88ba1618efc80e551c645416235bc2d10",
      "red": {
        "mutation": "Stop rewriting relative Markdown links in the package description.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert not re.findall(",
        "observed_diagnostic": "assert not re.findall(",
        "before": [
          {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"}
        ],
        "mutated": [
          {"path": "pyproject.toml", "sha256": "607272a2222200e804802934cebf20b73f36491beda12b4c00ab060d615cdf2c"}
        ],
        "after": [
          {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022 receipts."
    },
    {
      "id": "SHARE-021-SHARING-DRILL",
      "acceptance": [
        "AC-SHARE"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Stopping the owner from copying replies in a disposable source copy failed the shared-port test at a guest's first read. The restored bytes passed. The same run drilled takeover, the local-only rule, the other-synth refusal, the silent owner, the repeat filter, dump readback, the IPv4 check and the closed-port reset.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "aa852769f5ad4a1863f36a9161b8d6620b6252cf117b3a5aee3094ea8884a612"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/codeql.yml", "sha256": "0839d287427599c274c186e34474f3a772f7d8be512ee4153e456542a4941143"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "21cdf2b9c85d26bd9f94284321833309ec72bbabfcc6e2c66ab14c64c9a98ea4"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "01b4ad061a978ec984991661abf7d2199a8b40a3c0f5e1851f37a5aa122f5471"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d13ed8a74a182c2e4b377dd6d14e581fdaea8678ed7036cea2fbee6938cec0f9"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "212177dac28c93f22ff9849c57c61430cf883fd044c07b5d73c3ff9fbee37fb2"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "c108ff807fe52a8509588054df33abe9bfe0bdb1050fa9722cb69c49f61f633c"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "96947349456618eb0e17ea11b15fc5207bce5ad69e8da1dd2276e655bcd0c656"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/build-surge-xt-cli.sh", "sha256": "153088fc7e0dd3730617da8210a44ce45dea65c0fb8da4c3720f0da65dc8cd9f"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "fbb3963b8ea00adb29b2f81084e35ca4c3ea7cffd627a86f05a21faa5cc1a80e"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "02a2c970c716aed5f11d90c3bf49d453dc6e842b2217822be550f25354ef563e"},
        {"path": "tests/test_osc_and_server.py", "sha256": "84eb220f6c96a54a850cf642effc7063af70b1c0203a693c4238fbe84cebd3db"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "e3e4c2a0131feb10e1c53eac1e280e4e1ee7a60e44eca96ee87d4238074578a2"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": {
        "mutation": "Stop copying Surge XT's replies to the servers that share the reply port.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert osc.ping().first_string() == \"Factory/Test Patch\"",
        "observed_diagnostic": "assert osc.ping().first_string() == \"Factory/Test Patch\"",
        "before": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "c108ff807fe52a8509588054df33abe9bfe0bdb1050fa9722cb69c49f61f633c"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "fd443b53bae455f355df1100d71d351d0df34854529dab18ab9c7d1a26d817eb"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "c108ff807fe52a8509588054df33abe9bfe0bdb1050fa9722cb69c49f61f633c"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022 receipts."
    },
    {
      "id": "REVIEW-R022",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020",
        "AC-SHARE"
      ],
      "kind": "readiness",
      "status": "stale",
      "command": [],
      "method": "Reviewed the main-branch CI failure of the shared-port test on macOS and the two CodeQL notes on main: the cause of the lost reply during a handover, how a read must behave while the port changes hands, and what reply_port_mode must report, before changing the OSC client.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "712792eb5a87a0a1e2766f8e223642acec8cee8ef6eefcecf909e449bdffed84"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": null,
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022B receipts."
    },
    {
      "id": "R022-FLOW",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020",
        "AC-SHARE"
      ],
      "kind": "behavior",
      "status": "stale",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Ran the suite against the installed 0.2.2 wheel with real surgepy and the fixed Surge XT 1.3.4 player, repeated the shared-port tests forty times, and killed the process that owned the reply port while three guest processes queried the synth.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-0.2.2.md", "sha256": "09dbe69bdc0929df84a9bc90a88b42a2178476b98dddb606eb9eff2341cdba5d"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/codeql.yml", "sha256": "0839d287427599c274c186e34474f3a772f7d8be512ee4153e456542a4941143"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "75554f455c30287be9492c8c8653d54fb528aeb86d2a34a6ad6a41ba881d6b33"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "1fb11304e88a692ab7d58ac8041b3ecb4b24871c5c0f2c6a3c8494f91460eaae"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "84ee2e6063a4b6d9ba50c526ec5b785bda82077d91f5a40ff2da14b325c68f00"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/build-surge-xt-cli.sh", "sha256": "153088fc7e0dd3730617da8210a44ce45dea65c0fb8da4c3720f0da65dc8cd9f"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "b780dd1b97488da25758e634c3506e3231433fe7daf4d5f05a6581db9173bcd0"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": null,
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022B receipts."
    },
    {
      "id": "R022-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "A fixed note ID in a disposable source copy failed the independent-voices test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "ec151e396b1cbf04a66d6da01e83687ecb965d1d672c8c219e892305945566af"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "75554f455c30287be9492c8c8653d54fb528aeb86d2a34a6ad6a41ba881d6b33"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "docs/OSC.md", "sha256": "1fb11304e88a692ab7d58ac8041b3ecb4b24871c5c0f2c6a3c8494f91460eaae"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "84ee2e6063a4b6d9ba50c526ec5b785bda82077d91f5a40ff2da14b325c68f00"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "b780dd1b97488da25758e634c3506e3231433fe7daf4d5f05a6581db9173bcd0"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "91a1fb8051c0eacc1f345878e125656035abda2e3c9758d045d351bb63ae8058",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "a8439436cb1a7ab44e82d6b19ccf9b3c628c07772f65e8d508b6e12ebd0ee65d"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022B receipts."
    },
    {
      "id": "R022-RECIPE-DRILL",
      "acceptance": [
        "AC-R020"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Forcing one unison voice in a disposable source copy failed the audible-recipe test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "ec151e396b1cbf04a66d6da01e83687ecb965d1d672c8c219e892305945566af"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "75554f455c30287be9492c8c8653d54fb528aeb86d2a34a6ad6a41ba881d6b33"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "1fb11304e88a692ab7d58ac8041b3ecb4b24871c5c0f2c6a3c8494f91460eaae"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "84ee2e6063a4b6d9ba50c526ec5b785bda82077d91f5a40ff2da14b325c68f00"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "b780dd1b97488da25758e634c3506e3231433fe7daf4d5f05a6581db9173bcd0"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "b59f9aef0b5d5146737670d0f32ad8a88ba1618efc80e551c645416235bc2d10",
      "red": {
        "mutation": "Leave every oscillator at one unison voice, as the earlier recipes did.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "observed_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "before": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "4c6943336ca89eddc81b270d997a0e2306da3eaa9e68ec9a43e05b43a70e2a90"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022B receipts."
    },
    {
      "id": "R022-DESCRIPTION-DRILL",
      "acceptance": [
        "AC-PYPI"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Removing the Markdown link rewrite in a disposable copy, rebuilding the wheel and importing that build failed the package-description test. The restored build passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "ec151e396b1cbf04a66d6da01e83687ecb965d1d672c8c219e892305945566af"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "75554f455c30287be9492c8c8653d54fb528aeb86d2a34a6ad6a41ba881d6b33"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "1fb11304e88a692ab7d58ac8041b3ecb4b24871c5c0f2c6a3c8494f91460eaae"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "84ee2e6063a4b6d9ba50c526ec5b785bda82077d91f5a40ff2da14b325c68f00"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "b780dd1b97488da25758e634c3506e3231433fe7daf4d5f05a6581db9173bcd0"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "b59f9aef0b5d5146737670d0f32ad8a88ba1618efc80e551c645416235bc2d10",
      "red": {
        "mutation": "Stop rewriting relative Markdown links in the package description.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert not re.findall(",
        "observed_diagnostic": "assert not re.findall(",
        "before": [
          {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"}
        ],
        "mutated": [
          {"path": "pyproject.toml", "sha256": "be2df173078fb918332f579d4909f089d9f8cbcc27a9eb0b0a7d4654d3899562"}
        ],
        "after": [
          {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022B receipts."
    },
    {
      "id": "R022-SHARING-DRILL",
      "acceptance": [
        "AC-SHARE"
      ],
      "kind": "red",
      "status": "stale",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Stopping the owner from copying replies in a disposable source copy failed the shared-port test at a guest's first read. The restored bytes passed. The same run drilled takeover, the local-only rule, the other-synth refusal, the silent owner, the repeat filter, dump readback, the IPv4 check and the closed-port reset.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "ec151e396b1cbf04a66d6da01e83687ecb965d1d672c8c219e892305945566af"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/codeql.yml", "sha256": "0839d287427599c274c186e34474f3a772f7d8be512ee4153e456542a4941143"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "75554f455c30287be9492c8c8653d54fb528aeb86d2a34a6ad6a41ba881d6b33"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "1fb11304e88a692ab7d58ac8041b3ecb4b24871c5c0f2c6a3c8494f91460eaae"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "84ee2e6063a4b6d9ba50c526ec5b785bda82077d91f5a40ff2da14b325c68f00"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/build-surge-xt-cli.sh", "sha256": "153088fc7e0dd3730617da8210a44ce45dea65c0fb8da4c3720f0da65dc8cd9f"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "b780dd1b97488da25758e634c3506e3231433fe7daf4d5f05a6581db9173bcd0"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": {
        "mutation": "Stop copying Surge XT's replies to the servers that share the reply port.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert osc.ping().first_string() == \"Factory/Test Patch\"",
        "observed_diagnostic": "assert osc.ping().first_string() == \"Factory/Test Patch\"",
        "before": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "84ee2e6063a4b6d9ba50c526ec5b785bda82077d91f5a40ff2da14b325c68f00"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "dad5964d89ba0add8a2091b63ce1dc915d0ca7dabdb403f61afffdb60bf2ed75"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "84ee2e6063a4b6d9ba50c526ec5b785bda82077d91f5a40ff2da14b325c68f00"}
        ]
      },
      "reason": "The 0.2.2 handover fix changed the OSC client, the status tool, the tests, the CI workflow and the documents. The checks were repeated and recorded as the R022B receipts."
    },
    {
      "id": "REVIEW-R022B",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020",
        "AC-SHARE"
      ],
      "kind": "readiness",
      "status": "pass",
      "command": [],
      "method": "Reviewed the main-branch CI failure of the shared-port test on macOS and the two CodeQL notes on main: the cause of the lost reply during a handover, how a read must behave while the port changes hands, and what reply_port_mode must report, before changing the OSC client.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": null,
      "artifact": {"path": "docs/verification/readiness.md", "sha256": "76ec1519288d3fa60df15ed444f0b5cd4c9324294b5fc07dcddb4420acde7e58"},
      "inputs": [
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": null,
      "reason": null
    },
    {
      "id": "R022B-FLOW",
      "acceptance": [
        "AC-M2",
        "AC-PYPI",
        "AC-R020",
        "AC-SHARE"
      ],
      "kind": "behavior",
      "status": "pass",
      "command": [
        "uv",
        "run",
        "pytest",
        "--tb=short"
      ],
      "method": "Ran the suite against the installed 0.2.2 wheel with real surgepy and the fixed Surge XT 1.3.4 player, repeated the shared-port tests on Windows and on Linux pinned to one core, before and after the fix, and killed the process that owned the reply port while three guest processes queried the synth.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-0.2.2.md", "sha256": "8fd9ef3105b576ce8b9bb1c3bb21e1ba68c45f69449961d767682af832a7aa51"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/codeql.yml", "sha256": "0839d287427599c274c186e34474f3a772f7d8be512ee4153e456542a4941143"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "e80aae0fd4184473d54c90473c1a5b81d531c2194aa67d092882eba6af37fed2"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "2d5980eac82e1cf2913ff081533cfc4e9188f849a47842e9f5ab2bace33fdb6a"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/build-surge-xt-cli.sh", "sha256": "153088fc7e0dd3730617da8210a44ce45dea65c0fb8da4c3720f0da65dc8cd9f"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "5993819225313d8948aa83929080057108f95af2106c0937c098c51504f220c2"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": null,
      "reason": null
    },
    {
      "id": "R022B-VOICE-DRILL",
      "acceptance": [
        "AC-M2"
      ],
      "kind": "red",
      "status": "pass",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "A fixed note ID in a disposable source copy failed the independent-voices test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "e92923e555171054f5dda1e23274b7c2511547b05dee08e5753c93b70ed0c3d2"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "e80aae0fd4184473d54c90473c1a5b81d531c2194aa67d092882eba6af37fed2"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "docs/OSC.md", "sha256": "2d5980eac82e1cf2913ff081533cfc4e9188f849a47842e9f5ab2bace33fdb6a"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "5993819225313d8948aa83929080057108f95af2106c0937c098c51504f220c2"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "91a1fb8051c0eacc1f345878e125656035abda2e3c9758d045d351bb63ae8058",
      "red": {
        "mutation": "Send the per-note expression to a fixed note ID.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "observed_diagnostic": "assert (f\"/ne/{parameter}\", (901.0, value)) in synth.packets",
        "before": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "a8439436cb1a7ab44e82d6b19ccf9b3c628c07772f65e8d508b6e12ebd0ee65d"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"}
        ]
      },
      "reason": null
    },
    {
      "id": "R022B-RECIPE-DRILL",
      "acceptance": [
        "AC-R020"
      ],
      "kind": "red",
      "status": "pass",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Forcing one unison voice in a disposable source copy failed the audible-recipe test. The restored bytes passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "e92923e555171054f5dda1e23274b7c2511547b05dee08e5753c93b70ed0c3d2"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "e80aae0fd4184473d54c90473c1a5b81d531c2194aa67d092882eba6af37fed2"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "2d5980eac82e1cf2913ff081533cfc4e9188f849a47842e9f5ab2bace33fdb6a"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "5993819225313d8948aa83929080057108f95af2106c0937c098c51504f220c2"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "b59f9aef0b5d5146737670d0f32ad8a88ba1618efc80e551c645416235bc2d10",
      "red": {
        "mutation": "Leave every oscillator at one unison voice, as the earlier recipes did.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "observed_diagnostic": "assert _value(pad, \"osc/1/param7\") >= 2",
        "before": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "4c6943336ca89eddc81b270d997a0e2306da3eaa9e68ec9a43e05b43a70e2a90"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"}
        ]
      },
      "reason": null
    },
    {
      "id": "R022B-DESCRIPTION-DRILL",
      "acceptance": [
        "AC-PYPI"
      ],
      "kind": "red",
      "status": "pass",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Removing the Markdown link rewrite in a disposable copy, rebuilding the wheel and importing that build failed the package-description test. The restored build passed.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "e92923e555171054f5dda1e23274b7c2511547b05dee08e5753c93b70ed0c3d2"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "e80aae0fd4184473d54c90473c1a5b81d531c2194aa67d092882eba6af37fed2"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "2d5980eac82e1cf2913ff081533cfc4e9188f849a47842e9f5ab2bace33fdb6a"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "5993819225313d8948aa83929080057108f95af2106c0937c098c51504f220c2"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "b59f9aef0b5d5146737670d0f32ad8a88ba1618efc80e551c645416235bc2d10",
      "red": {
        "mutation": "Stop rewriting relative Markdown links in the package description.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert not re.findall(",
        "observed_diagnostic": "assert not re.findall(",
        "before": [
          {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"}
        ],
        "mutated": [
          {"path": "pyproject.toml", "sha256": "be2df173078fb918332f579d4909f089d9f8cbcc27a9eb0b0a7d4654d3899562"}
        ],
        "after": [
          {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"}
        ]
      },
      "reason": null
    },
    {
      "id": "R022B-SHARING-DRILL",
      "acceptance": [
        "AC-SHARE"
      ],
      "kind": "red",
      "status": "pass",
      "command": [
        "build/venv-release/Scripts/python.exe",
        "build/release-test/drills.py"
      ],
      "method": "Stopping the owner from copying replies in a disposable source copy failed the shared-port test at a guest's first read. The restored bytes passed. The same run drilled takeover, the local-only rule, the other-synth refusal, the silent owner, the repeat filter, dump readback, the IPv4 check and the closed-port reset.",
      "environment": {
        "platform": "windows",
        "tools": {
          "pytest": "9.2.0",
          "ruff": "0.17.6",
          "mypy": "2.4.1",
          "python-osc": "1.10.3",
          "mcp": "1.30.0",
          "python": "3.12.14"
        }
      },
      "exit_code": 0,
      "artifact": {"path": "docs/verification/release-drills.md", "sha256": "e92923e555171054f5dda1e23274b7c2511547b05dee08e5753c93b70ed0c3d2"},
      "inputs": [
        {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
        {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
        {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
        {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
        {"path": ".github/workflows/codeql.yml", "sha256": "0839d287427599c274c186e34474f3a772f7d8be512ee4153e456542a4941143"},
        {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
        {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
        {"path": "CHANGELOG.md", "sha256": "e80aae0fd4184473d54c90473c1a5b81d531c2194aa67d092882eba6af37fed2"},
        {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
        {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
        {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
        {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
        {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
        {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
        {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
        {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
        {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
        {"path": "docs/OSC.md", "sha256": "2d5980eac82e1cf2913ff081533cfc4e9188f849a47842e9f5ab2bace33fdb6a"},
        {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
        {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
        {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
        {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
        {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
        {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
        {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
        {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"},
        {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
        {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
        {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
        {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
        {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
        {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
        {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
        {"path": "tests/build-surge-xt-cli.sh", "sha256": "153088fc7e0dd3730617da8210a44ce45dea65c0fb8da4c3720f0da65dc8cd9f"},
        {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
        {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
        {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
        {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
        {"path": "tests/test_osc_and_server.py", "sha256": "5993819225313d8948aa83929080057108f95af2106c0937c098c51504f220c2"},
        {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
        {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
        {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
      ],
      "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
      "red": {
        "mutation": "Stop copying Surge XT's replies to the servers that share the reply port.",
        "baseline_exit": 0,
        "mutated_exit": 1,
        "restored_exit": 0,
        "expected_diagnostic": "assert osc.ping().first_string() == \"Factory/Test Patch\"",
        "observed_diagnostic": "assert osc.ping().first_string() == \"Factory/Test Patch\"",
        "before": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"}
        ],
        "mutated": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "a05aab392105fe379c62f2d3a6be5cb4965ca585b487671a80c15b65b76e24e3"}
        ],
        "after": [
          {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"}
        ]
      },
      "reason": null
    }
  ],
  "checkpoint": {
    "scope_sha256": "3a9a26ccc9077e9666b798136bc73e7dbdd015762e8cea774789946397689c4c",
    "inputs": [
      {"path": ".env.example", "sha256": "b9e7f7f1c8dbeff83ea5aab658ba49de8c6281a05977965616a000b6336aab80"},
      {"path": ".github/ISSUE_TEMPLATE/bug_report.md", "sha256": "92f45adaba6e50dddae611a29ecb28b9990f6c488050a11e2c98c09fff5813fa"},
      {"path": ".github/dependabot.yml", "sha256": "31a27301327506243c776321e4ff87f45ab0aea0d3b717cc259970907ac84705"},
      {"path": ".github/workflows/ci.yml", "sha256": "289910f540bfef13e2c1f88fb6639cc4eab0ac58ec2837d97ffd661d3df1afbe"},
      {"path": ".github/workflows/codeql.yml", "sha256": "0839d287427599c274c186e34474f3a772f7d8be512ee4153e456542a4941143"},
      {"path": ".github/workflows/release.yml", "sha256": "e5818ee5d67a93888904700b9a9270cdd70a0bceb08dd50bb63a482c321f1c7c"},
      {"path": "AGENTS.md", "sha256": "bdc6fd02d31f7c204f06791aa63bd6a44ee08c4c4b88f8e472975f2f48bdc711"},
      {"path": "CHANGELOG.md", "sha256": "e80aae0fd4184473d54c90473c1a5b81d531c2194aa67d092882eba6af37fed2"},
      {"path": "CONTRIBUTING.md", "sha256": "1b5f1e1fee67dc63d49c858ed6ed5c7d999b6803dcbb85c70710ba4b028bdc73"},
      {"path": "LICENSE", "sha256": "33c1de52600aa788c54cc819e905e20a62b37d4ea4b33fffb71d389e5198d752"},
      {"path": "NOTICE", "sha256": "f3c641d6e67811d104e5e4e0a62a3c0a0137adfde4250ce478c8381b7fff31af"},
      {"path": "PROJECT_BRIEF.md", "sha256": "ae0f7ce8ad21c5b91dd13cd303dbd7654cc26912be8288a7034a73c1c1539149"},
      {"path": "README.md", "sha256": "3b454bfe16e751706cb5d24438e7390bae27bbf743c91fc37a9b6838edbd41e1"},
      {"path": "SECURITY.md", "sha256": "9c28b94ba76b1d53d6f9952458b0b59471d5fdab5ace77689f6e3149af8d9d4b"},
      {"path": "assets/banner.png", "sha256": "7a59fbbf2564c21936a9896535188da9af9014709e7369c8d218b7c01a738e9b"},
      {"path": "assets/banner.svg", "sha256": "553cb9c413e3d2cf84694c265dbd06fd1cbdd64826e3262a41320a8c14ecd8fc"},
      {"path": "assets/workflow.svg", "sha256": "310c73953cc0a446db08b7c46d5e984bb72551736fdb7f3772a2abc55cf8bde8"},
      {"path": "docs/OSC.md", "sha256": "2d5980eac82e1cf2913ff081533cfc4e9188f849a47842e9f5ab2bace33fdb6a"},
      {"path": "docs/verification/ship-review.md", "sha256": "da91bce2badc8807f8e7236c9aa1c21ee4a3bdf44d52f4fd4fd89307c5cf97da"},
      {"path": "examples/claude_desktop_config.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
      {"path": "examples/cursor_mcp.json", "sha256": "089c4a42b0e5acc83039ecd4425c93f9242abcc124a5d48eadfd3fecbfd54558"},
      {"path": "examples/vscode_mcp.json", "sha256": "e0c3aa6ed06bac64b9d695163476b1c73b63d0ef37161c4168bbde7bbeb707c5"},
      {"path": "pyproject.toml", "sha256": "d4e6cae23c2c8770d06fa452f1a5a8821efadabe44d45c12fd7fdb6686633307"},
      {"path": "src/surge_xt_mcp/__init__.py", "sha256": "a30ed46e1e7b8b01cf1901b1ee2ff4c1b8d727d94dee147fbb1da3a62e797315"},
      {"path": "src/surge_xt_mcp/catalog.py", "sha256": "734755197c82b59004bfb3257b3a62494ced9aa32dd0e02b29207525c74e62e9"},
      {"path": "src/surge_xt_mcp/config.py", "sha256": "66d53fc65af502df6ddcf2767733d73bd6ece2367aeb7163da9ca83214d1c7ba"},
      {"path": "src/surge_xt_mcp/osc_client.py", "sha256": "3bc8dbf33105cd404ceecea3f9c313da2c6ae02d64921c2d57f397c2aa55a41f"},
      {"path": "src/surge_xt_mcp/patches.py", "sha256": "b34b302d7c7b279a170dcf575e1664c83ee58fcb446ae54d58bf4719ae778898"},
      {"path": "src/surge_xt_mcp/performance.py", "sha256": "ccb41674094adab4bfe99a85c911392681426828352e8a32aee3f48e7f34b95a"},
      {"path": "src/surge_xt_mcp/recipes.py", "sha256": "51bbf2d120583a39ea58bbec66a1a8ac5cd4e5f08b285d5bcc7965f1976d4ee3"},
      {"path": "src/surge_xt_mcp/render.py", "sha256": "4dd7d51b223990a071a804484f844642609c02cd58f295103de43ba5e854929c"},
      {"path": "src/surge_xt_mcp/server.py", "sha256": "4b815cbae3bacb7016bb6f22486594eb5bde764cd34a24dbcc8d4778ef29fab3"},
      {"path": "src/surge_xt_mcp/tunings/12-tone-equal.scl", "sha256": "c87b8ba562a381ed44f99dcb5a2f4e41a58d1934e1a317b79c90cc7a22a59f06"},
      {"path": "src/surge_xt_mcp/tunings/concert-a440.kbm", "sha256": "b357148326c735b90dde064eed42ab996bfa66e845054afc3936990974032ed6"},
      {"path": "tests/build-surge-xt-cli.sh", "sha256": "153088fc7e0dd3730617da8210a44ce45dea65c0fb8da4c3720f0da65dc8cd9f"},
      {"path": "tests/native-macos.sh", "sha256": "d204e540ac3185c6758cbb797ebff01827091259dcd90ca3bd75263a629a5e80"},
      {"path": "tests/test_catalog_recipes.py", "sha256": "b6f358362d12a171a00a416b74dd9db538493318c7ac6f5873d4db1e6093314c"},
      {"path": "tests/test_docs.py", "sha256": "30cc7aa12b87137b843606045647f2eac343f84600589c5ac5bca194ab242eb8"},
      {"path": "tests/test_mcp_workflows.py", "sha256": "6eb3291159521c07e874a7d4f63389b9709763a57558f8ac98b66d49ef81f511"},
      {"path": "tests/test_osc_and_server.py", "sha256": "5993819225313d8948aa83929080057108f95af2106c0937c098c51504f220c2"},
      {"path": "tests/test_patches_config.py", "sha256": "848ecde9eaf6c6683b439478ef9ea6a9d54bcd7503ed4d5107b81758794071e6"},
      {"path": "tests/test_performance_controls.py", "sha256": "04775dfc2b8c87a4419c76543dfcd62f6864a4ba9764182ed76c655c6ad37a95"},
      {"path": "uv.lock", "sha256": "27d2c206f55a59b2b4c980dd08076c10a47b7d49d72f262e9d5a8518b5d15750"}
    ],
    "environment": {
      "platform": "windows",
      "tools": {
        "pytest": "9.2.0",
        "ruff": "0.17.6",
        "mypy": "2.4.1",
        "python-osc": "1.10.3",
        "mcp": "1.30.0",
        "python": "3.12.14"
      }
    },
    "verified_tasks": [
      "TASK-M2",
      "TASK-R020",
      "TASK-SHARE"
    ],
    "pending_operations": [],
    "next_action": "Push tag v0.2.2 and confirm that PyPI and the GitHub Release show 0.2.2 with matching hashes.",
    "source_revision": "8b4f71f67bc917303cc61829cce788de1c7e8478"
  }
}
```
