# Project Brief — Surge XT MCP

Status: **0.2.1 released (2026-11-29), on GitHub and PyPI.** The original beta decisions are recorded below, followed by the scope added since. Update this file whenever the product contract changes; `PLAN.md` tracks delivery.

## Problem and users

- **Problem:** Surge XT is one of the most powerful free synthesizers (2 scenes, 3 oscillators per scene, deep modulation, ~3,000 bundled patches), but sound design requires manual knob work. AI assistants cannot hear, browse, or shape it.
- **Primary users:** music producers and sound designers who use MCP clients (Claude Desktop, Claude Code, Cursor, VS Code, Codex, Gemini CLI, Windsurf and others) and want to design, find, and tweak Surge XT sounds conversationally.
- **Secondary users:** MCP developers who need a reference-quality audio MCP server; researchers auditioning patches programmatically.
- **Excluded for v1:** non-Surge synths, full DAW control (transport/mixing beyond Surge XT), mobile apps.

## Outcome and success measures

- A user can go from a sentence ("dark punchy bass") to an audible, saved Surge XT patch without touching the synth UI.
- Success = live round-trip verified end-to-end (status → recipe → apply → chord → save), offline tools (browse/recipes/catalog) working with no synth running, and a one-command MCP client install from a public GitHub repo.
- Failure even if shipped: tools that report success without Surge XT confirming (silent OSC fire-and-forget must be paired with readback guidance), or a render tool that fabricates audio.

## First release (v0.1.0 beta) scope

**Must have:** stdio MCP server (Python + FastMCP); OSC live control compatible with the **standard Surge XT 1.3+ installer** (OSC In 53280 / Out 53281); patch browse/load/save/random/step; curated parameter get/set with display readback plus raw-address escape hatch; filter/envelope/macro/wavetable/modulation helpers; English-to-recipe sound design; note/chord/melody audition; doctor/status diagnostics; resources and prompts; optional surgepy WAV rendering that degrades honestly; professional public repo (README banner/badges, LICENSE, CI, examples).

**Non-goals for v1:** PyPI publishing (GitHub install first; PyPI is a fast follow), full 600-parameter typed wrappers (live discovery + raw access covers it), Surge FX (separate plugin) control, GUI, telemetry, accounts, signing/notarization (pure Python package — N/A with reason: no executables are shipped).

## Journeys (priority order)

1. Connect and verify (`surge_doctor` → `surge_status`).
2. Describe → design → apply → audition → save a new sound.
3. Find an existing patch by category/search, load it, and tweak brightness/shape.
4. Explain the current patch and suggest variations.
5. (Optional) Render a WAV preview headlessly when surgepy is present.

## Product shape, platforms, distribution

- Shape: local MCP server package, single-user, runs on the same machine as Surge XT (OSC over loopback by default; LAN via `SURGE_OSC_HOST`).
- Platforms: Windows, macOS, Linux; Python 3.11+; stdio primary, Streamable HTTP optional.
- Distribution: public GitHub repo `RandyNorthrup/surge-xt-mcp`, semver, GitHub Releases with the wheel, source archive and checksums attached by a tag-driven workflow, and the same files on PyPI as `surge-xt-mcp`. MCP clients run `uvx surge-xt-mcp`. No telemetry, no update checks, no license checks. Works indefinitely if upstream services disappear.
- Signing: N/A — no binaries; users verify via Git tags/checksums. Rollback = pin a previous tag in the client config.

## Brand, accessibility, quality targets

- Brand: original banner/social artwork in `assets/` (waveform motif, dark violet/cyan). No Surge XT logo reuse (not affiliated). README is the storefront: banner, badges, copy-ready client configs.
- Accessibility: server is text/CLI only; docs use plain language and real units. N/A for screen-reader UI testing with reason: no visual UI is shipped.
- Quality gates: ruff, mypy strict, pytest (including fake-Surge OSC round-trip and red-drill-style negative cases), CI on Windows/Ubuntu/macOS × Python 3.11–3.14. Every README command must have been run successfully.
- Performance: patch scan of ~3,000 files must stay interactive (limit-capped); OSC queries settle in under the configured timeout.

## Data, security, operations

- Data: patch names/paths and parameter values only. No personal data, no credentials, no network beyond loopback OSC/HTTP as configured. HTTP transport binds loopback by default; users who expose it own TLS/auth.
- Security: input validation on every tool (ranges, note parsing, recipe addresses), no shell execution, dependencies pinned by lockfile in CI, Dependabot enabled.
- Operations/support: GitHub Issues; maintainer is repo owner. Retirement: archive repo with README pointer; installed copies keep working (no service dependency).

## Decision ledger

| Decision | State | Notes |
| --- | --- | --- |
| Stack: Python + FastMCP (official `mcp` SDK) | Confirmed | Owner selected; aligns with surgepy/numpy path |
| Control: OSC-first for standard installer + optional surgepy + file browsing | Confirmed | Owner asked for most feature-rich, robust, standard-release compatible; surgepy cannot be required (native build) |
| Scope: everything, shipped as 0.1.0 beta | Confirmed | Owner direction |
| License: MIT for this server; Surge XT remains GPL-3.0 | Confirmed | Owner direction 2026-11-29. No Surge code is linked or redistributed. `LICENSE` is the plain MIT text; the Surge XT notice is in `NOTICE` |
| Repo: `RandyNorthrup/surge-xt-mcp`, public | Confirmed | Owner: repo will be public |
| PyPI name `surge-xt-mcp` | Confirmed | Published 2026-11-29. The owner's PyPI account trusts `release.yml` in the `pypi` environment (trusted publishing), so no token exists to store or rotate |
| Install path: `uvx surge-xt-mcp` from PyPI | Confirmed | Needs only uv. Replaces the release-wheel URL used for 0.2.0. Documentation carries no version, so it does not go stale at each release |
| Several servers per synth | Confirmed | Owner direction 2026-11-29: fix limits at the root instead of documenting them. Surge XT sends replies to one UDP port. The first server binds it and passes copies to the other servers on the machine, and one of them takes the port over when the owner exits. Streamable HTTP stays for remote and HTTP-only clients |

## Production workflow expansion

Support searchable live parameter and FX discovery, modulation inspection, performance controls, tuning, and verified patch workflows on the standard Surge XT installer. Keep the curated offline catalog and existing tool names. Expose UDP confirmation limits in tool results. Test the packaged MCP entry point and live workflows.

## Synth compatibility finding

The original beta targeted the 1.3 series. The 1.3.0 dispatcher rejects current-patch queries and returns parameter values as strings. The current server requires typed replies and current-patch readback for its live workflows. The tested live target is 1.3.4. Legacy parameter text and patch-loaded notifications have dedicated compatibility paths. Operations missing from the older synth report their capability or dispatch-only result. Offline library and recipe tools run independently.

## Multiple synths in one DAW

One server can control several Surge XT plug-ins on the configured host. Each named instance has a unique pair of OSC ports. The existing single-synth settings remain the initial target. A client can list connections, register another synth and select a session default. Explicit per-call targeting takes priority. Unknown names fail before dispatch. Notes, scores, edits and OSC replies belong to the targeted instance. The server does not inspect DAW tracks or change plug-in port settings.

## Instrument functionality

Cover every command family in the documented Surge XT 1.3.4 OSC interface. Include independently held MIDI/frequency voices, all five note expressions, timed polyphonic performance, category navigation, deformation, individual modulation routes, and tuning search-folder selection/reset. Verify operations from live replies when available and describe send-only operations explicitly.

Clients can follow synth changes with independent bounded cursors, including exact-address readback on hosts that omit broadcasts. Long scores support background execution, progress and independent cancellation.

## 0.2.0 release readiness

A user who types a sentence must hear what they asked for. Recipes are therefore written in real units against the ranges Surge XT reports, set every control they depend on (oscillator algorithm, unison voices, filter type, mutes), name the factory template to start from, and may add effects and modulation routes. Keywords match whole words. The engine confirms each step, and a numbered control is validated against the algorithm chosen earlier in the same recipe.

`describe_patch` answers "what is this sound?" in one call, and `patch_info` reads a patch file's author and comment offline. Patch search matches the pack folder. Every tool carries a title and read-only, destructive and idempotent hints. The handshake reports this server's own version.

Install documentation covers each mainstream MCP client with a configuration that was run or checked against that client's documentation. A docs test keeps the published install URL, tool count and illustrated example in step with the code.
