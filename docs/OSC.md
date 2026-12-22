# Surge XT OSC reference (as used by this server)

Verified against the Surge XT source (`src/surge-xt/osc/OpenSoundControl.cpp`, `src/common/globals.h`) in November 2026. Surge XT's own in-app spec (Menu → OSC Settings → Show OSC Specification) remains the authority.

## Compatibility

The live reference target is Surge XT 1.3.4. Version 1.3.0 rejects the current-patch probe and returns parameter text in a different format. The server decodes legacy parameter text and can confirm patch loads from fresh notifications. Features that require newer queries report the limitation. [Surge XT 1.3.0 dispatcher](https://github.com/surge-synthesizer/surge/blob/release_xt_1.3.0/src/surge-xt/osc/OpenSoundControl.cpp)

## Setup

In Surge XT: **Menu → OSC Settings** — enable OSC In (default UDP **53280**) and OSC Out to `127.0.0.1` (default **53281**). The synth must stay open for live tools. Parameter changes from the GUI/DAW are echoed on OSC Out, and queries are answered there.

> **Windows note:** Hyper-V/WSL can reserve UDP ranges that include 53280–53281 (`netsh interface ipv4 show excludedportrange protocol=udp`). If `surge_status` reports a reply-port bind error or queries time out, pick a free pair (for example In `48000`, Out `48001`) in Surge XT's OSC Settings and set `SURGE_OSC_SEND_PORT` / `SURGE_OSC_RECV_PORT` to match, then restart Surge XT. Sending still works when only the reply port is blocked, but readback (`get_parameter`, current patch) needs the reply path.

## Several synths, one server

Each named synth uses its own OSC In and Out on the configured host. Set `SURGE_INSTANCE_NAME` for the primary port pair and `SURGE_INSTANCES` for additional pairs, for example `keys:53282:53283,pad:53284:53285`. Names are case-insensitive. Each port can appear only once across both directions. The server routes requests by port and sends the same documented OSC paths to every synth. Sharing an output port across synths would make replies ambiguous.

Use `list_instances` to query configured endpoints. It cannot discover DAW track names. Check the actual ports in each plug-in after duplicating a track or reopening a project.

## One reply port, several servers

Surge XT sends every reply to a single UDP port, and one process can bind it. Each MCP client usually starts a server of its own, so the servers on one machine share the port among themselves.

The first server to start binds the port and owns it. A server that finds the port taken opens a socket of its own and sends the owner a request from it. The owner then sends that socket a copy of every OSC datagram that arrives from Surge XT's address. Each server still sends its own queries straight to Surge XT.

| Message | From | Meaning |
| --- | --- | --- |
| `/surge-xt-mcp/relay <synth host> <OSC In port>` | Guest | Copy the replies to the socket this came from. Sent again every 1.5 seconds. |
| `/surge-xt-mcp/relay/ok <seconds>` | Owner | The request is in force for six seconds. |
| `/surge-xt-mcp/relay/refused <reason>` | Owner | The owner controls a different Surge XT, or already serves 32 guests. The guest reports the reason in `listen_error`. |
| `/surge-xt-mcp/relay/bye` | Either | The sender is closing. |

- **Takeover.** An owner that closes says so, and a guest binds the port within a moment. Until the guest owns the port or the new owner has confirmed its request, `reply_port_mode` is `unavailable` and a read waits, within its timeout, so that no answer falls into the gap. A read sent just before the goodbye arrived may be answered to the closed port, so a read that had no answer when the port changed hands is sent again. An owner that was killed is noticed at the next renewal, or right after a query that got no answer. The first guest to bind the port becomes the owner and the others ask it instead.
- **A silent owner.** A guest keeps its own socket until it holds the port. While the port is taken and nothing answers there, the guest's reads return an error, `reply_port_mode` is `unavailable`, and the guest keeps asking. Notes and other messages that need no reply still reach the synth. It carries on by itself when a server answers again.
- **Scope.** The owner honors requests from its own machine only, and only for the Surge XT it controls. Copies go to the socket that asked.
- **Other programs.** A program that is not this server answers no request. The server then reports that the port is taken, keeps its offline tools working and retries on later calls. Servers older than 0.2.1 neither ask nor answer.
- **Changes.** Every server hears every reply, including the answers to another server's queries. `poll_osc_changes` therefore reports a pushed parameter, patch, wavetable or tuning value only when it differs from the value that server last saw at the address. Each answer to a server's own query counts as a reading, in a full parameter dump too, and a query returns the latest answer for its address. Patch loads, errors and modulation routes pass through this filter unchanged.
- **Addresses.** The reply address is IPv4, because Surge XT sends OSC over IPv4. Another value for `SURGE_OSC_LISTEN_HOST` is reported as an error.

A client on another machine cannot share a port this way. Run one server with `--transport http` and point each client at `http://127.0.0.1:8000/mcp`.

## Messages used

The implementation follows the [Surge XT 1.3.4 OSC dispatcher](https://github.com/surge-synthesizer/surge/blob/release_xt_1.3.4/src/surge-xt/osc/OpenSoundControl.cpp) and the [effect slot and type definitions](https://github.com/surge-synthesizer/surge/blob/release_xt_1.3.4/src/common/SurgeStorage.h).

| Purpose | OSC address | Arguments or reply |
| --- | --- | --- |
| Read or set a control | `/q/param/...`, `/param/...` | Float parameters use normalized 0–1. Int and bool parameters take raw values as OSC floats. |
| Discover parameters | `/q/all_params` | `/param/...` carries value and display. `/doc/param/...` carries name, kind and internal bounds. |
| Parameter options | e.g. `/param/a/filter/1/cutoff/extend+` | Query the base parameter for supported options and their states. |
| Effect slot type or bypass | `/param/fx/<a,b,send,global>/<1-4>/type` or `.../deactivate` | Type ID or bypass switch. Query slot controls after changing the type. |
| Modulation matrix | `/q/all_mods` | Route depth and mute packets identify both source and target. An empty matrix sends no packets. |
| Route depth or mute | `/mod/[mute/][a/b/]source[/index]` | Target address and signed depth, or 0/1 for the mute switch. Queries include the target. |
| Patch operations | `/q/patch`, `/patch/load`, `/patch/save`, `/patch/random`, `/patch/incr`, `/patch/decr` | Load/save use absolute paths with the final `.fxp` removed. Path operations require files visible to the synth. Save verification needs shared filesystem access. |
| Note on/release | `/mnote`, `/mnote/rel`, `/fnote`, `/fnote/rel` | MIDI note or frequency in Hz, plus velocity 0–127. |
| Performance controls | `/cc`, `/pbend`, `/chan_at`, `/poly_at` | Float arguments. MCP channels 1–16 map to OSC channels 0–15. |
| Silence | `/allnotesoff`, `/allsoundoff` | No arguments. |
| Wavetable | `/wavetable/<a,b>/osc/<1-3>/id`, `.../incr`, `.../decr` | Query ID for the index and name. Setting an ID takes a float. |
| Tuning | `/tuning/scl`, `/tuning/kbm` | Absolute file path without the matching extension. Prefix with `/q` to read the active label. |

The listener accepts replies from the configured IPv4 synth host, or from the server that owns the reply port when it shares one. It collects matching packets only while a query is active and serializes simultaneous queries on the shared reply port. Surge uses UDP without transaction IDs or a guaranteed count for bulk dumps. Discovery reports observed controls, and targeted edits compare readback against the requested value. Float readback uses a normalized tolerance of 0.0001, or 0.001 for smoothed macros. Integer and switch values must match exactly. Notes and MIDI controller changes have no acknowledgment.

## Live verification (manual, 2 minutes)

1. Open Surge XT standalone, enable OSC In/Out as above, load any factory pad.
2. Start the server (`uv run surge-xt-mcp`) in the MCP Inspector: `npx @modelcontextprotocol/inspector uv run surge-xt-mcp`.
3. Call `surge_status` (expect `connected: true` and the patch path), `play_chord` with `["C3","Eb3","G3"]` (expect sound), `set_parameter` `filter1_cutoff` to `0.2` (expect the sound to darken), then `get_parameter` (expect a display string such as a Hz value).
4. Call `stop_notes`. If step 3 times out, run `surge_doctor` and check the two ports match Surge XT's OSC Settings window.

## Real units behind normalized values

Float parameters travel as 0–1. Surge XT's `/doc` reply gives the range behind each one, and `get_parameter` returns the display string. The recipe engine converts with these ranges, read from Surge XT 1.3.4.

| Control | Range behind 0–1 | Conversion |
| --- | --- | --- |
| Filter cutoff, scene highpass | −60 to +70 and −72 to +15 semitones from 440 Hz | `Hz = 440 × 2^(semitones / 12)` |
| Envelope attack, decay, release | −8 to +5 | `seconds = 2^value` |
| Portamento | −8 to +2 | `seconds = 2^value` |
| LFO rate | −7 to +9 | `Hz = 2^value` |
| Filter envelope amount | −96 to +96 semitones | linear |
| Unison detune | 0 to 100 cents | linear |
| Mixer levels | −∞ to 0 dB | `dB = 60 × log10(value)` |
| Pan, width, filter balance and feedback | −100 % to +100 % | linear, 0.5 is center |

Unison detune is audible only when the oscillator has more than one unison voice. Cutoff and resonance do nothing while the filter type is Off, which is how the Init templates start. The numbered controls `param1`–`param7` of an oscillator and `param1`–`param12` of an effect slot change name, kind and range with the selected type, so read them after changing the type. `apply_recipe` does this for you: it validates such a control once Surge XT confirms the type chosen earlier in the same recipe.

`describe_patch` builds its summary from one `/q/all_params` dump, one `/q/all_mods` dump and a bypass query per active effect slot.

## Advanced controls

| OSC operation | MCP tool and behavior |
| --- | --- |
| Explicit note IDs and release velocities on MIDI and frequency notes | `start_note` returns a voice ID. `release_note` targets it. `held_notes` lists locally owned voices. |
| `/ne/pitch`, `volume`, `pan`, `timbre`, `pressure` | Use `set_note_expression` for individual changes or `play_performance` for timed, overlapping notes. Use `external=true` when targeting an ID from another controller. |
| `/patch/incr`, `/patch/decr`, `/patch/incr_category`, `/patch/decr_category` | `next_patch()` steps within the sounding patch's category. For a local installed library the server loads the adjacent file in natural filename order. With an unshared library it sends the native step command. `category=true` switches categories and `previous=true` reverses direction. |
| `/patch/load_user`, `/patch/save_user` | Use `use_synth_user_folder=true` with a relative name and shared library. Protected creations reserve the destination and save to its absolute path. Explicit overwrites can use the native user-relative command. Both check for a fresh, complete FXP. |
| `/patch/save` without a name | `save_patch()` derives a safe user-library destination from a synth-produced snapshot. Explicit overwrite may use the native unnamed command for safe metadata. A verified snapshot supplies the file when a host defers that command. |
| `/tuning/path/scl`, `/tuning/path/kbm` | `set_tuning_folder` selects a directory or sends the native reset token. Verify its effect with a relative tuning load. The protocol has no folder query. |
| Relative `/tuning/scl` and `/tuning/kbm` | `load_tuning(use_default_folder=true)` checks the returned label. `set_standard_tuning` loads both bundled concert-pitch reference files. |
| Individual `/q/mod/...` and `/q/mod/mute/...` | `get_modulation` matches source, target and index for both depth and mute. Setting depth to zero clears a route. |
| Extended parameter options | `set_parameter_option` writes abs, enable, extend, tempo_sync, deform, const_rate, gliss, retrig or curve when advertised by the parameter. Read the base control to confirm each change. |
| Parameter-specific deform | `get_parameter.deform_modes` lists valid integers for the active oscillator, effect or LFO shape. A null list means the synth advertises an integer without a corresponding menu enumeration. |

Note expression ranges are volume 0–4, pitch −120 to +120 semitones, and pan/timbre/pressure 0–1. A negative wavetable ID means the waveform has no restorable library ID.

The legacy text protocol can report normalized floats, discrete values and FX bypass switches. Patch changes use fresh load notifications. Legacy tuning and modulation depth writes report dispatch when the older synth cannot query the result.

The coverage target is the installed synth's OSC interface. Editor operations such as drawing arbitrary MSEG points have no documented remote address. [Upstream OSC specification](https://github.com/surge-synthesizer/surge/blob/release_xt_1.3.4/resources/surge-shared/oscspecification.html)

Raw extended addresses such as `/param/b/highpass/deform+` work with `get_parameter`, `set_parameter`, `capture_parameters` and `apply_recipe`. The server queries the base parameter to verify the option value.

Timed auditions also allocate distinct note IDs. Retriggering a pitch while its previous release tail is sounding therefore addresses the new attack separately. Reloading the currently selected file uses an identical temporary copy and two observed path changes to distinguish a completed reload from a stale path reply.

Use `poll_osc_changes` to observe unsolicited OSC Out messages from the configured synth. Pass the returned cursor to resume, optionally filtered by address prefix. The listener retains 512 events, reports evictions, and distinguishes expired cursors. Parameter metadata and bulk dump packets stay with the query. Set `watch_address` to an exact base parameter, tuning, wavetable ID or `/patch` to read back changes even when the synth omits a broadcast. Establish a baseline before editing. Events identify their source as `push` or `readback`.
