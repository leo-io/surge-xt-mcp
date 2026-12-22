# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/), versioning follows
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Control multiple Surge XT instances from one server. All live tools accept an optional `instance`. Use `list_instances` to check connectivity, `select_instance` for a session default and `register_instance` to add another synth until restart. Set `SURGE_INSTANCE_NAME` and `SURGE_INSTANCES` for persistent names and ports. Each synth has its own readback, notes, playback and change history.

## [0.2.2] - 2026-11-29

### Fixed

- When the server that owned the reply port closed, another server could report `shared` and send a read before the new owner had listed it, and the answer was lost. A read made while the port changes hands now waits for the handover, a read sent just before it is sent again, and `reply_port_mode` is `unavailable` until the handover completes.
- `list_parameters` reads its section list from the catalog through a function, and a test checks that every listed section filters. CodeQL had flagged the module-level list as unused.

## [0.2.1] - 2026-11-29

### Added

- The package is on [PyPI](https://pypi.org/project/surge-xt-mcp/). `uvx surge-xt-mcp` fetches and runs it, and `uv tool install surge-xt-mcp` or `pip install surge-xt-mcp` installs it permanently.
- The release workflow publishes each tagged release to PyPI through trusted publishing. It uploads the checksummed files of the GitHub Release, and no PyPI credential is stored in the repository. Running the workflow by hand publishes an existing release.
- Servers started by several MCP clients on one machine share Surge XT's reply port. The first server owns the port and passes a copy of each reply to the others, and one of them takes the port over when the owner exits. Before, only the first client's live tools worked. `surge_status` reports `reply_port_mode` and `reply_port_guests`. [How it works](docs/OSC.md#one-reply-port-several-servers)

### Changed

- The README and the example configurations install from PyPI. Client setup no longer carries a release URL or a version.
- The package description shown on PyPI links to the files and images of the matching release tag, so they work outside the repository.
- `describe_patch` adds `complete` and `incomplete`. When the modulation dump or an effect's bypass state cannot be read, that section is named and `modulation` is null instead of an empty list.
- `apply_recipe` adds a `warning` when an older synth accepted a modulation route that it cannot read back.
- `poll_osc_changes` reports a pushed parameter, wavetable, tuning or patch value only when it differs from the value last seen at that address. Servers that share a reply port hear each other's readback, and that is not a change.

### Fixed

- A chord or poly request no longer keeps a mono family's glide, and a mono request keeps a requested glide in fingered mode.
- "Sub pad" is a pad with a sub-oscillator instead of a bass, "basses" selects the bass family, and a wide request on a bell adds a chorus, because its FM oscillator has no unison voices.
- A recipe step for a time below Surge XT's shortest envelope stage says so instead of naming a value the synth cannot show.
- `patch_info` reads older patches whose names contain Latin-1 characters, and refuses a file that declares a document type.
- The publishing job uploads only the packages listed in `SHA256SUMS.txt`, never another file attached to the release.
- The synth tests no longer lose the synth at random. The command-line player in the Surge XT 1.3.4 release runs OSC notes on two threads at once. The tests now run against a player built from the same source with the upstream fix, and `tests/build-surge-xt-cli.sh` builds it for anyone who runs Surge XT headless.

## [0.2.0] - 2026-11-29

First stable release. Tested against Surge XT 1.3.4 on Windows, Linux and macOS with Python 3.11 to 3.14.

### Added

- `describe_patch` summarizes the sounding patch in one call: oscillators, mixer, filters, envelopes, active effects with their named controls, macros, modulation routes and the LFOs that drive them, all in Surge XT's display units.
- `patch_info` reads a patch file's author, comment, category and license offline.
- Sound recipes for strings, brass, bell, organ and drone join bass, pluck, pad, keys and lead. New modifiers cover glide, mono and poly voicing, wobble, vibrato, noise, short and long shapes, and distortion, chorus, delay and reverb effects.
- Recipes carry modulation routes. `apply_recipe` accepts them with the steps and confirms each route.
- `design_sound` names the factory template to start from (`start_patch`).
- Every tool has a title and read-only, destructive and idempotent hints, so MCP clients can label tools and skip confirmation for read-only ones.
- The MCP handshake reports this server's version and repository. `surge_status` and `surge_doctor` include `server_version`.
- `surge-xt-mcp --version` and `--osc-host`.
- Prompts `find_a_patch` and `sound_check`.
- The curated catalog grows to 66 controls and lists Surge XT's own names for filter types, filter routings, LFO shapes, FM routings and character.
- A bounded change feed for GUI and external-controller edits with independent client cursors and long polling, plus exact-address readback monitoring for hosts that omit change broadcasts.
- Independent held voices, all five per-note expressions, release velocity and beat-based polyphonic playback. Cancellation and patch changes release the affected voices.
- Category navigation, native user-folder and metadata-named patch saves, individual modulation-route queries, default tuning folder selection and reset, relative tuning loads and concert-pitch restoration.
- Verified active-algorithm deform controls, legacy OSC text parameter decoding and patch notifications, XDG user-library discovery and a separate timeout for patch I/O.
- Live parameter discovery, restorable parameter captures, extended switches, effect selection by name or ID and bypass, modulation inspection and verified routing, wavetable selection, Scala library browsing and tuning loads with bounded readback retries.
- Pitch bend, MIDI CC, aftertouch and frequency audition. Clients can interrupt a melody and cut sounding tails while other tools run.
- Python 3.14 support. A tag-driven release workflow publishes the wheel, source archive and checksums.

### Changed

- Recipes are written in real units. A step says "Cutoff 900 Hz" or "Attack 0.7 s" and Surge XT reads back the same value. Recipe values differ from earlier releases.
- Recipes set what they rely on: the active scene, the oscillator algorithm, unison voices with detune, the filter type, which oscillators are muted, the LFO shape behind a route and the bypass switch of an effect slot.
- `design_sound` matches whole words. "subtle", "deep" and "sharp" no longer select the bass, keys and pluck families.
- `apply_recipe` validates every step before sending. A numbered control that follows an oscillator or effect type chosen earlier in the same recipe is validated once Surge XT confirms the new type.
- `list_patches` results include the pack (the third-party author folder) and search matches it.
- Effect names follow the labels Surge XT reports (`Rotary`, `Freq Shift`, `Ring Mod`, `Audio In`). The longer menu names still work.
- Patch searches support pagination and portable library roots. Loading verifies the reported patch path. Saving checks a fresh complete FXP and requires explicit overwrite for an existing file.
- Local patch stepping follows the sounding patch's category after saves or file imports. A single-patch category preserves held notes and explains how to switch categories.
- The OSC collector is bounded and replies are correlated to the active query. Added a configurable LAN reply interface, finite timeouts and CLI diagnostics.
- Optional native rendering runs isolated from MCP stdio and preserves existing WAVs on failure.
- The `LICENSE` file is the plain MIT text so license detection works. The Surge XT notice moved to `NOTICE`.

### Fixed

- Recipe detune had no effect because unison voices stayed at one. Cutoff and resonance had no effect on Init patches, whose filter is off. Second-oscillator moves were silent while that oscillator was muted. "Wide" narrowed the stereo image, and "dark" closed the filter to 90 Hz.
- A second MCP client starting its own server could not bind the OSC reply port and stayed broken until restart. The error now names the cause, and the server binds the port on its next call once it is free.
- `set_effect` rejected four effect names that `list_effects` reported.
- The MCP handshake reported the SDK version in place of the server version.
- The 1.3.0 legacy-protocol response is reported with upgrade guidance, and OSC query deadlines include queue time.

## [0.1.0b2] - 2026-11-28

### Fixed

- `set_macro` now verifies by polling readback (Surge XT smooths macro
  values, so immediate reads showed stale values) and reports `verified`,
  the observed value, and the display string.
- `save_patch` and user-relative `load_patch` use absolute paths and
  `save_patch` verifies the .fxp file exists on disk. Surge XT's
  save_user/load_user could glue the file name onto the folder path
  (writing `Patches<Name>.fxp` next to the folder) on some systems.
- Added a regression test proving verify-after-write confirms fresh values
  and honestly reports stale ones. Full live sweep (all 23 tools plus
  resources and prompts) passes against a running Surge XT.

## [0.1.0b1] - 2026-11-28

### Fixed

- Parameter addresses corrected to Surge XT's real OSC scheme
  (`/param/<scene>/<section>/...`, e.g. `/param/a/filter/1/cutoff`), verified
  against a live `/q/all_params` dump (774 parameters). The b0 catalog used
  invented addresses that Surge XT rejected.
- Wire kinds are now honored: float params are normalized 0.0-1.0, int
  params (oscillator type, play mode, octave, unison voices) take raw
  values, and bools take 0/1. `set_parameter` rejects out-of-kind values
  (e.g. 0.5 for oscillator type) before sending, and discovers kinds for
  raw addresses from Surge XT's `/doc` replies.
- Modulation source names corrected to Surge XT tags (`vlfo_1`, `aeg`,
  `vel`, `mw`, ...) with per-scene prefixes only where Surge requires them.
- Writes are verified: `set_parameter`, `apply_recipe`, `set_filter`, and
  `set_envelope` poll Surge XT until it confirms each value and report
  `verified`, the observed value, and Surge's display string. Unconfirmed
  writes report `ok: false` with the last seen state instead of silent
  success (Surge applies OSC sets asynchronously, so naive readbacks lag).

## [0.1.0b0] - 2026-11-28

### Added

- MCP server (Python, FastMCP) with stdio and Streamable HTTP transports.
- Live OSC control for standard Surge XT 1.3+ installs: status/doctor,
  patch load/save/random/step, parameter get/set with display readback,
  filter/envelope/macro helpers, wavetable cycling, modulation routing.
- English-to-recipe sound design (`design_sound` + `apply_recipe`) with
  transparent, inspectable parameter moves.
- Offline patch-library browsing across factory, third-party, and user
  patches, plus a curated parameter catalog resource.
- Audition tools (`play_note`, `play_chord`, `play_melody`, `stop_notes`).
- Optional headless WAV rendering via surgepy with honest unavailable
  reporting when the bindings are not installed.
- Professional public-repo setup: README banner/badges, social preview
  artwork, client config examples, CI matrix, issue/PR templates.

[Unreleased]: https://github.com/RandyNorthrup/surge-xt-mcp/compare/v0.2.2...HEAD
[0.2.2]: https://github.com/RandyNorthrup/surge-xt-mcp/releases/tag/v0.2.2
[0.2.1]: https://github.com/RandyNorthrup/surge-xt-mcp/releases/tag/v0.2.1
[0.2.0]: https://github.com/RandyNorthrup/surge-xt-mcp/releases/tag/v0.2.0
[0.1.0b2]: https://github.com/RandyNorthrup/surge-xt-mcp/releases/tag/v0.1.0b2
[0.1.0b1]: https://github.com/RandyNorthrup/surge-xt-mcp/releases/tag/v0.1.0b1
[0.1.0b0]: https://github.com/RandyNorthrup/surge-xt-mcp/releases/tag/v0.1.0b0
