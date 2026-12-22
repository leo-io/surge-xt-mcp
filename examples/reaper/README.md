# Deep House Showcase

[Open the REAPER project](deep-house-showcase.rpp) with the Surge XT CLAP instrument installed. The 32-beat region runs at 118 BPM in F Dorian. Tracks 1–7 each contain one Surge XT instance and embedded MIDI. The project notes describe the earlier instrument template.

Use these settings in the MCP server environment to match the saved plug-in ports.

```dotenv
SURGE_INSTANCE_NAME=bass
SURGE_OSC_SEND_PORT=53280
SURGE_OSC_RECV_PORT=53281
SURGE_INSTANCES=keys:53282:53283,lead:53284:53285,upper:53286:53287,inner:53288:53289,lower:53290:53291,pad:53292:53293
```

Close other projects using these ports before opening this copy. Run `list_instances` to check all seven connections. Each instrument starts on Init Saw.

Track 8 has no MIDI items. Its 25 ReaSamplOmatic5000 slots reference 22 external WAV files by absolute path. Relink the samples on another machine if you want to play the drum kit. The seven synth parts work without them.
